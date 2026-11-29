# Tulpar: как запустить и проверить прототип

**Tulpar** («тулпар» — крылатый конь из казахских легенд; слоган «Деньги за минуту») — прототип системы выдачи
микрокредитов (рынок Казахстана, суммы в KZT). Бренд, цвета и логотипы: `docs/FRONTEND.md`, раздел «Бренд: Tulpar».
Внутренние имена (папка `mfo-prototype/`, пакет `app`, настройки `MFO_*`) не менялись.
Стек: **FastAPI + sqlite3 (встроен в Python) + HTML/Tailwind CSS + JS fetch** (интерфейс на русском, казахском, английском и китайском), проверка лица по веб-камере на
**OpenCV (YuNet + SFace)**, Telegram-бот на aiogram. Docker не нужен.

## Быстрый старт (3 команды)

```bash
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env  — и впишите TELEGRAM_BOT_TOKEN
python run.py                 # сайт http://127.0.0.1:8001 + Telegram-бот
```
- Без токена бота: `python run.py --web-only` (только сайт).
- Модели для проверки лица (~38 МБ) скачиваются сами в папку `models/` при первом запуске.
- Подробно про бота: [`README_TELEGRAM.md`](README_TELEGRAM.md), про проверку лица: [`docs/FACE_AUTH_RU.md`](docs/FACE_AUTH_RU.md).
- Демо-данные для защиты (клиенты, заявки, оплаты, обращения, без лиц): `python seed/seed_demo.py` (см. [`seed/README.md`](seed/README.md)).

## Что нового в End-term (кратко)

| Возможность | Где на сайте | API | Тесты |
|---|---|---|---|
| **4 языка интерфейса: RU / KZ / EN / 中文** | переключатель в шапке каждой страницы (`/lang/zh`, запоминается в cookie `lang`) | `GET /api/i18n?lang=zh`; ошибки API переводятся при `?lang=`, cookie или `Accept-Language` | `tests/test_i18n.py` |
| **Восстановление пароля по лицу** | `/login` → «Забыли пароль?» → `/forgot-password` | `/api/auth/password-reset/start`, `/verify`, `/liveness`, `/complete` | `tests/test_password_reset.py` |
| **Поддержка (тикеты)** | круглая кнопка-сообщение справа внизу → `/support/my` (новое обращение + «Мои обращения» с диалогом, закрыть / открыть снова); без входа — `/support`; сотрудник — `/admin/support` | `/api/support/*` | `tests/test_support.py`, `tests/test_profile_and_pages.py` |
| **Профиль (только чтение)** | шапка → «Профиль» (`/profile`): данные регистрации; телефон и e-mail меняются сами, остальное — «Запросить изменение через поддержку» (тема «Личная информация») | `GET /api/me/profile`, `PATCH /api/me/contacts` | `tests/test_profile_and_pages.py` |
| **WeChat Pay (демо)** | окно оплаты платежа → вкладка WeChat Pay (зелёный логотип, одноразовый QR на 10 минут) | `POST /api/repayments/{id}/wechat-qr` | `tests/test_wechat_pay.py` |
| **Админка: поиск, аналитика, роли** | 4 страницы с боковым меню: `/admin` (статистика), `/admin/search` (поиск + карточка клиента), `/admin/applications` (одобрение заявок), `/admin/support` (обращения) | `GET /api/clients?q=`, `GET /api/search?q=`, `GET /api/analytics/portfolio`, `POST /api/clients/{id}/reset-biometrics` | `tests/test_admin_search.py` |
| **Демо-данные** | — | `python seed/seed_demo.py` | `tests/test_seed.py` |

