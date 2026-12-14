# Развёртывание Lovrenta

Системный Nginx и Certbot обслуживают TLS для `lovrenta.ru` и `www.lovrenta.ru`. Nginx Compose получает HTTP только через `127.0.0.1:8077` и направляет запросы в Nuxt или FastAPI. PostgreSQL, backend, frontend и бот не имеют опубликованных портов. Имя production-проекта всегда `lovrenta`.

## 1. GitHub — выбрать проверенную версию

В [Foundation CI](../.github/workflows/ci.yml) выберите успешный запуск для текущего `main`. В сводке **Publish checked release images** возьмите SHA, номер запуска, номер попытки и три полных digest с префиксом `sha256:`. Для первоначальной установки пока оставьте repository variable `LOVRENTA_PRODUCTION_READY` незаданной или `false`, а на сервере не создавайте `/srv/lovrenta/cd-ready`.

Пакеты `svidanie-python`, `svidanie-frontend`, `svidanie-nginx` держите приватными и связанными с репозиторием. Если пакет уже существовал, проверьте доступ репозитория в **Manage Actions access**. Для VPS создайте PAT **classic** только с `read:packages` от аккаунта с правом чтения этих пакетов. Токен хранится только на VPS. Перед закрытием репозитория проверьте, что пакеты приватны, runner может их публиковать, а VPS — читать.

