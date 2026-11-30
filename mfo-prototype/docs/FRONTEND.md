# Фронтенд: как делать страницы, чтобы они выглядели одинаково

Стиль — бренд **Tulpar** (см. раздел «Бренд: Tulpar» ниже): светлый фон, белые карточки, бирюзовый и золотой,
крупные суммы в ₸, цветные статусы. Технически это **Tailwind CSS** (без Node.js) + **Jinja-шаблоны** +
**русский, казахский, английский и китайский**.

Живые примеры всех блоков: **http://127.0.0.1:8001/styleguide** — открывайте и копируйте оттуда.
Готовые образцы страниц: `login.html` (простая форма), `dashboard.html` (таблицы, окно оплаты),
`admin.html` (карточки решений, таблицы).

## Что уже готово (Сарван — архитектура и безопасность)

**Основа, на которой строятся все страницы:**
- **Тема «спокойный финтех»** (`styles/app.css`): цвета, шрифты с казахскими буквами, скругления, тени
  и общие классы — кнопки, карточки, поля, статусы, таблицы, уведомления, окно оплаты.
- **Сборка CSS без Node.js** (`build_css.py`): одна команда, Tailwind скачивается сам, контрольная сумма проверяется.
- **Два языка** (`i18n.py`, `locales/ru.json`, `kk.json`): русский по умолчанию и казахский, переключатель
  «Рус / Қаз» в шапке, выбор запоминается; ошибки форм на языке пользователя, API остаётся на английском.
- **Общие блоки** (`components/ui.html`): `button`, `card`, `page_header`, `status`, `field`, `alert`, `empty_state`.
- **Общий JavaScript** (`static/app.js`): `esc()`, `money()`, `t()`, `statusChip()`, `show()`.
- **Общий макет** `base.html` (старый Bootstrap-макет `base_legacy.html` удалён: все страницы переведены).
- **Витрина** `/styleguide`, этот гайд и **тесты** `tests/test_frontend.py` (одинаковые ключи в обоих языках,
  все тексты существуют, переключатель языка не уводит на чужой сайт).

**Страницы-образцы:**
- **Вход** `login.html`.
- **Кабинет клиента** `dashboard.html`: заявка, мои заявки и кредиты, график платежей, окно оплаты
  (карта / PayPal / Kaspi QR), досрочное погашение.
- **Кабинет сотрудника** `admin.html`: блок «Ждут вашего решения», автопроверки, все заявки, выданные кредиты.

Казахские тексты — черновик Сарвана, их нужно вычитать (задача ниже).

## Бренд: Tulpar

**Название.** Тулпар — крылатый конь из казахских легенд: быстрый, надёжный, «свой». Отсюда слоган
**«Деньги за минуту»** (`app.tagline`: KZ «Ақша бір минутта», EN «Money in a minute», ZH «一分钟到账»).
Пишем `Tulpar` латиницей во всех языках (в китайском тоже, без транслитерации). Внутренние имена
(`mfo-prototype/`, `app`, `MFO_*`) **не** переименовываем.

**Палитра** (токены в `styles/app.css` → `@theme`; в шаблонах только классы, без `#hex`):

| Токен | Hex | Для чего |
|---|---|---|
| `brand` | `#14B8C4` | бирюзовый Tulpar: логотип, ползунок, линии скорости. **Не для мелкого текста** (контраст 2.4:1) |
| `accent` / `accent-strong` / `accent-soft` | `#087F8A` / `#06656E` / `#E6F7F9` | бирюзовый для текста: ссылки, контурные кнопки, фокус (4.8:1) |
| `gold` / `gold-strong` / `gold-soft` | `#D4A43A` / `#BF912C` / `#FBF3DF` | золото: главная кнопка, плашки бренда |
| `ink` | `#13243A` | основной текст (тёмно-синий) |
| `muted` / `line` / `bg` / `surface` | `#55657A` / `#DCE6EC` / `#F6FAFB` / `#FFFFFF` | вторичный текст, рамки, фон, карточки |
| `ok` / `warn` / `bad` / `info` | `#1F8A4C` / `#B4530A` / `#C0392B` / `#2563A8` | только статусы. `warn` — оранжевый, чтобы «ожидает» не путали с золотом бренда |

