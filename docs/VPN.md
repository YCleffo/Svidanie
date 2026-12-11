# VPN-инфраструктура Lovrenta

## Назначение

VPN обеспечивает доступ backend и Telegram Bot к Telegram API с production-сервера.

VPN не изменяет основную маршрутизацию Ubuntu. Остальные сервисы продолжают использовать обычное сетевое подключение.

## Архитектура

Backend / Telegram Bot → Privoxy → Happ CLI → Telegram API.

Компоненты:

- Ubuntu Server.
- Happ CLI (Tr0sT/happ-cli).
- Встроенный Xray Core.
- Privoxy.
- systemd.
- UFW.

## Сетевые параметры

| Компонент | Адрес |
|---|---|
| Happ SOCKS5 | 127.0.0.1:10810 |
| Privoxy | 10.77.240.1:8118 |
| Docker subnet | 10.77.240.0/28 |
| Telegram API | https://api.telegram.org |

Переменная окружения backend и bot:

```env
TELEGRAM_PROXY_URL=http://10.77.240.1:8118
```

Production-конфигурация:

```text
/srv/lovrenta/production.env
```

## Установка Happ CLI

Репозиторий:

https://github.com/Tr0sT/happ-cli

```bash
sudo snap install go --classic

cd /tmp
git clone https://github.com/Tr0sT/happ-cli.git
cd happ-cli

CGO_ENABLED=0 /snap/bin/go build -o happ ./cmd/happ

sudo install -m 0755 happ /usr/local/bin/happ

happ --help
```

Перед обновлением клиента необходимо проверять исходный код, совместимость и выбранную версию.

## Базы маршрутизации

Используются расширенные базы Loyalsoldier/v2ray-rules-dat.

```bash
sudo curl -fL --retry 3 \
  https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geosite.dat \
  -o /usr/local/bin/geosite.dat

sudo curl -fL --retry 3 \
  https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geoip.dat \
  -o /usr/local/bin/geoip.dat

sudo chmod 644 /usr/local/bin/{geosite,geoip}.dat
```

При обновлении существующей установки необходимо предварительно сохранить рабочие базы и проверить совместимость новых файлов.

Стандартные базы могут не содержать категории, используемые VPN-провайдером, включая WIN-SPY.

## Управление подписками

Добавление основной подписки:

```bash
umask 077

read -rsp 'Ссылка на подписку Happ: ' SUB_URL
echo

printf '%s\n' "$SUB_URL" | happ sub add \
  --name primary --url-file -

unset SUB_URL

happ sub use primary
happ list
```

Команды выполняются от пользователя, указанного в systemd-службе VPN.

Не передавать ссылки подписок через Git, документацию и публичные журналы.

| Команда | Назначение |
|---|---|
| `happ sub list` | Список подписок |
| `happ sub update --all` | Обновление подписок |
| `happ sub use primary` | Выбор основной подписки |
| `happ sub use backup` | Выбор резервной подписки |
| `happ list` | Список серверов |
| `happ select 9` | Выбор сервера по текущему номеру |
| `happ select --working` | Поиск доступного профиля |

После изменения выбранного сервера необходимо перезапустить службу.

Номера серверов могут изменяться после обновления подписки.

## Служба VPN

Файл:

```text
/etc/systemd/system/lovrenta-vpn.service
```

```ini
[Unit]
Description=Lovrenta Happ VPN
After=network-online.target
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
Type=simple
User=Yurchik_Developer
Environment=HOME=/home/Yurchik_Developer
Environment=XRAY_LOCATION_ASSET=/usr/local/bin
ExecStart=/usr/local/bin/happ connect --mode proxy --socks 10810 --http 0 --health-check --check-interval 10 --failover
Restart=always
RestartSec=2
TimeoutStopSec=10
UMask=0077
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

Включение:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now lovrenta-vpn.service
```

## Watchdog Telegram

Скрипт:

```text
/usr/local/bin/lovrenta-vpn-check
```