Для GitHub Environment `production` ограничьте deployment branches точной веткой `main`. Для приватного личного репозитория нужен GitHub Pro или Enterprise, для организации — Team или Enterprise. На GitHub Free при переводе репозитория в private Environment и его секреты не работают. Возможность обязательных reviewers для приватного Environment зависит от тарифа. Не переносите SSH-ключ в общие секреты, чтобы обойти это ограничение. [Доступность GitHub Environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

## 2. Ubuntu VPS — подготовить и запустить

Войдите под существующим администратором VPS. Не переустанавливайте Docker, Nginx или Certbot. Проверьте два имени в сертификате, свободный порт 8077 и отсутствие пересечения сети `10.77.240.0/28` с сетями хоста или Docker. Эта сеть закрепляет адреса, которым доверяют Nginx и Uvicorn.

```bash
cd /opt/lovrenta
git status --short --branch
git fetch origin main
read -rp 'Проверенный SHA из Foundation CI: ' release_sha
test "$(git rev-parse origin/main)" = "$release_sha" || exit 1
git switch --detach "$release_sha"
sudo ss -ltn 'sport = :8077'
ip route
docker network inspect $(docker network ls -q) --format '{{.Name}} {{json .IPAM.Config}}'
sudo openssl x509 -in /etc/letsencrypt/live/lovrenta.ru/fullchain.pem -noout -ext subjectAltName
```

При незакоммиченных изменениях сначала разберите их. Если репозиторий уже приватный, для одноразового checkout используйте отдельный **read-only deploy key**. На VPS под владельцем клона выполните `ssh-keygen -t ed25519 -f ~/.ssh/lovrenta_github -C lovrenta-readonly`. Добавьте `.pub` в GitHub **Settings → Deploy keys**, оставив Allow write access выключенным. Сверьте ключ GitHub с [официальными отпечатками](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints), затем выполните `git remote set-url origin git@github.com:YCleffo/Svidanie.git` и `git config core.sshCommand 'ssh -o IdentitiesOnly=yes -i ~/.ssh/lovrenta_github'`. Плановые деплои и перезапуски уже не читают репозиторий с VPS.

```bash
sudo bash scripts/ops/init-production.sh
sudo install -d -o root -g root -m 0755 /usr/local/lib/lovrenta
sudo install -o root -g root -m 0644 scripts/ops/{deploy,backup,monitor,restore_drill}.py /usr/local/lib/lovrenta/
sudo install -o root -g root -m 0755 infrastructure/systemd/lovrenta-deploy-command /usr/local/sbin/lovrenta-deploy
sudo install -o root -g root -m 0644 infrastructure/systemd/lovrenta-{deploy.service,deploy.path,monitor.service,monitor.timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable docker nginx lovrenta-deploy.service
sudo systemctl enable --now lovrenta-deploy.path
sudoedit /srv/lovrenta/production.env

read -rp 'Пользователь GitHub с доступом к приватным пакетам: ' ghcr_user
read -rsp 'GHCR PAT (read:packages): ' ghcr_token; printf '\n'
printf '%s' "$ghcr_token" | sudo -H docker login ghcr.io -u "$ghcr_user" --password-stdin
unset ghcr_token ghcr_user
```

Пароль PostgreSQL и Fernet-ключ создаются один раз. Файлы имеют права `root:10001 0440` в каталоге `0700`, что даёт доступ backend/bot (GID 10001) и root-этапу entrypoint PostgreSQL. `production.env` доступен только root. Сделайте отдельную защищённую копию Fernet-ключа. Не меняйте пароль файла у рабочей БД без отдельной ротации. Конфигурацию Docker root с доступом к GHCR не предоставляйте SSH-пользователю деплоя.

Установите vhost с **временным ограничением доступа**. В строке allow укажите публичный IP компьютера оператора (не LAN IP). Не очищайте allowlist до завершения приёмки.

```bash
read -rp 'Публичный IP компьютера оператора: ' operator_ip
operator_ip=$(python3 -c 'from ipaddress import ip_address; import sys; print(ip_address(sys.argv[1]))' "$operator_ip") || exit 1
printf 'allow 127.0.0.1;\nallow ::1;\nallow %s;\ndeny all;\n' "$operator_ip" |
  sudo install -o root -g root -m 0644 /dev/stdin /etc/nginx/lovrenta-access.conf
sudo cp -an /etc/nginx/sites-available/lovrenta.ru /srv/lovrenta/nginx-before-lovrenta.conf
sudo install -o root -g root -m 0644 infrastructure/nginx/lovrenta.ru.conf /etc/nginx/sites-available/lovrenta.ru
sudo nginx -t && sudo systemctl reload nginx
sudo certbot renew --cert-name lovrenta.ru --dry-run
systemctl is-active certbot.timer
```

Если сертификат настроен с `webroot`, сохраните его маршрут `/.well-known/acme-challenge/` и каталог. Nginx-аутентификатор Certbot добавляет маршрут временно. Если текущий installer не перечитывает сертификаты, настройте Certbot deploy hook с `nginx -t && systemctl reload nginx`. После ошибки синтаксиса или renew верните прежний vhost из копии до публичного запуска.

```bash
read -rp 'Номер запуска (run number): ' run_number
read -rp 'Номер попытки (run attempt): ' run_attempt
read -rp 'Digest Python: ' py_digest
read -rp 'Digest frontend: ' ui_digest
read -rp 'Digest Nginx: ' nginx_digest
sudo /usr/local/sbin/lovrenta-deploy bootstrap "$release_sha" "$run_number" "$run_attempt" \
  "$py_digest" "$ui_digest" "$nginx_digest"
sudo systemctl status lovrenta-deploy.service --no-pager
sudo journalctl -u lovrenta-deploy.service -n 80 --no-pager
sudo /usr/local/sbin/lovrenta-deploy status
```

Дождитесь `confirmed`. Bootstrap загружает точные образы, сверяет OCI SHA, проверяет Compose и production preflight, запускает PostgreSQL, выполняет `alembic upgrade head` и `alembic check`, ждёт готовности контейнеров и проверяет публичный HTTPS. Сервис systemd не зависит от SSH. Снимок перед первым стартом не создаётся, потому что рабочей базы ещё нет.

```bash
release_dir="/var/lib/lovrenta-deploy/releases/$run_number.$run_attempt"
sudo docker ps --filter label=com.docker.compose.project=lovrenta
curl --fail https://lovrenta.ru/healthz
curl --fail https://lovrenta.ru/api/ready
curl --fail --head 'https://www.lovrenta.ru/robots.txt?check=1'
sudo docker exec -it lovrenta-backend-1 python -m app.auth.bootstrap admin
```

Последняя команда защищённо запрашивает пароль и не задаёт стандартный пароль. Запустите её один раз для первого администратора. Откройте `https://lovrenta.ru/setup` с разрешённого IP. Заполните реквизиты и тарифы, утвердите и опубликуйте документы. Мастер может открыть публичную витрину без договора с ЮKассой. Настройте Telegram и дождитесь успешного polling. После заключения договора сохраните данные ЮKассы через штатные формы и отдельно подтвердите коммерческие платежи. Деплой не завершает мастер и не включает Stars, возвраты Stars или индексацию.

До снятия allowlist проверьте вход администратора и автора через Telegram, создание и открытие приватного приглашения, загрузку медиа, отказ на запрос с чужим Origin и публичные страницы с разрешённого IP. У `/api/installation` после мастера ожидается `required: false`. Для проверки webhook до объявления запуска добавьте в allowlist официальные адреса провайдера или выполните проверку сразу после снятия allowlist в согласованное окно. SEO, Stars и возвраты включайте отдельно после приёмки. После редактирования ENV пересоздайте затронутые контейнеры с теми же digest.

```bash
sudo truncate -s 0 /etc/nginx/lovrenta-access.conf
sudo nginx -t && sudo systemctl reload nginx
```

Проверьте доступность сайта и webhook из внешней сети.

### Доступ покупателя для проверки ЮKassой

После развёртывания версии с миграцией `0051_creator_review_access` создайте учётку по SSH:

```bash
sudo docker exec lovrenta-backend-1 python -m app.identity.review_access issue test --days 14
```

Команда выводит логин, случайный пароль и срок доступа. Передайте менеджеру в заявке ЮKassa ссылку `https://lovrenta.ru/account?review=1` и выданные данные. В админке «Пользователи» учётка находится по логину `test`. Срок можно выбрать от 1 до 30 дней. Повторный запуск с тем же логином меняет пароль и завершает текущие входы, сохраняя учётку и её данные.

После проверки закройте доступ:

```bash
sudo docker exec lovrenta-backend-1 python -m app.identity.review_access revoke test
```

Команда отзывает пароль и все активные сессии этой учётки. Проверяющий работает в обычном кабинете покупателя с собственными открытками, медиа, заказами и обращениями. Telegram-функции требуют собственного Telegram-входа. Способы оплаты определяются текущими настройками магазина, а в режиме предварительного публичного запуска оплата недоступна.

## 3. Необязательно — ключ для запуска обновления из GitHub вручную

В PowerShell создайте отдельную пару Ed25519. Нажмите Enter дважды для пустой passphrase, поскольку ключ использует CI без оператора. Приватный ключ не копируйте на VPS и не отправляйте в чат.

```powershell
$key = Join-Path $HOME '.ssh\lovrenta_actions'
ssh-keygen -t ed25519 -f $key -C lovrenta-actions
Get-Content "$key.pub"
```

На VPS создайте пользователя без пароля и без членства в Docker или sudo. Введите **публичный** ключ из Windows.

```bash
id lovrenta-deploy || sudo useradd --system --create-home --home-dir /var/lib/lovrenta-ssh --shell /bin/sh lovrenta-deploy
sudo chown root:root /var/lib/lovrenta-ssh
sudo chmod 0755 /var/lib/lovrenta-ssh
sudo install -d -o root -g root -m 0755 /var/lib/lovrenta-ssh/.ssh
read -rp 'Публичный ключ CI (строка ssh-ed25519 …): ' pubkey
printf 'restrict,command="/usr/bin/sudo -n /usr/local/sbin/lovrenta-deploy request" %s\n' "$pubkey" |
  sudo install -o root -g root -m 0644 /dev/stdin /var/lib/lovrenta-ssh/.ssh/authorized_keys
unset pubkey
sudo visudo -f /etc/sudoers.d/lovrenta-deploy
```

В sudoers добавьте ровно одну строку и выполните `sudo visudo -c`.

```sudoers
lovrenta-deploy ALL=(root) NOPASSWD: /usr/local/sbin/lovrenta-deploy request
```

Получите **публичный host key VPS** из уже доверенной сессии оператора или консоли хостера. Первое поле должно совпадать с SSH-адресом в GitHub. Не принимайте ключ из непроверенного `ssh-keyscan`.

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
sudo awk '{print "5.63.159.107 " $1 " " $2}' /etc/ssh/ssh_host_ed25519_key.pub
```

## 4. Необязательно — допуск ручного GitHub-запуска

Создайте в Environment `production` переменную `LOVRENTA_SSH_HOST=5.63.159.107` и секреты `LOVRENTA_SSH_KEY` (весь приватный ключ Windows) и `LOVRENTA_SSH_KNOWN_HOSTS` (проверенная строка публичного host key). При установленном GitHub CLI приватный ключ можно передать без вывода в консоль: `Get-Content -Raw $key | gh secret set LOVRENTA_SSH_KEY --env production --repo YCleffo/Svidanie`.

Для обычного ручного обновления с VPS не создавайте marker и не включайте repository variable. Только если владельцу нужен запуск развёртывания через интерфейс GitHub после приёмки и первой резервной копии, разрешите его обеими настройками ниже. Само обновление запускается через **Foundation CI → Run workflow → main**, если явно отмечен `deploy_production`. Push и обычный повтор CI никогда не запускают обновление production.

```bash
sudo install -o root -g root -m 0600 /dev/null /srv/lovrenta/cd-ready
sudo systemctl enable --now lovrenta-monitor.timer
sudo systemctl start lovrenta-monitor.service
sudo journalctl -u lovrenta-monitor.service -n 10 --no-pager
```

Монитор проверяет TLS, публичные health endpoints, Docker, свободное место и возраст копии. Docker health учитывает PostgreSQL, фоновые задачи backend, платежи и Telegram polling. Подключите сообщения об ошибке unit и GitHub job к имеющемуся каналу оповещений. Логи ограничены пятью файлами по 10 МБ на сервис. Docker перезапускает штатные контейнеры после загрузки хоста, systemd возобновляет незавершённый release. Состояние `unhealthy` само по себе не перезапускает контейнер.

## Обновление и ошибки

Перед первым обновлением до версии с `TELEGRAM_PROXY_URL` сравните изменения в ручном checkout VPS с выпущенным кодом, не выводя содержимое env-файла. Проверьте сохранение адреса прокси в `/srv/lovrenta/production.env`, единую фабрику `Bot` и пробу токена через неё, зависимости `aiohttp-socks` и `python-socks`, проброс переменной в backend и bot и прямое подключение без прокси. Сохраните отдельно другие локальные изменения, не сбрасывайте рабочий checkout. Если VPS не находится под управлением release worker, не запускайте bootstrap поверх рабочей БД. Сначала согласуйте текущий способ сопровождения и точку перехода.

Для сервера с ранее подтверждённым релизом обновите операторский скрипт из проверенного checkout после согласования локальных изменений и передайте SHA, номер запуска, попытку и digest из итогов **Publish checked release images**:

```bash
sudo install -o root -g root -m 0644 scripts/ops/deploy.py /usr/local/lib/lovrenta/deploy.py
sudo /usr/local/sbin/lovrenta-deploy update "$release_sha" "$run_number" "$run_attempt" \
  "$py_digest" "$ui_digest" "$nginx_digest"
sudo /usr/local/sbin/lovrenta-deploy status
curl --fail https://lovrenta.ru/healthz
curl --fail https://lovrenta.ru/api/ready
```

Деплой проверяет диск, скачивает точные образы, валидирует Compose, Nginx и preflight. На время копии и миграций останавливаются backend и bot. GitHub выполняет второй внешний HTTPS-пробник после подтверждения VPS. Изменение pin PostgreSQL требует отдельного обслуживания. Системный Nginx, Certbot и сам root-owned runner обновляет оператор.

Проверьте `sudo /usr/local/sbin/lovrenta-deploy status` и `sudo journalctl -u lovrenta-deploy.service`. `failed` означает, что предыдущая версия не менялась или вернулась. `blocked` требует оператора. При отличающихся миграциях образы автоматически не откатываются. Исправьте причину, проверьте фактическую ревизию и наличие копии, затем `sudo /usr/local/sbin/lovrenta-deploy resume` продолжит тот же релиз. Не редактируйте журнал развёртывания вручную и не восстанавливайте старую БД поверх рабочей. Если этот релиз нельзя продолжить, сначала проводите диагностику на изолированной копии.

Для ручного Compose используйте подтверждённый каталог и три digest **из того же релиза**, не теги:

```bash
deploy_compose() {
  local prefix=ghcr.io/ycleffo/svidanie
  sudo env "SVIDANIE_PYTHON_IMAGE=$prefix-python@$py_digest" \
    "SVIDANIE_FRONTEND_IMAGE=$prefix-frontend@$ui_digest" "SVIDANIE_NGINX_IMAGE=$prefix-nginx@$nginx_digest" \
    docker compose -p lovrenta --env-file /srv/lovrenta/production.env \
    -f "$release_dir/compose.yml" -f "$release_dir/compose.production.yml" "$@"
}
deploy_compose config --quiet
deploy_compose ps
```

Воссоздавайте сервисы после изменения ENV с `--no-build --pull never`. Не запускайте `down -v`, prune и очистку томов. Проверочные восстановления и синтетические интеграции запускайте только на одноразовых стендах.

### Открытие сайта для поисковых роботов

После снятия allowlist у `https://lovrenta.ru/api/installation` должно быть `required: false`. `preview: true` означает открытую витрину без приёма платежей. В `/srv/lovrenta/production.env` задайте `PUBLIC_ORIGIN=https://lovrenta.ru` и `SITE_INDEX_PUBLIC=true`. Примените настройки при штатном обновлении релиза. Если текущий релиз уже поддерживает индексацию витрины без оплаты, достаточно пересоздать frontend через `deploy_compose up -d --no-deps --no-build --pull never --force-recreate --wait frontend` с указанными выше digest.

```bash
sudo docker exec lovrenta-frontend-1 printenv NUXT_PUBLIC_SITE_ORIGIN NUXT_PUBLIC_INDEX_PUBLIC
curl --fail https://lovrenta.ru/robots.txt
curl --fail https://lovrenta.ru/sitemap.xml
curl --fail --head https://lovrenta.ru/
```

В контейнере ожидаются значения `https://lovrenta.ru` и `true`. В `robots.txt` ожидается строка `Sitemap: https://lovrenta.ru/sitemap.xml`, в карте сайта — публичные страницы, а у главной — `200` без `X-Robots-Tag: noindex` и canonical `https://lovrenta.ru/` в HTML. Добавьте карту сайта в Яндекс Вебмастер после проверки снаружи VPS. Приватные ссылки открыток в поисковые системы не отправляйте.