**Шрифты.** Заголовки, суммы и словесный знак — **Manrope** (800 для `TULPAR`), текст — **IBM Plex Sans**,
ИИН и номера — **IBM Plex Mono**. Все три с казахскими буквами.

**Логотип** (`app/web/static/`) — это **оригинальный сгенерированный Tulpar** (крылатый конь с золотыми крыльями и гривой,
линии скорости, надпись TUL бирюзой + PAR золотом). Все файлы вырезаны из `brand/tulpar-logo-raster.jpg` (исходник, 1024×1024)
скриптом на Pillow: белый фон → прозрачный, обрезка по краю, палитра 128 цветов.
- `brand/tulpar-mark.png` — только конь и линии скорости, без надписи и без рамки, прозрачный фон, 512 px по ширине.
- `brand/tulpar-mark-160.png` — он же, маленький (160 px): шапка `base.html` (`h-12 w-auto`, рядом HTML-надпись
  `<span class="wordmark"><span class="wordmark-tul">TUL</span><span class="wordmark-par">PAR</span></span>`), плашка на `login.html`.
- `brand/tulpar-logo.png` — полный логотип с надписью TULPAR, прозрачный фон (640 px): слайды, README, `/styleguide`.
- `brand/tulpar-avatar-512.png` — **аватар Telegram-бота**, 512×512, логотип с надписью по центру на белом
  (всё важное внутри круга: Telegram обрезает углы). Загрузить: BotFather → `/setuserpic`.
- `favicon-32.png` (вкладка браузера) и `apple-touch-icon.png` (180×180, иконка на телефоне) — конь; подключены в `base.html`.
- `brand/tulpar-logo-raster.jpg` — исходная картинка как есть (для слайдов, не для сайта).
- Знак — картинка, не SVG: перекрашивать его классами нельзя. На тёмном фоне не использовать (вокруг коня белые просветы).
- Не растягивать, не перекрашивать, не класть знак на бирюзовый или золотой фон; вокруг — поле не меньше ¼ высоты знака.

**Кнопки.**
- `btn-primary` — **золотая с тёмно-синим текстом**, одна главная на экран («Войти», «Получить деньги за минуту», «Оплатить»).
  Белый текст на золоте не используем: контраст 2.3:1, не читается.
- `btn-secondary` — **бирюзовый контур**; `aria-pressed="true"` = выбранный вариант (кнопки срока займа).
- `btn-ghost` — ссылки-кнопки; `btn-danger` / `btn-outline-danger` — только удаление и отказ.

**Ползунок.** `class="range"`, страница задаёт `--fill` (0–100 %): слева бирюза, бегунок золотой
(пример — сумма займа в `dashboard.html`; ползунок только заполняет поле `#amount`, API не меняется).

**Линии скорости.** Декор из `base.html` (`.speed-lines-left/right`): бирюзовые и золотые полосы по краям,
`aria-hidden`, только на широких экранах (`2xl`), под контентом. Не добавлять их внутрь карточек и форм.

**Можно / нельзя.**
- ✔ Белые карточки на светлом фоне, одна золотая кнопка на экран, крупная сумма бирюзой (`money-lg text-accent`).
- ✔ Плашка бренда: `bg-gold-soft` + знак 20 px + `Tulpar · {{ t("app.tagline") }}` (как на `login.html`).
- ✘ `text-brand` для мелкого текста, золото для статусов, свои hex-цвета, градиенты на кнопках.
- ✘ Две золотые кнопки рядом; знак на цветном фоне; «Микрокредит»/«MFO» в видимых текстах — только `Tulpar`.

## Где что лежит

