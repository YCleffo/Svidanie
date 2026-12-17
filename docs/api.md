# API

На запущенном стенде спецификация доступна по `GET /api/openapi.json`, интерактивный справочник — по `/api/docs`. Маршруты подключены в [app/main.py](../apps/backend/app/main.py). Pydantic проверяет входные данные на границе API.

| Область | Маршруты |
| --- | --- |
| Состояние | `/api/health`, `/api/ready` |
| Публичные настройки | `/api/branding`, `/api/catalog`, `/api/legal/{slug}` |
| Автор | `/api/identity/`, `/api/invitations`, `/api/media/`, `/api/community/` |
| Получатель | `/api/public/invitations/` |
| Платежи | `/api/payments/` |
| Администратор и поддержка | `/api/auth/`, `/api/admin/`, `/api/support/` |

Для закрытых методов нужна cookie соответствующей сессии. Изменяющие запросы браузера проходят проверку `Origin`. Конфликты ревизий требуют заново загрузить актуальное состояние перед сохранением. Операции оплаты сверяются с авторитетным серверным статусом.

В `/api/branding` поле `landingVideos` содержит ссылки только на видимые видео. Скрытые видео представлены значением `null`. `/api/admin/branding` возвращает и принимает `hiddenLandingVideoSources` со ссылками на скрытые видео, доступными только в админке. Обновление принимает прежний формат запроса с одним полем `landingVideos`.

Для списков `/api/admin/media`, `/api/admin/support/tickets`, `/api/admin/legal/{slug}` и `/api/admin/catalog/templates/{template_id}/versions` передайте `include_total=true`, чтобы получить объект с полями `items` и `total`. Счётчик учитывает фильтры и охватывает все страницы. Параметр `offset` отсчитывается с нуля, `limit` принимает от 1 до 100 записей. По умолчанию методы возвращают массив записей.

Содержимое шаблона каталога включает необязательную палитру `colors` (`accent`, `surface`, `ink` в HEX). Сервер проверяет контраст: текст к фону не ниже 4,5:1, главный цвет к фону не ниже 3:1, иначе отвечает `422`. Палитра входит в снимок версии шаблона; `PublicInvitation` возвращает её в `colors` и `null`, когда шаблон использует цвета тем.

`GET /api/admin/executor` возвращает реквизиты, ревизию и поля готовности. `PUT` с той же ревизией сохраняет реквизиты и общие контакты одним изменением, возвращает `409` при конфликте, а для ошибок полей — `422` с `detail[].loc` и `detail[].msg`. Пустые значения можно очистить передачей `null`. Публичный `GET /api/branding` по-прежнему возвращает только публичные настройки брендинга.

Юридические документы используют типы `offer`, `privacy`, `consent`, `cookies`. В админке доступны `GET /api/admin/legal-variables`, `GET /api/admin/legal/{slug}/template`, `POST /api/admin/legal-html` и `POST /api/admin/legal/{slug}/preview`. Последний возвращает итоговую статью, контрольный отпечаток `fingerprint` и списки неизвестных переменных, адресов ссылок с переменными и незаполненных реквизитов. При публикации сервер повторяет проверку и фиксирует результат. Если передан отпечаток, а результат подстановки успел измениться, сервер возвращает `409`. `GET /api/legal/{slug}` возвращает текущую вступившую в силу редакцию, `GET /api/legal/{slug}/revisions/{revision_id}` — конкретную. Исходный шаблон и снимок переменных публично не выдаются.

`GET /api/installation` сообщает `required` (сайт ещё закрыт) и `preview` (сайт открыт без платежей). `POST /api/admin/installation/public-preview` открывает сайт после проверки публичных условий. `POST /api/admin/installation/complete` отдельно подтверждает коммерческие платежи. Оба действия требуют пароля администратора и корректного Origin.

В списке медиа `kind` принимает `image`, `audio` или `video`. Параметр `search` ищет по идентификатору файла или автора, MIME-типу и виду файла. Список содержит метаданные, доступ к содержимому приватных файлов определяется маршрутами автора и получателя.

В `/api/admin/operations/queues` параметры `limit` и `offset` применяются к списку `review`. Общее число событий на проверке доступно в `receipts.review`, при отсутствии событий счётчик может отсутствовать.

[Безопасность](security.md) · [Платежи](payments.md)

### Пользователи

`GET /api/admin/creators` возвращает `id`, `display_name`, `username`, `invitations`, `orders`, `active_sessions` и поля `review_login`, `review_expires_at` для проверочных учёток. Поддерживаются `q` (имя, логин проверки, @username или UUID), `creator_id`, `offset`, `limit`. Telegram ID не раскрывается. `POST /api/admin/creators/{creator_id}/revoke-sessions` отзывает сессии одного пользователя. `POST /api/admin/creators/revoke-sessions` принимает `{current_password}` и возвращает `{revoked}` — число удалённых сессий, включая истёкшие. Массовый выход не зависит от фильтров, не затрагивает админов и не запрещает новый вход. Изменения требуют Origin и записываются в аудит.