```bash
#!/bin/bash

systemctl is-active --quiet lovrenta-vpn.service || exit 0

for attempt in 1 2 3; do
    result=$(curl \
        --proxy socks5h://127.0.0.1:10810 \
        --connect-timeout 3 \
        --max-time 5 \
        -s -o /dev/null \
        -w '%{http_code} %{time_total}' \
        https://api.telegram.org)

    read -r code latency <<< "$result"

    case "$code" in
        2??|3??)
            logger -t lovrenta-vpn "Telegram OK: HTTP $code, latency ${latency}s"
            exit 0
            ;;
    esac

    sleep 1
done

logger -t lovrenta-vpn "Telegram unavailable after 3 attempts"

systemctl try-restart lovrenta-vpn.service
```

```bash
sudo chmod 755 /usr/local/bin/lovrenta-vpn-check
```

Файл `/etc/systemd/system/lovrenta-vpn-check.service`:

```ini
[Unit]
Description=Check Lovrenta Telegram connectivity
After=lovrenta-vpn.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/lovrenta-vpn-check
```

Файл `/etc/systemd/system/lovrenta-vpn-check.timer`:

```ini
[Unit]
Description=Check Lovrenta VPN every 10 seconds

[Timer]
OnBootSec=30s
OnUnitInactiveSec=10s
AccuracySec=1s

[Install]
WantedBy=timers.target
```

Watchdog проверяет доступность Telegram через SOCKS5. При трёх последовательных ошибках выполняется перезапуск работающей службы VPN.

Ручная остановка VPN не должна приводить к его повторному запуску watchdog.

## Ежедневное переподключение

Время обслуживания: 03:00 по часовому поясу сервера Europe/Moscow.

Файл `/etc/systemd/system/lovrenta-vpn-refresh.service`:

```ini
[Unit]
Description=Refresh Happ subscription and reconnect
After=network-online.target

[Service]
Type=oneshot
ExecCondition=/usr/bin/systemctl is-active --quiet lovrenta-vpn.service
ExecStart=-/usr/sbin/runuser -u Yurchik_Developer -- /usr/local/bin/happ sub update --all
ExecStart=/usr/bin/systemctl try-restart lovrenta-vpn.service
TimeoutStartSec=180
```

Файл `/etc/systemd/system/lovrenta-vpn-refresh.timer`:

```ini
[Unit]
Description=Daily Lovrenta VPN refresh at 03:00

[Timer]
OnCalendar=*-*-* 03:00:00
Persistent=true
AccuracySec=1s

[Install]
WantedBy=timers.target
```

Включение таймеров:

```bash
sudo systemctl daemon-reload

sudo systemctl enable --now \
  lovrenta-vpn-check.timer \
  lovrenta-vpn-refresh.timer
```

## Privoxy

Файл `/etc/privoxy/config`:

```text
confdir /etc/privoxy
logdir /var/log/privoxy
listen-address 10.77.240.1:8118
permit-access 10.77.240.0/28
enable-remote-toggle 0
enable-edit-actions 0
forward-socks5t .telegram.org 127.0.0.1:10810 .
```

Установка:

```bash
sudo apt install -y privoxy

sudo systemctl enable --now privoxy
```

Правило UFW:

```bash
sudo ufw allow proto tcp \
  from 10.77.240.0/28 \
  to 10.77.240.1 port 8118
```

Не открывать SOCKS5 и Privoxy для внешних сетей.

Docker-сеть должна существовать до запуска Privoxy. После перезагрузки необходимо проверять успешное создание слушающего сокета Privoxy.

## Управление VPN

```bash
sudo systemctl start lovrenta-vpn
sudo systemctl stop lovrenta-vpn
sudo systemctl restart lovrenta-vpn
sudo systemctl status lovrenta-vpn
```

Отключение автозапуска:

```bash
sudo systemctl disable --now \
  lovrenta-vpn-check.timer \
  lovrenta-vpn-refresh.timer \
  lovrenta-vpn.service
```

Включение автозапуска:

```bash
sudo systemctl enable --now \
  lovrenta-vpn.service \
  lovrenta-vpn-check.timer \
  lovrenta-vpn-refresh.timer
```

## Журналы

```bash
sudo journalctl -u lovrenta-vpn -f

sudo journalctl -t lovrenta-vpn -f

sudo journalctl -u lovrenta-vpn-refresh -n 50

sudo journalctl --disk-usage
```

Проверка таймеров:

```bash
systemctl list-timers --all | grep lovrenta
```

Ручное обновление подписок и переподключение:

```bash
sudo systemctl start lovrenta-vpn-refresh.service
```