```
app/web/
├── styles/app.css           # ИСТОЧНИК стиля: токены (@theme) и общие классы (btn, card, chip...)
├── static/app.css           # СОБРАННЫЙ CSS (в git, руками не править)
├── static/app.js            # общий JS: esc(), money(), t(), statusChip(), show()
├── templates/base.html      # общий макет: шапка, переключатель Рус/Қаз, подключение CSS/JS
├── templates/admin_base.html # макет страниц сотрудника: боковое меню (Статистика / Поиск / Заявки / Поддержка)
├── templates/_face_camera*.html  # общая камера: видео + полупрозрачные подсказки + FaceCam (JS)
├── templates/components/ui.html  # макросы: button, card, page_header, status, field, alert, empty_state
├── templates/styleguide.html     # витрина /styleguide
├── locales/ru.json, kk.json, en.json, zh.json # тексты интерфейса, одинаковые ключи во всех 4 файлах
├── i18n.py                  # выбор языка, t()
└── build_css.py             # сборка CSS
```

## Страницы и адреса

Все страницы — на `base.html` (сотрудник — на `admin_base.html` → `base.html`). Роуты: `app/web/pages.py`
(и `/face` в `app/face_auth/router.py`). В шапке клиента: **Кабинет · Профиль · Поддержка**, у сотрудника — **Панель сотрудника**.

| Адрес | Кто | Шаблон | Что на странице | API |
|---|---|---|---|---|
| `/login`, `/register` | все | `login.html`, `register.html` | вход; регистрация + «Пройти биометрию» | `POST /login`, `POST /register`, `/api/face/enroll/*` |
| `/forgot-password` | все | `forgot_password.html` | сброс пароля по лицу | `/api/auth/password-reset/*` |
| `/support` | гость | `support.html` | форма «Не можете войти?» (клиента перекидывает на `/support/my`) | `POST /api/support/public` |
| `/dashboard` | клиент | `dashboard.html` | заявка, мои заявки и кредиты, график, оплата | `/api/applications`, `/api/loans`, `/api/payment-methods/*` |
| `/face` | клиент | `face.html` | проверка лица перед заявкой (`?next=apply`) | `/api/face/verify`, `/api/face/liveness` |
| `/profile` | клиент | `profile.html` | данные регистрации **только для чтения**; телефон и e-mail меняются сами; остальное — «Запросить изменение через поддержку» (обращение с темой `personal_info`) | `GET /api/me/profile`, `PATCH /api/me/contacts` |
| `/support/my` | клиент | `support_my.html` | «Новое обращение» + «Мои обращения»: аккордеон с диалогом, ответ, «Закрыть» / «Открыть снова». `?topic=personal_info&field=address` заполняет форму | `/api/support/tickets*`, `/close`, `/reopen` |
| `/admin` | сотрудник | `admin.html` | статистика: карточки портфеля + полоски (заявки, платежи, обращения) | `GET /api/analytics/portfolio` |
| `/admin/search` | сотрудник | `admin_search.html` | поиск по ФИО / ID / ИИН / телефону / e-mail, карточка клиента (выезжающая панель): «Редактировать данные» (причина обязательна, можно связать с обращением — клиенту уйдёт автоответ), «История изменений»; ИИН, «Сбросить биометрию» и «Удалить» — только `admin`. `?client=5&ticket=12` открывает карточку сразу в режиме правки | `GET /api/search`, `/api/clients/{id}*`, `PATCH /api/clients/{id}`, `GET /api/clients/{id}/changes`, `POST /api/clients/{id}/reset-biometrics` |
| `/admin/applications` | сотрудник | `admin_applications.html` | «Ждут вашего решения», автопроверки, одобрить / отклонить, все заявки, выданные кредиты | `/api/applications*`, `/api/loans` |
| `/admin/support` | сотрудник | `admin_support.html` | очередь: фильтры по статусу и теме, диалог, ответ, статус; `personal_info` выделены золотом, в них кнопка «Открыть карточку клиента» (`#open-client-card`) | `/api/support/tickets*` |
| любой неверный адрес | все | `error.html` | 404 / 403 / 500 в стиле Tulpar: код, заголовок, текст, «На главную» и «Написать в поддержку» (для 403 — «Войти под другой учётной записью») | — (JSON для `/api/*` не меняется) |