`POST /api/identity/review-login` принимает `{login,password}` и при корректном Origin и действующем проверочном доступе возвращает `204` с cookie `creator_session`. Сессия действует до окончания проверочного доступа. Неверные, отозванные и истёкшие реквизиты возвращают `401`. `GET /api/identity/me` возвращает `telegram_linked`, равное `false` для проверочной учётки. Пароль выдаётся при [создании по SSH](deployment.md#доступ-покупателя-для-проверки-юkassой) и хранится в виде хеша.

### Управление администраторами

`PUT /api/admin/accounts/{account_id}` принимает `{login,current_password}`, `PATCH` — `{active,current_password}`, `DELETE` — `{current_password}`. Текущий пароль относится к инициатору. `POST /api/admin/accounts/{account_id}/reset-password` принимает `{current_password}` и возвращает `{delivery,temporary_password,expires_at}` с `Cache-Control: no-store`. Для привязанного Telegram `delivery=telegram`, пароль не возвращается; иначе `delivery=screen`, значение выдаётся один раз. Сброс действует 24 часа и отзывает прежние сессии. Неудачная доставка откатывает сброс. Собственный аккаунт нельзя удалить, отключить или сбросить этим API.

`POST /api/auth/login` и `GET /api/auth/me` возвращают признак `must_change_password`. Страница входа проверяет текущую сессию через `GET /api/auth/session`. Он возвращает данные действующей административной сессии либо `200` с `null`, если её нет. Ответ всегда содержит `Cache-Control: no-store`. Сессия с временным паролем не получает доступ к административным ресурсам. `POST /api/auth/change-password` принимает `{current_password,new_password}` (новый пароль от 12 до 128 символов), отзывает все сессии аккаунта и очищает cookie. Все изменяющие методы требуют разрешённого Origin. Секреты не включаются в аудит.

### Привязка Telegram администратора

`GET /api/auth/telegram` возвращает текущую привязку и запрос текущей административной сессии. `POST /api/auth/telegram/challenge` принимает текущий пароль и возвращает ссылку бота и `request_id`. После подтверждения ботом `POST /api/auth/telegram/confirm` с `request_id` сохраняет привязку. `POST /api/auth/telegram/cancel` отменяет запрос; `POST /api/auth/telegram/unlink` принимает текущий пароль и отвязывает Telegram. Изменения требуют разрешённого Origin и действующей административной сессии; токен хранится в виде хеша.

### Дублирование приглашения

`POST /api/invitations/{invitation_id}/duplicate` создаёт новый черновик автора и возвращает `201` с `InvitationView`. Заголовок `Idempotency-Key` (UUID) обязателен. Повтор с тем же ключом и источником возвращает ту же копию; независимое действие использует новый ключ. Проверяются сессия автора, Origin, принадлежность исходника, лимит открыток и доступность вложений. Сохраняются версия и снимок шаблона, контент и ссылки на медиа. Не переносятся права оплаты, публичный токен, срок действия, PIN, таймер открытия, ответы и уведомления. Существующий исходник не меняется.

### Отправка в Telegram

`POST /api/invitations/{invitation_id}/telegram-share?format=link` принимает необязательное тело `{text}` (до 1000 символов) и возвращает подготовленное сообщение для Mini App. `POST /api/invitations/{invitation_id}/telegram-share/chat` принимает `{text}` и отправляет форматированное сообщение в личный чат владельца с ботом, возвращая `{bot_url}`. Оба маршрута требуют сессию автора, разрешённый Origin, действующую опубликованную открытку и канонический HTTPS-адрес. Текст экранируется, ссылка скрыта в названии бренда. Получатель не задаётся через API. Повторная ручная отправка может создать новое сообщение.

### Расписание доставки

`GET /api/invitations/{invitation_id}/delivery` возвращает доступность функции и состояние расписания. `PUT` принимает `send_at` (ISO 8601 с часовым поясом) и возвращает одноразовую ссылку согласия только в ответе создания. `DELETE` отменяет ожидающую отправку. Все маршруты требуют сессию владельца, изменяющие — проверку Origin. Состояния: `awaiting`, `ready`, `sending`, `sent`, `cancelled`, `failed`, `uncertain`. Публичный API не раскрывает Telegram ID или хеш согласия. `GET /api/public/invitations/{token}/access` возвращает `server_time` для корректного отсчёта времени открытия.

### Согласование встречи

`MeetingPlan.negotiate` включает отдельное согласование после ответа accepted, `date_options` и `time_options` — необязательные списки до 7 уникальных вариантов для полей получателя. `InvitationView` и `PublicInvitation` возвращают `meeting_agreement` (nullable). `GET /api/invitations/{invitation_id}/meeting` и `GET /api/public/invitations/{token}/meeting` возвращают текущее согласование. `POST` на те же маршруты принимает `{version, action, details?}`. Действия: `propose`, `confirm`, `cancel`; details требуется только для propose и содержит date, time, place, location. Изменения сериализуются блокировкой строки приглашения; устаревшая версия даёт 409. Подтверждает только другая сторона, отмена завершает согласование. Не изменяются исходный ответ, платёжные права и публичный токен. Маршрут автора требует сессию владельца; публичный маршрут использует действующую ссылку, таймер и PIN. Все изменения требуют same-origin. Согласование отсутствует у обычных открыток, копий до первого ответа и отклонённых приглашений.

### Напоминание о встрече

`GET /api/invitations/{invitation_id}/reminder` возвращает доступность Telegram и текущее напоминание автора. `PUT` принимает `{version, meeting_at, lead_minutes}`: version — версия подтверждённого согласования либо 0 для обычного принятого приглашения; meeting_at — ISO 8601 с явным смещением UTC, локальные дата и время должны совпадать с ответом; lead_minutes — 15, 60 или 1440. `DELETE` отменяет ожидающее напоминание. Запросы требуют владельца, изменения — same-origin. Одно напоминание на приглашение; отправка хранится в PostgreSQL, сверяется со статусом и версией встречи перед доставкой. Отмена встречи, отзыв/истечение открытки и отключение Telegram-уведомлений исключают будущую отправку. При неоднозначном ответе провайдера повтор не выполняется.

`ScenarioCustomization.pages` — необязательный упорядоченный список до пяти объектов `{title, message, photo_id?}`. Заголовок — до 80 символов, текст — до 500. Страница должна содержать заголовок, текст или `photo_id` прикреплённого изображения. Изображение страницы показывается на ней, а не в основном послании. Поле хранится в существующем JSON содержимого приглашения, по умолчанию список пуст. Сценарий показывает страницы после основного послания до перехода к отдельным вложениям, приглашению или подарку. Создание, редактирование и копирование используют существующие проверки доступа и ревизии.

`ScenarioCustomization.media_layout` задаёт расположение прикреплённых файлов по UUID. Значения `above`, `below` и `step` доступны для фото, аудио и видео. `background` нельзя задавать для аудио. В редакторе этот вариант предлагается для фото, ранее сохранённое видео на фоне продолжает работать. Аудио без заданного расположения сохраняет прежний сквозной плеер.

### Персональные варианты оформления

`GET /api/identity/presets` возвращает до 15 шаблонов текущего автора. `PUT /api/identity/presets/{preset_id}` сохраняет вариант по UUID, `DELETE` удаляет только его из аккаунта (204). Повтор PUT с тем же UUID не создаёт дубликат. Поля: name (1–60 символов), template_id, theme, background, opening_effect. Сервер проверяет активный опубликованный шаблон, допустимость темы и фона, лимит записей; изменения требуют same-origin. Тема может быть базовой или её насыщенным вариантом с суффиксом `-vivid`, если базовая тема есть в шаблоне; для фона доступны палитры `pastel-vivid`, `warm-vivid`, `cool-vivid`, `gold-vivid` и `rainbow-vivid`. Результат содержит id и updated_at. Данные не содержат полей открытки и каскадно удаляются с аккаунтом. Сохранение оформления не публикует и не изменяет существующую открытку.

`GET /api/admin/analytics?days=30` дополнительно возвращает `active_creators` (уникальные авторы сохранившихся открыток когорты), `funnel.checkout` (открытки с заказом на публикацию), `funnel.paid` (открытки с подтверждённым реальным RUB или XTR capture), `funnel.paid_test` (открытки с mock/test capture), `templates` (массив `{template_id, funnel}` с теми же определениями). Одна открытка учитывается не более одного раза в каждой метрике; реальная и тестовая группы могут пересекаться. Все показатели доступны только администратору. Финансовая динамика по дате события остаётся независимой от когорты открыток.

### Промокоды

`POST /api/payments/quote` принимает существующий Checkout с `promo_code` (только publication), возвращает `code`, `original_amount_minor`, `amount_minor`, `currency` без создания заказа и резерва. `POST /api/payments/checkout` с кодом требует `expected_amount_minor`, равную заново рассчитанной цене. Недоступный код — 422, изменившаяся цена или существующий заказ с другой ценой — 409. `OrderView` и `AdminOrder` возвращают nullable `promo_code` и `original_amount_minor`. Оба маршрута требуют авторизацию владельца и same-origin. `GET /api/admin/promotions?limit=15&offset=0` возвращает `{items,total}`; `PUT /api/admin/promotions/{code}` создаёт (`revision:0`) или обновляет запись по текущей ревизии. Поля `percent`, `max_uses`, `scope` (test/live), `enabled`, `expires_at` (ISO с часовым поясом или null), `revision`; ответ добавляет code и used. Управление требует администраторскую сессию и same-origin для записи. Отключение не меняет цены существующих заказов.

### Подарочные сертификаты

`GET /api/payments/gifts?limit=15&offset=0` возвращает страницу сертификатов покупателя (`items`, `total`, `purchase_available`), включая order, order_id, status, issued, redeemed_at. `POST /api/payments/gifts/checkout` принимает UUID order_id (ключ повторного запроса), tariff_revision, currency (RUB/XTR), создаёт обычный платёжный заказ `product=gift_certificate`, `invitation_id=null`. `POST /api/payments/gifts/{order_id}/code` выпускает/заменяет код только для оплаченного неиспользованного сертификата покупателя. `POST /api/payments/gifts/redeem` принимает code, invitation_id, revision; возвращает invitation_id и expires_at. Гость не может выпустить или погасить код; все изменения требуют same-origin, цена определяется сервером. Погашение сериализуется блокировкой заказа, сертификата и целевого черновика; повтор на ту же открытку возвращает текущее право без второй публикации. Администратор видит финансовый заказ, но не код. Все ответы с сертификатами no-store.

Checkout поддерживает `publication_tier: standard|premium` (по умолчанию standard; premium допустим только при product=publication). Для Premium используются tariff id=6 в RUB и тариф product=premium в Stars, `tariff_revision` относится к выбранному тарифу. `GET /api/payments/config` возвращает `premium` и `premium_available`; Stars config включает тариф premium. `PUT /api/admin/payments/premium` использует существующий TariffView с проверкой ревизии и аудитом; Stars редактируется через `/api/admin/payments/stars/tariffs/premium`. В `TariffView` и ответах конфигурации RUB добавлено nullable-поле `old_amount_minor`, в контрактах Stars — nullable `old_amount_xtr`; если зачёркнутая цена задана, она должна быть больше настоящей. Она используется только для отображения. OrderView/AdminOrder возвращают `publication_tier`; у Premium-заказа extension_days=90 обозначает полный исходный срок публикации, edit_credits=3. Обычные публикации сохраняют extension_days=0 и срок 30 дней. Миграция 0046 сохраняет старые заказы; downgrade запрещён, если существуют Premium-заказы.

`POST /api/admin/finance/orders/{order_id}/recover` accepts provider_id (UUID) and confirm: true. Admin session and same-origin are required. Uses authenticated provider GET only; returns AdminOrder, never creates a new payment. Existing captured review orders require separate financial reconciliation.


### Обязательная инициализация production

`GET /api/installation` возвращает `{required: boolean}` без секретов. До завершения установки публичные API (кроме инфраструктурных проверок, чтения брендинга и входа администратора) возвращают 503 с `X-Installation-Required: true`. `GET /api/admin/installation` возвращает состояние мастера, версии и признаки готовности, без токена и ключей. `PUT /api/admin/installation/telegram` принимает `{token,password,revision}`, проверяет getMe и отсутствие webhook, сохраняет зашифрованный токен и сбрасывает подтверждение polling новой версии. `POST /api/admin/installation/complete` принимает `{password,confirm_live,confirm_fiscal}`, проверяет состояние установки и рабочий ключ и сохраняет момент завершения. Обе записи требуют административной сессии, same-origin и повторной проверки пароля; устаревшие ревизии возвращают 409. Ключ ЮKassa настраивается существующим API credentials. После завершения смена токена допускается только для того же Telegram bot ID.

`PUT /api/admin/metrica/oauth` принимает `client_id`, `password` и необязательный `client_secret`. Требуются административная сессия, проверка Origin и повторный ввод пароля. Пробелы по краям OAuth-ключей удаляются. Успешная запись сохраняет Client ID и шифрует секрет, если он передан. Ранее сохранённые токены, выбранный счётчик и незавершённая авторизация сбрасываются. `POST /api/admin/metrica/exchange` обменивает код с PKCE и возвращает `409`, если Яндекс отклонил ключи или код либо отсутствует разрешение `metrika:read`. `GET /api/admin/metrica/status` возвращает `vault_available`, публичный `client_id` и `can_refresh`. Для автоматического обновления нужны Client Secret и выданный Яндексом refresh-токен. Секрет и токены остаются на сервере.