## Ограничение журналов

При необходимости настроить общесистемную политику хранения journald.

Файл `/etc/systemd/journald.conf.d/90-retention.conf`:

```ini
[Journal]
SystemMaxUse=300M
RuntimeMaxUse=100M
SystemMaxFileSize=25M
MaxRetentionSec=14day
```

Настройки распространяются на все системные журналы сервера.

## Проверка доступности и задержки

```bash
for i in {1..10}; do
    echo -n "$(date '+%H:%M:%S') "

    curl --proxy socks5h://127.0.0.1:10810 \
        --max-time 10 \
        -sS -o /dev/null \
        -w 'HTTP: %{http_code} | TLS: %{time_appconnect}s | Total: %{time_total}s\n' \
        https://api.telegram.org

    sleep 2
done
```

Ожидаемый результат: HTTP 302.

Проверка HTTPS предпочтительнее ICMP ping, поскольку измеряет доступность целевого сервиса через фактический прокси-маршрут.

## Проверка Docker

```bash
for container in lovrenta-backend-1 lovrenta-bot-1; do
    echo "=== $container ==="

    sudo docker exec "$container" python -c \
    'import httpx; print(httpx.get("https://api.telegram.org", proxy="http://10.77.240.1:8118", timeout=10).status_code)'
done
```

Проверка основного API:

```bash
curl -fsS https://lovrenta.ru/api/ready
```

## Проверка аварийного восстановления

```bash
sudo systemctl show lovrenta-vpn -p MainPID -p NRestarts

sudo systemctl kill --signal=SIGKILL lovrenta-vpn.service

sleep 15

sudo systemctl show lovrenta-vpn -p MainPID -p NRestarts

sudo systemctl status lovrenta-vpn --no-pager
```

После восстановления повторить проверку Telegram через SOCKS5 и Docker.

Не отключать основной сетевой интерфейс удалённого VPS для имитации сетевого сбоя без доступа к аварийной консоли.

## Резервная подписка

При наличии второго VPN-провайдера добавить подписку с именем backup.

Ручное переключение:

```bash
happ sub use backup
happ select --working
sudo systemctl restart lovrenta-vpn
```

Возврат:

```bash
happ sub use primary
happ select --working
sudo systemctl restart lovrenta-vpn
```

Встроенный failover используется для профилей подписки. Автоматическое переключение между независимыми подписками требует отдельной реализации.

## Обновление баз GeoIP и GeoSite

Перед обновлением сохранить текущие базы:

```bash
sudo mkdir -p /var/backups/lovrenta-vpn

sudo cp /usr/local/bin/geosite.dat \
  /var/backups/lovrenta-vpn/geosite.dat

sudo cp /usr/local/bin/geoip.dat \
  /var/backups/lovrenta-vpn/geoip.dat
```

Новые базы сначала загружаются во временный каталог. Необходимо проверить контрольные суммы, если они опубликованы, совместимость профилей и доступность Telegram.

При ошибке восстановить предыдущие базы:

```bash
sudo cp /var/backups/lovrenta-vpn/geosite.dat \
  /usr/local/bin/geosite.dat

sudo cp /var/backups/lovrenta-vpn/geoip.dat \
  /usr/local/bin/geoip.dat

sudo systemctl restart lovrenta-vpn
```

Не включать автоматическую замену рабочих баз без проверки и отката.

## Проверка после перезагрузки

```bash
sudo systemctl status lovrenta-vpn privoxy --no-pager

systemctl list-timers --all | grep lovrenta

sudo docker ps

sudo ss -ltnp | grep -E ':10810|:8118'

curl -fsS https://lovrenta.ru/api/ready
```

Дополнительно проверить Telegram через SOCKS5 и из обоих Docker-контейнеров.

## Безопасность

- VPN работает без root.
- SOCKS5 доступен только локально.
- Privoxy доступен только разрешённой Docker-сети.
- Основная маршрутизация VPS не изменяется.
- Подписки и секреты не хранятся в Git.
- TLS-проверка сертификатов не отключается.
- Необходимо контролировать срок действия VPN-подписки.
- Production-развёртывание Lovrenta выполняется вручную.
- Изменения VPN-инфраструктуры не должны требовать пересборки приложения при сохранении адреса Privoxy.