**Контакты поддержки** — в подвале `base.html` (`#site-footer`: почта `tulparcredit@gmail.com` ссылкой `mailto:`, телефон
`+7 (700) 000-00-00` — **вымышленный демо-номер**, помечен) и карточкой `_contacts.html` на `/support` и `/support/my`.
Значения — в одном месте: `SUPPORT_EMAIL` / `SUPPORT_PHONE` в `app/core/config.py` (их же берёт `/help` Telegram-бота), подписи — ключи `contact.*`.
**Круглая кнопка поддержки** (`#support-fab`, класс `fab`) — в `base.html`, на каждой странице клиента справа внизу.
**Причины отказа проверки лица** приходят с сервера с кодом `reason_code` (+ `reason_params`), страница показывает
`t("facereason.<код>")` через `FaceCam.reasonText(data)` — на всех 4 языках (`app/face_auth/reasons.py`).

**Общие классы, добавленные в End-term** (`styles/app.css`): `fab` (круглая кнопка), `sidenav` / `sidenav-link`
(боковое меню, активный пункт — `aria-current="page"`), `dl-grid` (подпись + значение, только чтение),
`drawer` (выезжающая панель справа), `bubble bubble-me / bubble-them / bubble-meta` (диалог поддержки),
`progress` / `progress-bar` (прогресс камеры), `toast` (короткое сообщение справа внизу: `toast("…")` из `admin_base.html`).

## Сборка CSS

```bash
python -m app.web.build_css            # один раз
python -m app.web.build_css --watch    # пока правите шаблоны (Ctrl+C — стоп)
```
Первый запуск сам скачает Tailwind CLI (~130 МБ, в папку `tools/`, в git не попадает) и проверит его
контрольную сумму. Node.js и npm не нужны. Версия Tailwind задаётся в одном месте:
`TAILWIND_VERSION` в `app/core/config.py`.

**Добавили в шаблон новый класс → пересоберите CSS и закоммитьте `app/web/static/app.css`.**
Иначе у остальных этот класс не будет работать.

## 7 правил

1. **Только цвета темы.** `bg-accent`, `text-muted`, `border-line`, `text-bad`, `bg-ok-soft`…
   Никаких `bg-[#123456]`, `text-red-500`, `style="color: …"`. Весь список — в `styles/app.css` (`@theme`)
   и на `/styleguide`.
2. **Повторяющиеся блоки — только готовые.** В шаблоне: макросы `ui.button`, `ui.card`, `ui.status`,
   `ui.field`, `ui.alert`. В HTML, который строит JS: классы `btn btn-primary`, `card`, `input`,
   `chip chip-ok`, `table-wrap` + `table`, `alert alert-bad`. Не делайте «свою» кнопку.
3. **Все тексты — через перевод.** В шаблоне `{{ t("admin.approve") }}`, в JS `t("admin.approve")`.
   Ключ добавляйте **сразу во все 4** файла `ru.json`, `kk.json`, `en.json`, `zh.json` (End-term: + английский и китайский). Префикс — имя вашей страницы
   (`register.*`, `face.*`), тогда правки разных людей не конфликтуют.
4. **Статусы — только `ui.status(...)` / `statusChip(...)`.** Цвет статуса задан в одной таблице,
   не красьте статусы руками.
5. **Любые данные с сервера в JS — через `esc()`** перед вставкой в HTML. Это защита от XSS.
   Суммы — через `money()` / `|money`.
6. **Не меняйте `id` и тексты, на которые смотрят тесты** (`pay-modal`, `enroll-btn`, `face-hint`,
   `enrollment_token`, `passport_photo`, «Пройти биометрию», «Проверка лица»…). Перед PR: `python -m pytest -q`.
