# Фронтенд: как делать страницы, чтобы они выглядели одинаково

Стиль — **«спокойный финтех»**: светлый фон, белые карточки, один сине-зелёный акцент, крупные суммы в ₸,
цветные статусы. Технически это **Tailwind CSS** (без Node.js) + **Jinja-шаблоны** + **русский и казахский**.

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
- **Общий макет** `base.html` и временный `base_legacy.html` для ещё не переведённых страниц.
- **Витрина** `/styleguide`, этот гайд и **тесты** `tests/test_frontend.py` (одинаковые ключи в обоих языках,
  все тексты существуют, переключатель языка не уводит на чужой сайт).

**Страницы-образцы:**
- **Вход** `login.html`.
- **Кабинет клиента** `dashboard.html`: заявка, мои заявки и кредиты, график платежей, окно оплаты
  (карта / PayPal / Kaspi QR), досрочное погашение.
- **Кабинет сотрудника** `admin.html`: блок «Ждут вашего решения», автопроверки, все заявки, выданные кредиты.

Казахские тексты — черновик Сарвана, их нужно вычитать (задача ниже).

## Где что лежит

```
app/web/
├── styles/app.css           # ИСТОЧНИК стиля: токены (@theme) и общие классы (btn, card, chip...)
├── static/app.css           # СОБРАННЫЙ CSS (в git, руками не править)
├── static/app.js            # общий JS: esc(), money(), t(), statusChip(), show()
├── templates/base.html      # общий макет: шапка, переключатель Рус/Қаз, подключение CSS/JS
├── templates/base_legacy.html  # СТАРЫЙ макет на Bootstrap — только пока страница не переведена
├── templates/components/ui.html  # макросы: button, card, page_header, status, field, alert, empty_state
├── templates/styleguide.html     # витрина /styleguide
├── locales/ru.json, kk.json, en.json, zh.json # тексты интерфейса, одинаковые ключи во всех 4 файлах
├── i18n.py                  # выбор языка, t()
└── build_css.py             # сборка CSS
```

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

- [ ] `{% extends "base_legacy.html" %}` → `{% extends "base.html" %}` + `import ... with context`
- [ ] Bootstrap-классы заменены: `btn btn-success` → `btn btn-primary`, `badge bg-…` → `statusChip()`,
      `d-none` → `hidden` (и `classList.toggle("hidden", …)` / `show(el, yes)` в JS),
      `alert alert-danger` → `alert alert-bad`, `form-control` → `input`, `table table-sm` → `table-wrap` + `table`
- [ ] все тексты в `t()`, ключи во всех 4 файлах `locales/*.json` (ключи `register.*`, `face.*`, `camera.*` уже переведены — берите их)
- [ ] все `id`, которые использует JS или тесты, на месте
- [ ] `python -m app.web.build_css`, затем `python -m pytest -q`
- [ ] страница проверена на ширине телефона (DevTools → 375 px) и на обоих языках
- [ ] имя страницы добавлено в `MIGRATED` в `tests/test_frontend.py`

## Кто что делает

Взяли задачу — впишите своё имя вместо _вписать имя_ и поменяйте статус.

| Задача | Статус | Кто | Объём | С чего начать |
|---|---|---|---|---|
| Основа фронта (тема, сборка, языки, блоки, витрина, тесты) | готово | Сарван | — | — |
| Страницы `login.html`, `dashboard.html`, `admin.html` | готово | Сарван | — | — |
| Регистрация и проверка лица: `register.html`, `face.html`, `_face_camera.html`, `_face_camera_js.html` (камера общая — один человек) | на старом макете | _вписать имя_ | большой | Форма — как в `login.html` (`ui.field`), таблицы и окна — как в `dashboard.html`. Ключи `register.*`, `face.*`. Тесты смотрят на id `face-hint`, `enroll-btn`, `enrollment_token`, `passport_photo` и тексты «Пройти биометрию», «Проверка лица», «Поверните голову», «Начать проверку» — их не менять. |
| Отчёт по портфелю для сотрудника (страница + API-адрес к `app/services/analytics.py`) | готово: `GET /api/analytics/portfolio` (`require_employee`) + карточки `report.*` вверху `admin.html` | Алик (End-term) | средний | Логика уже есть: `portfolio_report()`. Нужен адрес API только для сотрудника (`require_employee` из `app/api/deps.py`) и страница по образцу `admin.html`. Ключи `report.*`. |
| Страницы ошибок 404 / 403 / 500 | нет | _вписать имя_ | маленький | Один шаблон по образцу `login.html` + обработчик в `app/main.py`; для `/api/*` оставить JSON. Ключи `errors.*`. |
| Вычитка казахских текстов `locales/kk.json` | черновик | _человек со знанием казахского_ | маленький | Править только значения, не ключи и не `{n}`, `{id}`, `{amount}`. Смотреть результат: переключатель «Қаз» в шапке и `/styleguide`. |
| Проверка: телефон, браузеры, клавиатура, скриншоты для защиты | в конце | _вписать имя_ | маленький | Когда остальные страницы готовы. DevTools → 375 px, Chrome и Firefox, проход по сайту только клавишей Tab. |

| End-term: EN и 中文, сброс пароля по лицу (`forgot_password.html`), поддержка (`support.html` + разделы в `dashboard.html`/`admin.html`), WeChat Pay, поиск в админке | готово | Алик (End-term) | — | Логика в API (`/api/auth/password-reset/*`, `/api/support/*`, `/api/search`, `/api/i18n`), страницы — тонкий слой по этим правилам. Статусы обращений `new`/`in_progress`/`closed` добавлены в `STATUS_KIND` (`ui.html` и `app.js`). |

Когда все страницы переведены: удалить `base_legacy.html` — Bootstrap уйдёт вместе с ним.