Подробности — в разделе [«End-term: подробно»](#end-term-подробно) ниже.

## Структура проекта

Код разложен по **слоям**: запрос проходит сверху вниз (маршрут → бизнес-логика → база), и каждый слой
знает только о слоях ниже. Подробная схема и правила: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

```
mfo-prototype/
├── app/                    # веб-приложение (FastAPI)
│   ├── main.py             # только СБОРКА приложения: логи, лимиты, ошибки, подключение маршрутов
│   ├── api/                # слой маршрутов REST API (JSON), по модулю на сущность
│   │   ├── deps.py         # кто вызывает и что ему можно: JWT, 401/403, «только свои данные»
│   │   ├── schemas.py      # тела запросов (Pydantic)
│   │   ├── auth.py         # /api/auth/register, /login, /me
│   │   ├── clients.py      # /api/clients, работа (employment), документы, /api/employees
│   │   ├── applications.py # /api/applications: подача, проверки, решение сотрудника
│   │   ├── loans.py        # /api/loans, график платежей, оплата платежа
│   │   ├── password_reset.py # /api/auth/password-reset/*: забыли пароль -> лицо -> новый пароль
│   │   ├── support.py      # /api/support/*: обращения клиентов и гостей, ответы сотрудников, закрыть/открыть
│   │   ├── profile.py      # /api/me/profile, PATCH /api/me/contacts (только телефон и e-mail)
│   │   ├── admin.py        # /api/search, /api/analytics/portfolio, сброс биометрии (только admin)
│   │   └── i18n.py         # /api/i18n: все тексты интерфейса одного языка (RU / KK / EN / ZH)
│   ├── web/                # HTML-страницы (правила для команды: docs/FRONTEND.md, витрина: /styleguide)
│   │   ├── pages.py        # /, /register, /login, /logout, /dashboard, /profile, /forgot-password, /support,
│   │   │                   #   /support/my, /admin, /admin/search, /admin/applications, /admin/support,
│   │   │                   #   /lang/{ru|kk|en|zh}, /styleguide
│   │   ├── templates.py    # общий Jinja2 для всех страниц: t(), |money
│   │   ├── i18n.py         # языки: русский (по умолчанию), казахский, английский, китайский
│   │   ├── locales/        # ru.json, kk.json, en.json, zh.json — тексты интерфейса (одинаковые ключи)
│   │   ├── styles/app.css  # стиль: токены и общие классы (Tailwind)
│   │   ├── static/         # собранный app.css и общий app.js
│   │   ├── build_css.py    # сборка CSS:  python -m app.web.build_css
│   │   └── templates/      # HTML-шаблоны; components/ui.html — общие блоки (кнопка, карточка, статус...)
│   ├── services/           # слой бизнес-логики (ничего не знает про HTTP)
│   │   ├── approval.py     # чистые правила: одобрение, автопроверки, аннуитетный график
│   │   ├── loans.py        # заявка -> решение -> кредит с графиком -> оплата
│   │   ├── clients.py      # регистрация (+ биометрия), работа, удаление клиента
│   │   ├── documents.py    # сохранение загруженных документов
│   │   ├── auth.py         # проверка логина и пароля
│   │   ├── analytics.py    # отчёт по портфелю (только чтение):  python -m app.services.analytics
│   │   ├── password_reset.py # правила восстановления пароля: попытки, лимиты, одноразовый токен
│   │   ├── support.py      # правила обращений: темы, статусы new/in_progress/closed, кто может отвечать
│   │   ├── profile.py      # профиль клиента: ИИН маскируется, правила смены телефона и e-mail
│   │   ├── client_edit.py  # сотрудник меняет данные клиента из карточки: проверки, история, автоответ в обращение
│   │   ├── notify.py       # (необязательно) уведомление сотрудникам в Telegram о новом обращении
│   │   └── errors.py       # ошибки бизнес-правил (404/400), их переводит в ответ app/main.py
│   ├── db/
│   │   ├── database.py     # слой базы данных: ВСЕ SQL-запросы, 8 таблиц по ERD + Telegram
│   │   ├── search.py       # ОДИН поиск клиентов (ФИО/ID/ИИН/телефон/email) для /admin и для бота /find
│   │   ├── support.py      # SQL обращений (support_tickets, support_replies)
│   │   └── password_resets.py # SQL одноразовых сеансов восстановления пароля (только SHA-256)
│   ├── core/               # общее для всех слоёв
│   │   ├── config.py       # ВСЕ настройки проекта в одном месте (.env, лимиты, JWT, лицо, бот) + проверка
│   │   ├── security.py     # пароли (хеш) и JWT (HS256): выдача и проверка токенов
│   │   ├── logs.py         # логи: logs/app.log (запросы, ошибки) и logs/audit.log (кто что сделал)
│   │   └── rate_limit.py   # защита от спама запросами (slowapi): лимиты по IP, ответ 429
│   ├── face_auth/          # ВСЁ про проверку лица (подробно: docs/FACE_AUTH_RU.md)
│   │   ├── engine.py       # OpenCV: YuNet находит лицо и 5 точек, SFace делает вектор из 128 чисел
│   │   ├── matching.py     # косинусное сходство, лучшее из всех фото, обычный и зеркальный кадр
│   │   ├── liveness.py     # математика поворота головы (защита от фото на телефоне)
│   │   ├── service.py      # биометрия при регистрации, шаг 1 (сравнение) и шаг 2 (повороты головы)
│   │   ├── storage.py      # таблицы face_enrollments, face_references, face_challenges, face_tokens
│   │   ├── reasons.py      # причина отказа -> код reason_code для перевода на 4 языка
│   │   ├── gate.py         # без face_token заявку не принять (403), без биометрии не зарегистрироваться
│   │   └── router.py       # /api/face/enroll/*, /api/face/verify, /api/face/liveness, страница /face
│   ├── repayment_rules/    # ЧТО и КОГДА платить: просрочка, штраф, досрочное погашение (docs/REPAYMENT_RULES.md)
│   │   ├── rules.py        # чистые правила BR-1..BR-5
│   │   ├── service.py      # поля графика: Overdue, дни просрочки, штраф, сумма к оплате
│   │   ├── storage.py      # таблицы repayment_penalties, early_payoffs, early_payoff_items
│   │   └── router.py       # GET/POST /api/loans/{id}/early-payoff
│   └── payments/           # способы оплаты платежа (ДЕМО, деньги не списываются)
│       ├── cards.py        # проверка карты: Луна, тип (Visa/Mastercard/Mir...), срок ММ/ГГ, CVV
│       ├── storage.py      # таблицы payment_cards, kaspi_qr_sessions, payment_transactions
│       ├── qr.py           # маленький генератор QR-кода на чистом Python -> SVG (Kaspi QR)
│       ├── service.py      # чем оплачен платёж: карта / PayPal / Kaspi QR / WeChat Pay / manual
│       └── router.py       # /api/payment-methods/cards..., /api/repayments/{id}/kaspi-qr и /wechat-qr
├── bot/                    # Telegram-бот клиента, отдельная программа (см. README_TELEGRAM.md)
│   ├── main.py             # обработчики и long polling:            python -m bot
│   ├── service.py          # коды привязки, связи, чтение только своих данных
│   ├── staff.py            # список сотрудников и поиск клиента
│   ├── texts.py            # русские тексты, экранирование HTML
│   └── operator_cli.py     # команды оператора:  python -m bot.operator_cli issue --client-id 1
├── seed/                   # демо-данные: python seed/seed_demo.py (без лиц и фото)
├── run.py                  # одна команда: сайт (127.0.0.1:8001) + Telegram-бот
├── .env.example            # образец .env: все настройки с пояснениями (скопировать в .env)
├── requirements.txt        # библиотеки
├── pytest.ini              # настройки pytest
├── docs/
│   ├── ARCHITECTURE.md     # слои, правила зависимостей, путь запроса
│   ├── FRONTEND.md         # как делать страницы: стиль, блоки, переводы, чек-лист
│   ├── ERD.md              # ER-диаграмма (mermaid) и таблица связей
│   ├── REPAYMENT_RULES.md  # правила погашения: просрочка, штраф, досрочное погашение
│   ├── TEST_PLAN.md        # план тестирования
│   └── FACE_AUTH_RU.md     # как работает проверка лица (для защиты)
├── tests/
│   ├── conftest.py         # общая настройка тестов (временная БД и папка логов)
│   ├── test_approval.py    # тесты бизнес-правил
│   ├── test_api.py         # тесты API, внешних ключей, каскадного удаления, страниц
│   ├── test_logging.py     # тесты логов: события пишутся, пароли и ИИН не пишутся
│   ├── test_rate_limit.py  # тесты лимитов: после N запросов ответ 429 и WARNING в логе
│   ├── test_jwt.py         # тесты JWT: подпись, срок, подделка, /api/auth/*, cookie
│   ├── test_access.py      # тесты доступа: 401 без токена, 403 к чужим данным, права сотрудника
│   ├── test_face.py        # тесты проверки лица через API и face-гейта (нейросети подменяются)
│   ├── test_face_liveness.py # тесты математики поворота, зеркала, лучшего из фото
│   ├── test_face_enroll.py # тесты биометрии при регистрации
│   ├── test_payments.py    # тесты способов оплаты
│   ├── test_frontend.py    # тесты фронта: CSS, языки, переводы, безопасный переключатель языка
│   ├── test_i18n.py, test_password_reset.py, test_support.py, test_wechat_pay.py,
│   │   test_admin_search.py, test_seed.py   # тесты End-term
│   ├── face_fakes.py       # выдуманные «лица» для тестов
│   └── test_telegram.py, test_staff_launcher.py  # тесты бота и run.py
├── models/                 # создаётся сама: модели YuNet + SFace (в git не попадает)
├── uploads/                # сюда сохраняются загруженные документы
├── logs/                   # создаётся сама: app.log и audit.log (в git не попадает)
└── README_RUN.md           # эта инструкция
```

База `mfo.db` создаётся сама при первом запуске.

## База данных (по ERD команды)

8 таблиц: `clients`, `employees`, `employment`, `documents`, `loan_applications`, `client_checks`, `loans`, `repayments`.
Плюс служебные таблицы вне ERD: `face_enrollments`, `face_references` (биометрия: 3 вектора лица клиента, без картинок), `face_challenges` и `face_tokens` (задание на поворот головы и одноразовый токен проверки лица, хранится только SHA-256; создаёт `app/face_auth/storage.py`), таблицы оплаты `payment_cards` (только holder, тип, последние 4 цифры, срок, основная ли), `kaspi_qr_sessions`, `payment_transactions` (создаёт `app/payments/storage.py`) и таблицы Telegram-бота (`telegram_links`, `telegram_pairing_codes`, `telegram_link_attempts`).
Диаграмма и все связи описаны в [`docs/ERD.md`](docs/ERD.md).

**Что мы добавили к ERD** (это отмечено и в комментариях в `app/db/database.py`):
- `clients`: `email`, `password_hash`, `marital_status`, `created_at` нужны для регистрации и входа;
- `clients.lang`: язык, на котором клиент последний раз писал в поддержку (для автоответов); таблица `client_changes` — история правок карточки сотрудником (поле, старое / новое значение — ИИН, телефон, e-mail замаскированы, сотрудник, причина, обращение, время);
- `employees`: `password_hash` нужен для входа сотрудника;
- `loan_applications`: `term_months`, `purpose`, `approval_type`, `created_at` нужны для правила одобрения.

## 1. Установить Python 3.10+

- Скачать: https://www.python.org/downloads/
- **Windows:** при установке отметьте **«Add Python to PATH»**.
- Проверка: `python --version` (Windows) или `python3 --version` (macOS/Linux).

## 2. Создать виртуальное окружение (venv)

Откройте терминал **в папке проекта** `mfo-prototype`.

**Windows (PowerShell или cmd):**
```bat
python -m venv venv
venv\Scripts\activate
```
> Если PowerShell пишет, что выполнение скриптов запрещено, выполните один раз
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, затем снова `venv\Scripts\activate`.

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```
Если всё получилось, в начале строки появится `(venv)`.

## 3. Установить зависимости
```bash
pip install -r requirements.txt
```

## 4. Запустить сервер
```bash
python run.py              # сайт + Telegram-бот (нужен TELEGRAM_BOT_TOKEN в .env)
python run.py --web-only   # только сайт
```
- Сайт: **http://127.0.0.1:8001**
- Swagger (все эндпоинты): **http://127.0.0.1:8001/docs**
- Остановить: `Ctrl + C`
- Можно и без run.py: `uvicorn app.main:app --reload --port 8001`.
- При первом запуске в `models/` скачиваются модели для проверки лица (~38 МБ, нужен интернет).

> Ниже в примерах адрес `127.0.0.1:8000` — если вы запускали через `run.py`, используйте порт **8001**.

## Сотрудник по умолчанию (создаётся автоматически)

| Логин | Пароль | Роль |
|-------|--------|------|
| `admin` | `admin123` | admin (кредитный специалист) |

На странице входа одно поле: сотрудник вводит **логин** (`admin`), клиент вводит свой **email**.

## Правило одобрения

Доход клиента считается как **сумма `monthly_income` по всем его местам работы** (таблица `employment`).

| Сумма | Условие | status | approval_type |
|-------|---------|--------|---------------|
| ≤ 500 000 KZT | доход × 0.4 ≥ сумма / срок | Approved | Auto |
| ≤ 500 000 KZT | иначе | Rejected | Auto |
| > 500 000 KZT | всегда | Pending Admin Review, дальше решает сотрудник | Manual |

- Для каждой заявки записываются автопроверки в `client_checks`: `IIN_FORMAT`, `AGE_18`, `INCOME_DTI` (правило 40%), `AMOUNT_LIMIT`.
  В прототипе они информационные: решение принимает только правило из таблицы выше.
- Когда заявка получает статус **Approved** (автоматически или сотрудником), создаётся запись в `loans`
  (ставка 24% годовых) и **график из `term_months` ежемесячных платежей** в `repayments` (аннуитет: каждый месяц одинаковая сумма).
- Когда сотрудник принимает решение, в заявку записывается его `employee_id`.

## Эндпоинты API

| Метод | Путь | Таблица | Что делает |
|-------|------|---------|-----------|
| POST | `/api/clients` | clients | создать клиента (JSON) |
| GET | `/api/clients` | clients | список клиентов; `?q=` — поиск по ФИО (часть, любой регистр), ID, полному ИИН, телефону, email (ИИН в ответе замаскирован: `9901******56`) |
| GET | `/api/clients/{client_id}` | clients | один клиент + суммарный доход |
| DELETE | `/api/clients/{client_id}` | clients | удалить клиента (каскадно удаляет всё связанное); **только роль admin** |
| POST | `/api/clients/{client_id}/employment` | employment | добавить место работы |
| GET | `/api/clients/{client_id}/employment` | employment | места работы клиента |
| POST | `/api/clients/{client_id}/documents` | documents | загрузить файл (form-data: `doc_type`, `file`); файл попадает в `uploads/`, в БД пишутся путь и sha256 |
| GET | `/api/clients/{client_id}/documents` | documents | документы клиента |
| GET | `/api/employees` | employees | список сотрудников |
| POST | `/api/applications` | loan_applications (+ client_checks, loans, repayments) | подать заявку |
| GET | `/api/applications` | loan_applications | все заявки (можно `?client_id=1`) |
| GET | `/api/applications/{application_id}` | loan_applications | одна заявка |
| GET | `/api/applications/{application_id}/checks` | client_checks | автопроверки заявки |
| POST | `/api/applications/{application_id}/decision` | loan_applications (+ loans, repayments) | решение сотрудника `{"employee_id":1,"decision":"approve"/"reject"}` |
| GET | `/api/loans` | loans | все кредиты (можно `?client_id=1`) |
| GET | `/api/loans/{loan_id}` | loans | один кредит (сколько платежей оплачено) |
| GET | `/api/loans/{loan_id}/repayments` | repayments | график платежей |
| POST | `/api/repayments/{payment_id}/pay` | repayments, payment_transactions | отметить платёж как Paid. Необязательное тело `{"method": "card", "card_id": 1}` / `{"method": "paypal", "paypal_email": "..."}` / `{"method": "kaspi_qr", "qr_ref": "..."}`; без тела — `manual`, как раньше |
| GET | `/api/payment-methods/cards` | payment_cards | мои сохранённые карты (основная первой); только клиент |
| POST | `/api/payment-methods/cards` | payment_cards | добавить карту `{holder, number, expiry: "MM/YY", cvv, make_default}`; хранятся только holder, тип, последние 4 цифры и срок |
| POST | `/api/payment-methods/cards/{card_id}/default` | payment_cards | сделать карту основной |
| DELETE | `/api/payment-methods/cards/{card_id}` | payment_cards | удалить карту (если она была основной, основной станет следующая) |
| POST | `/api/repayments/{payment_id}/kaspi-qr` | kaspi_qr_sessions | одноразовый Kaspi QR (SVG) на сумму платежа, живёт 10 минут |
| POST | `/api/repayments/{payment_id}/wechat-qr` | kaspi_qr_sessions (provider=wechat) | одноразовый WeChat Pay QR (SVG), те же правила; оплата `{"method": "wechat_pay", "qr_ref": "..."}` |
| POST | `/api/auth/password-reset/start` | password_resets | шаг 1 восстановления пароля: `{identifier}` (email, телефон или ИИН); ответ одинаковый для всех |
| POST | `/api/auth/password-reset/verify` | password_resets, face_challenges | шаг 2: снимок лица (`reset_id`, `file`); макс. 3 попытки |
| POST | `/api/auth/password-reset/liveness` | face_challenges, password_resets | шаг 3: повороты головы; успех -> одноразовый `reset_token` (10 минут) |
| POST | `/api/auth/password-reset/complete` | clients | `{reset_token, new_password, new_password_confirm}`; все старые сеансы клиента завершаются |
| POST | `/api/support/tickets` | support_tickets | клиент: новое обращение `{topic, subject, message}` |
| GET | `/api/support/tickets` | support_tickets | клиент — свои; сотрудник — вся очередь (`?status=new`, `in_progress` или `closed`) |
| GET | `/api/support/tickets/{ticket_id}` | support_tickets, support_replies | обращение с перепиской (владелец или сотрудник) |
| POST | `/api/support/tickets/{ticket_id}/replies` | support_replies | ответ (ответ сотрудника переводит `new` -> `in_progress`) |
| POST | `/api/support/tickets/{ticket_id}/status` | support_tickets | сотрудник: смена статуса |
| POST | `/api/support/tickets/{ticket_id}/close`, `/reopen` | support_tickets | клиент: закрыть / открыть снова своё обращение |
| GET | `/api/me/profile` | clients, employment, documents | клиент: свой профиль (ИИН замаскирован) |
| PATCH | `/api/me/contacts` | clients | клиент: сменить телефон и/или e-mail (другие поля → 422) |
| PATCH | `/api/clients/{client_id}` | clients, client_changes (+ support_replies) | сотрудник: изменить ФИО, дату рождения, адрес, семейное положение, телефон, e-mail; ИИН — только admin. Обязательно `reason`, необязательно `ticket_id` (автоответ клиенту в обращение). Повтор ИИН / e-mail / телефона → 409 |
| GET | `/api/clients/{client_id}/changes` | client_changes | сотрудник: история изменений карточки (ИИН, телефон, e-mail замаскированы) |
| POST | `/api/support/public` | support_tickets | БЕЗ входа (не могу войти): `{name, contact, topic, message}`, лимит 5/мин |
| GET | `/api/search?q=` | clients, loan_applications, loans | сотрудник: один поиск по клиентам, заявкам и займам |
| GET | `/api/analytics/portfolio` | все | сотрудник: показатели портфеля + клиенты + обращения по статусам |
| POST | `/api/clients/{client_id}/reset-biometrics` | face_references | **только admin**: сбросить биометрию (клиент пройдёт её заново), пишется в audit.log |
| GET | `/api/i18n?lang=zh` | — | словарь интерфейса (без входа) |
| POST | `/api/face/enroll/start` | face_enrollments | «Пройти биометрию» при регистрации: `enroll_id` + случайный порядок поворотов `steps` (вход не нужен) |
| POST | `/api/face/enroll/finish` | face_enrollments, face_references | кадры «прямо» и поворотов (`enroll_id`, `frames_front`, `frames_right`, `frames_left`); если живой человек — одноразовый `enrollment_token` для регистрации |
| POST | `/api/face/verify` | face_references, face_challenges | шаг 1: снимок «смотрите прямо» (form-data `file` или `image_base64`) сравнивается с биометрией клиента; при совпадении выдаётся задание `challenge_id` + порядок поворотов `steps` |
| POST | `/api/face/liveness` | face_challenges, face_tokens | шаг 2: кадры поворотов (`challenge_id`, `frames_right`, `frames_left`); если повороты настоящие, выдаётся одноразовый `face_token` |

> **Face-гейт:** клиент может подать заявку (`POST /api/applications`) только с полем `face_token` из успешной
> проверки лица (одноразовый, живёт 5 минут). Без него ответ **403**. Сотрудник, заводящий заявку за клиента, проверку не проходит.

> API защищён JWT (см. раздел «JWT-авторизация» ниже). В `/docs` сначала нажмите **Authorize**.

## 5. Тестовый сценарий через сайт

1. http://127.0.0.1:8000/register: зарегистрируйте клиента
   - IIN `050101500123`, Birth date `2005-01-01`, Email `client@test.kz`, Password `pass123`;
   - Employer `Kaspi`, **Monthly income `300000`**, приложите любую картинку как паспорт
     и нажмите **«Пройти биометрию»** (разрешите доступ к камере): смотрите прямо, потом поверните голову
     вправо и влево по подсказке. Без биометрии регистрация не пройдёт.
   - Проверка ошибки: с IIN `123` появится сообщение «exactly 12 digits».
2. Войдите как `client@test.kz` / `pass123`.
3. Каждая заявка: **Submit application** → страница `/face` (разрешите доступ к камере) → **Начать проверку**.
   Смотрите прямо, потом поверните голову вправо и влево по подсказке (порядок случайный).
   Если лицо совпало и повороты настоящие, заявка отправится сама; если нет, заявка не отправляется.
   Заявка **400000 на 12 мес.** даёт **Approved (Auto)**, в «My loans» появится кредит. Нажмите **Schedule**, чтобы увидеть 12 платежей по 37 823,84 ₸.
4. Заявка **400000 на 1 мес.** даёт **Rejected (Auto)**: 400 000 больше 40% от 300 000.
5. Заявка **1000000 на 12 мес.** даёт **Pending Admin Review (Manual)**.
6. Logout, затем войдите как `admin` / `admin123`. Нажмите **Checks** у заявки (видно `AMOUNT_LIMIT: MANUAL_REVIEW`), потом **Approve**.
   В колонке «Reviewed by» появится имя сотрудника, а в «Issued loans» появится второй кредит.
7. Снова войдите как клиент: заявка на 1 000 000 в статусе **Approved (Manual)**, у неё есть кредит и график.
   Нажмите **Pay** у первого платежа: откроется окно **«Оплата платежа»** со способами оплаты (см. ниже).
   Выберите способ и нажмите **Оплатить**: платёж станет **Paid** (рядом виден способ, например `Visa •••• 4242`),
   а в столбце «Paid» будет 1 / 12.

### Окно оплаты (ДЕМО: настоящих списаний нет)

- **💳 Карта.** «+ Добавить карту»: имя держателя, номер (проверка Луна прямо в форме и на сервере), срок `ММ/ГГ`
  (не в прошлом), CVV (3 цифры, у Amex 4). Сервер хранит **только** имя, тип карты, последние 4 цифры и срок —
  полный номер и CVV не сохраняются нигде. Первая карта сама становится **основной**; основная карта выбрана
  в окне заранее. У каждой карты есть «Сделать основной» и ✕ (удалить). Тестовые номера: `4242 4242 4242 4242`
  (Visa), `5555 5555 5555 4444` (Mastercard).
- **PayPal.** Введите e-mail, после «Оплатить» имитируется переход в PayPal и возврат.
- **Kaspi QR.** Сервер рисует QR-код на сумму платежа (свой генератор, без CDN). Кнопка **«Я оплатил»**
  подтверждает оплату. QR одноразовый, живёт 10 минут и подходит только к своему платежу.
- В `logs/audit.log`: `card_added` (тип и последние 4 цифры), `card_default_set`, `card_deleted`, `kaspi_qr_created`,
  `payment_paid ... paid_with=card|paypal|kaspi_qr|manual`.

## 6. Тестовый сценарий через Swagger (/docs)

Откройте http://127.0.0.1:8000/docs. У каждого эндпоинта нажмите **Try it out**, затем **Execute**.

1. `POST /api/clients` с телом-примером (уже заполнено). Ответ 201, запомните `client_id` (например 1).
2. `POST /api/clients/1/employment` с телом `{"employer_name":"Kaspi","position":"Analyst","monthly_income":300000}`.
3. `POST /api/clients/1/documents`: выберите файл. В ответе будут `file_path` и `file_hash`.
4. `GET /api/clients/1` покажет `total_monthly_income: 300000`.
5. `POST /api/applications` три раза (вы вошли через Authorize как `admin`, поэтому `face_token` не нужен):
   - `{"client_id":1,"requested_amount":400000,"term_months":12}` даёт Approved / Auto и `loan_id`;
   - `{"client_id":1,"requested_amount":400000,"term_months":1}` даёт Rejected / Auto;
   - `{"client_id":1,"requested_amount":1000000,"term_months":12}` даёт Pending Admin Review / Manual.
6. `GET /api/applications/3/checks` вернёт 4 проверки.
7. `GET /api/employees` вернёт сотрудника с `employee_id = 1`.
8. `POST /api/applications/3/decision` с телом `{"employee_id":1,"decision":"approve"}` даёт Approved и `employee_id: 1`.
9. `GET /api/loans` вернёт 2 кредита. `GET /api/loans/1/repayments` вернёт 12 платежей.
10. `POST /api/repayments/1/pay` даёт `Paid`. Повторный вызов вернёт 400 «already paid».
11. **Проверка внешнего ключа:** `POST /api/clients/999/employment` вернёт 400 «FOREIGN KEY constraint failed».
12. **Проверка каскадного удаления (по желанию):** `DELETE /api/clients/1`. После этого заявки, проверки, кредиты и платежи этого клиента тоже исчезнут.

## 7. Автотесты (pytest)

При активированном venv в папке проекта:
```bash
pytest
```
Исходные сценарии этого файла по-прежнему входят в набор (24 теста в `test_api.py` и `test_approval.py`). Полный `pytest` вместе с Telegram-ботом описан в [`README_TELEGRAM.md`](README_TELEGRAM.md). Сайт и бот одной командой: `python run.py` (порт сайта по умолчанию 8001). Тесты используют временную базу, поэтому ваш `mfo.db` не трогают.
- `tests/test_approval.py`: правило одобрения (границы 500 000 и 40%), автопроверки, график платежей.
- `tests/test_api.py`: создание клиента, уникальность ИИН, суммирование дохода, загрузка документа с sha256,
  полный процесс с тремя заявками и решением сотрудника, оплата платежа, **FOREIGN KEY** (API и напрямую в SQLite),
  связь 1-к-1 «заявка → кредит» (UNIQUE), **ON DELETE CASCADE**, HTML-регистрация и вход, наличие всех эндпоинтов в `/docs`.

## 8. Как сбросить базу данных

Остановите сервер (`Ctrl + C`), затем удалите `mfo.db` и, если нужно, файлы в `uploads/` (кроме `.gitkeep`):
- Windows: `del mfo.db`
- macOS/Linux: `rm mfo.db`

При следующем запуске база создастся заново: пустая, но с сотрудником `admin`.

Посмотреть таблицы глазами можно в бесплатной программе **DB Browser for SQLite**, открыв `mfo.db`.

## 9. Логи

Сайт пишет логи в консоль и в папку `logs/` (она создаётся сама). Используется стандартный модуль Python `logging`,
настройка лежит в `app/core/logs.py`.

| Файл | Что внутри |
|------|------------|
| `logs/app.log` | каждый HTTP-запрос (метод, путь, статус, время в мс, IP, пользователь), ошибки с traceback, а также копия строк аудита |
| `logs/audit.log` | журнал безопасности: **кто, что и когда** сделал |

События в `audit.log`: `register_ok` / `register_failed`, `login_ok` / `login_failed`, `logout`, `document_uploaded`,
`application_submitted`, `application_decided`, `loan_issued`, `payment_paid`, `client_deleted`,
`face_verify` (шаг 1: `match` и `score`, сам снимок не пишется), `face_liveness` (шаг 2: `passed` и насколько
повернулась голова), `face_token_issued`, `face_gate_denied` (заявка без
действующего `face_token`), `rate_limited` (превышен лимит запросов, см. раздел 10).

Пример:
```
2026-11-09 12:53:17,384 WARNING mfo.audit event=login_failed ip=127.0.0.1 user=anon login=ad***
2026-11-09 12:53:17,401 INFO mfo.audit event=login_ok ip=127.0.0.1 user=anon role=employee user_id=1
2026-11-09 12:53:17,445 INFO mfo.audit event=logout ip=127.0.0.1 user=employee:1
```

Правила:
- **Не пишем в логи** пароль, хеш пароля, ИИН, телефон, cookie и токены. Логин при неудачном входе маскируется (`ad***`).
- Всё, что ввёл пользователь, очищается от переносов строк, чтобы нельзя было подделать строку лога (log injection).
- Файлы ротируются: при 1 МБ `app.log` становится `app.log.1` и т. д. Хранится 5 старых `app.log` и 20 старых `audit.log`.
- 4xx/5xx-ответы и неудачные входы пишутся с уровнем `WARNING`, падения кода с уровнем `ERROR`.

Настройка через переменные окружения: `MFO_LOG_DIR` (папка, по умолчанию `logs`), `MFO_LOG_LEVEL` (`DEBUG`, `INFO`, `WARNING`...).

Полезные команды (macOS/Linux):
```bash
tail -f logs/app.log                         # смотреть запросы в реальном времени
grep login_failed logs/audit.log             # все неудачные входы
grep "user=employee:1" logs/audit.log        # всё, что сделал сотрудник 1
```

## 10. Защита от спама запросами (rate limit)

Библиотека **slowapi** считает запросы с каждого IP-адреса. Значения лимитов задаются в `app/core/config.py`, сам ограничитель лежит в `app/core/rate_limit.py`.

| Что | Лимит по умолчанию | Переменная |
|-----|--------------------|------------|
| Вход `POST /login` и регистрация `POST /register` | 5 в минуту | `MFO_RATE_LIMIT_AUTH` |
| Подача заявки `POST /api/applications`, загрузка документов `POST /api/clients/{id}/documents`, проверка лица `POST /api/face/verify`, добавление карты `POST /api/payment-methods/cards` и Kaspi QR | 10 в минуту | `MFO_RATE_LIMIT_SUBMIT` |
| Все остальные адреса (API и страницы) | 60 в минуту | `MFO_RATE_LIMIT_DEFAULT` |

- У каждого адреса свой счётчик. `/api/clients/1` и `/api/clients/2` считаются одним адресом, поэтому перебор id лимит не обходит.
- Окно «скользящее»: «5 в минуту» значит не больше 5 запросов за любые 60 секунд подряд.
- При превышении ответ **429 Too Many Requests** и заголовок `Retry-After` (сколько секунд ждать).
  Формы входа и регистрации показывают ошибку на странице, API отвечает JSON `{"detail": "Too many requests..."}`.
- В `logs/app.log` каждый заблокированный запрос записывается как `WARNING ... status=429`. В `logs/audit.log` пишется
  `WARNING event=rate_limited`, но не чаще одного раза в минуту на IP и лимит. Иначе спамер мог бы забить журнал
  аудита, и ротация удалила бы старые важные записи.

Лимиты меняются в `.env` (образец в `.env.example`). Формат: `<число>/<second|minute|hour|day>`, несколько лимитов через `;`:
```
MFO_RATE_LIMIT_AUTH=5/minute;50/hour
```
Сайт берёт из `.env` только эти три переменные. Переменная окружения важнее файла. Если значение записано с ошибкой,
используется значение по умолчанию и в лог пишется `WARNING` (защита не выключается молча). После изменения
перезапустите сервер.

## Частые проблемы

- `uvicorn` не найден: не активирован venv или не установлены зависимости. Можно запустить так: `python -m uvicorn app.main:app --reload`.
- `Address already in use`: порт занят, запустите `uvicorn app.main:app --reload --port 8001`.
- Страница без стилей: не собран `app/web/static/app.css` — `python -m app.web.build_css` (CSS лежит в репозитории, интернет для страниц не нужен).
- Ошибка `no such column` после обновления кода: удалите старый `mfo.db` (см. раздел 8), потому что схема изменилась.

## Ограничения прототипа (честно)

- JWT нельзя отозвать до истечения срока (нет чёрного списка токенов): после выхода украденный токен живёт до `exp`.
  Исключение: после восстановления пароля все старые токены клиента перестают работать (`clients.password_changed_at`).
- Восстановление пароля: ответ на шаге 1 одинаковый для любых данных, а «нет аккаунта» и «нет биометрии» дают
  один и тот же ответ. Но тот, кто знает чужой email и покажет чужое лицо, поймёт по ответу «не совпало», что
  биометрия у аккаунта есть (без лица владельца войти всё равно нельзя). Попытки лица ограничены (3 на сеанс, 5 сеансов в час на аккаунт).
- Причины отказа проверки лица приходят с кодом `reason_code` (`app/face_auth/reasons.py`) и показываются на 4 языках; поле `reason` осталось русским для совместимости.
- Пароли хешируются SHA-256 без соли. В реальной системе нужен bcrypt или argon2.
- Автопроверки `IIN_FORMAT` и `AGE_18` пока не влияют на решение.
- Счётчики rate limit хранятся в памяти: сбрасываются при перезапуске, а при нескольких воркерах uvicorn у каждого
  свой счётчик. В реальной системе нужно общее хранилище (Redis). За обратным прокси (nginx) все запросы приходят
  с IP прокси и делят один лимит: нужно настроить доверенный заголовок `X-Forwarded-For`.
- Ставка одна для всех (24% годовых), просрочки и штрафы не считаются.
- Оплата — демо: карта, PayPal, Kaspi QR и WeChat Pay не подключены к настоящим платёжным системам. Номер карты проходит через
  наш сервер (только для проверки и сразу забывается); в реальной системе карту вводят в форме банка/эквайера (PCI DSS),
  а сервер получает только токен.
- Проверка лица защищает от фото на телефоне поворотами головы, но заранее записанное видео с поворотами может пройти (см. `docs/FACE_AUTH_RU.md`).

## JWT-авторизация

Вход на сайте и через API подтверждается **JWT-токеном** (HS256, подпись секретом сервера, `app/core/security.py`).
Раньше в cookie лежал просто `client_id`/`employee_id`, и его мог подменить кто угодно; теперь это
подписанный токен в HttpOnly-cookie `access_token`, изменённый или просроченный токен не принимается.

API (раздел **auth** в `/docs`, кнопка **Authorize** работает с логином и паролем):

| Метод | Адрес | Что делает |
|---|---|---|
| POST | `/api/auth/register` | регистрация клиента (JSON, как `/api/clients` + `employer_name`, `position`, `monthly_income`), сразу возвращает токен |
| POST | `/api/auth/login` | форма `username` (email клиента или логин сотрудника) + `password`, возвращает `access_token` |
| GET | `/api/auth/me` | кто владелец токена, заголовок `Authorization: Bearer <token>` |

Пример:
```bash
curl -X POST http://127.0.0.1:8001/api/auth/login -d "username=admin&password=admin123"
curl http://127.0.0.1:8001/api/auth/me -H "Authorization: Bearer <access_token>"
```

Настройки в `.env`: `MFO_JWT_SECRET` (обязательно задайте на сервере, минимум 32 символа) и
`MFO_JWT_EXPIRE_MINUTES` (по умолчанию 60).

### Кто что может в API

Все `/api/*` защищены. Без токена ответ **401**, к чужим данным **403**.

| Кто | Доступ |
|---|---|
| без входа | только `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/clients` (регистрация), `/api/auth/password-reset/*`, `POST /api/support/public`, `GET /api/i18n` |
| клиент | только свои данные: профиль, работа, документы, свои заявки (подача только за себя), свои кредиты, график и оплата своих платежей; списки `/api/applications` и `/api/loans` всегда только свои |
| сотрудник `credit_officer` | список и поиск клиентов, `/api/employees`, автопроверки и решение по заявке, аналитика, очередь поддержки |
| сотрудник `admin` | всё, что может credit_officer, **плюс** удаление клиента и сброс биометрии (у credit_officer — 403) |

Решение по заявке записывается на сотрудника **из токена**: поле `employee_id` в теле
необязательно, а если оно не совпадает с токеном, ответ 403.

Страницы `/dashboard` и `/admin` обращаются к API со своей cookie `access_token`, отдельный заголовок им не нужен.
В `/docs` нажмите **Authorize**, введите логин и пароль (например `admin` / `admin123`), и все запросы пойдут с токеном.

## End-term: подробно

### Языки интерфейса (RU / KZ / EN / 中文)
- Основа — система команды из `docs/FRONTEND.md` (Сарван): переключатель в шапке `/lang/ru|kk|en|zh?next=...`
  ставит cookie `lang` (на год). Без cookie — язык браузера (`Accept-Language`, `kz` = `kk`), иначе русский.
  У `<html lang>` правильный код (`zh-CN` для китайского).
- Тексты — `app/web/locales/ru.json`, `kk.json`, `en.json`, `zh.json` (одинаковые ключи, префикс = страница:
  `support.*`, `fp.*`, `report.*`, `api.*`...). `tests/test_frontend.py` и `tests/test_i18n.py` проверяют, что у КАЖДОГО ключа
  есть все 4 языка и одинаковые `{подстановки}`.
- Ошибки API (`detail`) переводятся, только если клиент выбрал язык (`?lang=zh`, cookie `lang` или `Accept-Language`).
  Без выбора ответ точно как раньше (английский) — программы, бот и старые тесты не ломаются.
- Новый фронтенд может брать словарь из `GET /api/i18n?lang=zh` (JSON), шаблоны используют `{{ t("ключ") }}`, JS — `t("ключ")`.

### Восстановление пароля по лицу
1. `/login` → «Забыли пароль?» → `/forgot-password`, ввести email / телефон / ИИН. Ответ одинаковый для всех (не выдаёт, есть ли аккаунт).
2. Камера: «смотрите прямо» → сравнение с биометрией → повороты головы (как перед заявкой). Максимум 3 попытки на сеанс, сеанс живёт 10 минут.
3. Успех → одноразовый `reset_token` (10 минут, в базе только SHA-256) → новый пароль два раза.
4. Пароль меняется, **все старые сеансы (JWT) клиента завершаются**, в `audit.log` события `password_reset_*` (без пароля, токена, email).
5. Если биометрии нет (или аккаунта нет) — сообщение «обратитесь в поддержку» и ссылка на `/support`.

### Поддержка
- Клиент: круглая кнопка-сообщение справа внизу на любой странице → `/support/my`. Темы: займ / оплата / вход и биометрия /
  **личная информация** / **другое**. «Мои обращения» со статусами: нажатие раскрывает диалог (ответ, «Закрыть обращение»,
  «Открыть снова» → статус снова `new`): `POST /api/support/tickets/{id}/close` и `/reopen` (только автор).
- Не может войти: `/support` — форма без входа (имя + email/телефон), лимит 5 обращений в минуту с IP.
- Сотрудник: `/admin/support`: фильтры по статусу и теме (`?status=&topic=`), диалог, ответ, смена статуса `new → in_progress → closed`;
  обращения «Личная информация» выделены золотом (сначала сверить документы).

### Профиль клиента
- `/profile` (шапка → «Профиль»): ФИО, ИИН (замаскирован), дата рождения, адрес, семейное положение, работа, документы, биометрия — **только просмотр**.
- Телефон и e-mail клиент меняет сам: `PATCH /api/me/contacts {"phone", "email"}` — проверка формата, e-mail должен быть свободен (409),
  в `audit.log` — только имена полей (`fields=email,phone`), не сами значения. Любое другое поле в запросе → 422.
- Остальное — кнопка «Запросить изменение через поддержку»: `/support/my?topic=personal_info&field=address` (форма заполнена).
- Контакты поддержки (подвал каждой страницы, страницы поддержки, `/help` бота): почта **tulparcredit@gmail.com**, телефон
  **+7 (700) 000-00-00 — вымышленный демо-номер**. Меняются в одном месте: `SUPPORT_EMAIL`, `SUPPORT_PHONE` в `app/core/config.py`.
- Необязательно: уведомление сотрудникам в Telegram (тот же бот, `MFO_TELEGRAM_STAFF_IDS`), только номер и тема; выключить: `MFO_SUPPORT_TELEGRAM_NOTIFY=0`.

### WeChat Pay (демо)
- В окне оплаты вкладка **WeChat Pay** с зелёным логотипом (inline SVG, без картинок и CDN): одноразовый QR на 10 минут для
  ОДНОГО платежа и ТОЛЬКО владельца займа; кнопка «Я оплатил» подтверждает. В истории: `WeChat Pay`, в логе `paid_with=wechat_pay`.
- QR Kaspi нельзя использовать как WeChat и наоборот; для досрочного погашения QR не принимается (карта или PayPal).

### Админка
- Боковое меню, 4 страницы. `/admin` — статистика (`GET /api/analytics/portfolio`): клиенты, заявки, доля одобрений, выдано, средний займ, собрано,
  остаток, просрочка, открытые обращения + полоски по статусам. `/admin/applications` — очередь на одобрение, автопроверки, все заявки, кредиты.
- `/admin/search` (клик по клиенту — карточка справа): один запрос ищет клиентов, заявки и займы — по части ФИО (любой регистр, кириллица и казахские
  буквы, ё = е), ID (`12` или `#12`), полному ИИН (12 цифр; часть ИИН не ищется), телефону в любом формате, email. ИИН в ответе маскируется.
- Роли: `admin` — всё; `credit_officer` (в демо: `officer` / `officer123`) — без удаления клиентов и сброса биометрии (403, кнопки неактивны).
- Telegram-бот `/find` использует тот же поиск по ФИО (`app/db/search.py`).
- **Изменение данных клиента** (например, сменил фамилию): клиент пишет в поддержку (тема «Личная информация») → сотрудник
  просит прислать документ на почту → в `/admin/support` жмёт «Открыть карточку клиента» → карточка открывается в режиме правки,
  обращение уже выбрано → меняет поля, пишет причину («Документ получен по email»), «Сохранить карточку».
  Клиент видит новые данные в `/profile` (с пометкой «Данные обновлены сотрудником»), в обращение приходит автоответ со списком
  полей на языке клиента. В карточке — «История изменений». В `audit.log`: `event=client_edited employee_id=… client_id=…
  fields=full_name note="…" ticket_id=…` — только имена полей, без значений. ИИН меняет только `admin` (credit_officer → 403).

### Демо-данные
```bash
python seed/seed_demo.py --reset     # ТОЛЬКО для демо: пересоздать mfo.db
python run.py --web-only             # сайт без бота; модели лица скачаются при первой проверке лица
```
Клиенты входят по email из `seed/demo_data.json` с паролем `demo1234`. Лиц в демо-данных нет: биометрию проходят камерой.

### Рекомендация по структуре (на будущее, не сделано)
Критерии End-term просят `src/` и `seed/` в корне репозитория. Мы **не переносили** код, чтобы не ломать работу
команды, которая сейчас переписывает фронтенд. Перенос `mfo-prototype/app` → `src/app` лучше сделать одним отдельным
коммитом после слияния фронтенда (поправить пути в `run.py`, `pytest.ini`, `tests/conftest.py`, README).