7. **Общие файлы правит один человек.** `styles/app.css` и `components/ui.html` — через отдельный
   маленький PR, чтобы не было двух разных «кнопок».

## Новая страница: шаблон

```jinja
{% extends "base.html" %}
{% import "components/ui.html" as ui with context %}   {# "with context" обязателен: иначе язык не тот #}
{% block title %}{{ t("register.title") }}{% endblock %}
{% block content %}
{{ ui.page_header(t("register.title"), t("register.subtitle")) }}

{% call ui.card(t("register.personal")) %}
  <form method="post" class="space-y-4">
    {{ ui.field("iin", t("register.iin"), required=True, error=error) }}
    {{ ui.button(t("register.submit"), type="submit", block=True) }}
  </form>
{% endcall %}
{% endblock %}

{% block scripts %}
<script>
  // t(), esc(), money(), statusChip(), show() уже подключены в base.html
</script>
{% endblock %}
```

Сетка: `grid gap-6 lg:grid-cols-3`, колонка таблиц `min-w-0 lg:col-span-2`. Отступы между блоками —
`space-y-6` / `gap-*`, а не `margin` у каждого элемента. Таблицы всегда в `table-wrap`: на телефоне
они прокручиваются сами, а не ломают страницу.

## Чек-лист: перевести старую страницу на новый стиль

- [ ] `{% extends "base.html" %}` + `import ... with context` (старого `base_legacy.html` больше нет)
- [ ] Bootstrap-классы заменены: `btn btn-success` → `btn btn-primary`, `badge bg-…` → `statusChip()`,
      `d-none` → `hidden` (и `classList.toggle("hidden", …)` / `show(el, yes)` в JS),
      `alert alert-danger` → `alert alert-bad`, `form-control` → `input`, `table table-sm` → `table-wrap` + `table`
- [ ] все тексты в `t()`, ключи во всех 4 файлах `locales/*.json` (ключи `register.*`, `face.*`, `camera.*` уже переведены — берите их)
- [ ] все `id`, которые использует JS или тесты, на месте
- [ ] `python -m app.web.build_css`, затем `python -m pytest -q`
- [ ] страница проверена на ширине телефона (DevTools → 375 px) и на обоих языках
- [ ] имя страницы добавлено в `MIGRATED` в `tests/test_frontend.py`; `tests/test_profile_and_pages.py` сам проверит,
      что в шаблоне нет слов мимо `t()` и что все ключи есть в 4 языках

## Кто что делает

Взяли задачу — впишите своё имя вместо _вписать имя_ и поменяйте статус.

| Задача | Статус | Кто | Объём | С чего начать |
|---|---|---|---|---|
| Основа фронта (тема, сборка, языки, блоки, витрина, тесты) | готово | Сарван | — | — |
| Страницы `login.html`, `dashboard.html`, `admin.html` | готово | Сарван | — | — |
| Регистрация и проверка лица: `register.html`, `face.html`, `_face_camera.html`, `_face_camera_js.html` (камера общая — один человек) | готово (End-term, Алик): Tailwind, 4 языка, причины отказа переведены | Алик | большой | Форма — как в `login.html` (`ui.field`), таблицы и окна — как в `dashboard.html`. Ключи `register.*`, `face.*`. Тесты смотрят на id `face-hint`, `enroll-btn`, `enrollment_token`, `passport_photo` и тексты «Пройти биометрию», «Проверка лица», «Поверните голову», «Начать проверку» — их не менять. |
| Отчёт по портфелю для сотрудника (страница + API-адрес к `app/services/analytics.py`) | готово: `GET /api/analytics/portfolio` (`require_employee`) + карточки `report.*` вверху `admin.html` | Алик (End-term) | средний | Логика уже есть: `portfolio_report()`. Нужен адрес API только для сотрудника (`require_employee` из `app/api/deps.py`) и страница по образцу `admin.html`. Ключи `report.*`. |
| Страницы ошибок 404 / 403 / 500 | готово: `error.html` + `http_error` / `server_error` в `app/main.py`, тесты `tests/test_error_pages.py` | Systems Analyst | маленький | Страница показывается только браузеру (`Accept: text/html`) и только для страниц; `/api/*`, `/static/*`, `/docs` и программы получают JSON, как раньше. Другие коды (405…) — общий текст `errors.page.other_*`. Ключи `errors.page.*`. |
| Вычитка казахских текстов `locales/kk.json` | готово: 18 правок (см. ниже) | Systems Analyst | маленький | Править только значения, не ключи и не `{n}`, `{id}`, `{amount}`. Смотреть результат: переключатель «Қаз» в шапке и `/styleguide`. |
| Проверка: телефон, браузеры, клавиатура, скриншоты для защиты | готово (телефон 375 px и клавиатура, Chromium; Firefox не проверялся) | Systems Analyst | маленький | Когда остальные страницы готовы. DevTools → 375 px, Chrome и Firefox, проход по сайту только клавишей Tab. |
| Блок «Правила погашения» в кабинете клиента (`dashboard.html`, `#repayment-rules`) | готово: под графиком платежей, раскрывается по нажатию; 5 правил BR-1…BR-5 простыми словами + пример расчёта пени, 4 языка, тесты `tests/test_repayment_rules_page.py` | Systems Analyst | маленький | Числа (0,5% в день, максимум 50%, пример 10 000 ₸ → пеня 500 ₸) берутся из `app/repayment_rules/rules.py` через `templates.py` (`repayment_rules`), а не пишутся руками. Ключи `rules.*`. |

| End-term: EN и 中文, сброс пароля по лицу (`forgot_password.html`), поддержка (`support.html` + разделы в `dashboard.html`/`admin.html`), WeChat Pay, поиск в админке | готово | Алик (End-term) | — | Логика в API (`/api/auth/password-reset/*`, `/api/support/*`, `/api/search`, `/api/i18n`), страницы — тонкий слой по этим правилам. Статусы обращений `new`/`in_progress`/`closed` добавлены в `STATUS_KIND` (`ui.html` и `app.js`). |

| End-term, часть 2: профиль только для чтения (`/profile`), страница поддержки с круглой кнопкой (`/support/my`), темы «Личная информация» и «Другое», клиент закрывает / открывает своё обращение, админка разбита на 4 страницы с боковым меню | готово | Алик (End-term) | — | API: `GET /api/me/profile`, `PATCH /api/me/contacts`, `POST /api/support/tickets/{id}/close`, `/reopen`, `?topic=` у списка обращений. |

Все страницы переведены, `base_legacy.html` удалён — Bootstrap ушёл вместе с ним.

## Проверка на телефоне и с клавиатуры (End-term)

Все страницы проверены на ширине **375 px** (DevTools, Chromium) под гостем, клиентом и сотрудником,
и с клавиатуры (у каждой кнопки и поля есть видимая рамка фокуса и подпись). Найдено и исправлено:

- **Окно оплаты** (`dashboard.html`): на телефоне круглая кнопка поддержки (`.fab`, `z-40`) закрывала кнопку «Оплатить».
  Причина: окно лежало внутри `<main class="relative z-10">`, и его `z-50` действовал только внутри `<main>`.
  Теперь при загрузке окно переносится в конец `<body>`. После закрытия (Esc, «Отмена», ✕) фокус возвращается на кнопку «Оплатить».
- **Страницы сотрудника** (`admin_base.html`): боковое меню делало страницу шириной 598 px. У `<aside>` добавлен `min-w-0`:
  меню прокручивается вбок внутри экрана.
- Новые классы в CSS не добавлялись: `static/app.css` пересобирать не нужно.

**Вычитка `kk.json`:** одно слово для «цифр» (как на egov.kz) и для «батырма»; статус обращения «Жұмыста» → «Өңделуде»;
«Қызметкер арқылы» (решение принято сотрудником); несколько более точных формулировок. Ключи и `{n}`, `{id}`, `{amount}` не менялись.
