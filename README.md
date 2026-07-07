# brain.com.ua — парсеры (Requests/BS4, Selenium, Playwright)

Проект Django + Postgres с тремя парсерами товара brain.com.ua.

## Структура проекта

```
braincomua/
├── venv/                          # виртуальное окружение
├── braincomua_project/            # Django проект
│   ├── manage.py
│   ├── braincomua_project/        # settings.py, urls.py и т.д.
│   └── parser_app/                # приложение с моделью Product
├── modules/                       # скрипты парсеров
│   ├── load_django.py             # запуск Django ORM вне папки проекта
│   ├── 1_get_product_bs4.py       # Requests + BS4: страница iPhone 16 Pro Max
│   ├── 2_get_product_selenium.py  # Selenium: поиск iPhone 15 → 1-й результат
│   └── 3_get_product_playwright.py# Playwright: тот же сценарий
├── results/
│   ├── products.csv               # выгрузка из БД в CSV
│   └── braincomua_db_dump.sql     # дамп БД (pg_dump)
└── requirements.txt
```

## Быстрый запуск через Docker (для нового ноутбука)

Нужен только установленный Docker Desktop. Postgres, Python, Chromium —
всё внутри контейнеров, локально ничего ставить не нужно.

```bash
cd braincomua

# собрать образ и поднять Postgres + Selenium Grid
docker compose up -d --build db selenium

# запустить парсеры (миграции применяются автоматически)
docker compose run --rm app python 1_get_product_bs4.py
docker compose run --rm app python 2_get_product_selenium.py
docker compose run --rm app python 3_get_product_playwright.py

# посмотреть данные в БД
docker compose run --rm app python -c "from load_django import *; from parser_app.models import Product; print(Product.objects.count())"

# выгрузка CSV и дампа из контейнерного Postgres
docker compose exec db psql -U parser_user -d braincomua_db \
  -c "\copy (SELECT * FROM parser_app_product ORDER BY id) TO STDOUT WITH CSV HEADER" > results/products.csv
docker compose exec db pg_dump -U parser_user braincomua_db > results/braincomua_db_dump.sql

# остановить контейнеры (данные БД сохраняются в volume pgdata)
docker compose down
```

Как это устроено:
- `db` — Postgres 16 (порт 5433 на хосте, чтобы не конфликтовать с локальным Postgres)
- `selenium` — официальный Selenium Grid (`selenium/standalone-chromium`), скрипт
  подключается к нему через `SELENIUM_REMOTE_URL` (в Debian-сборке Chromium в
  arm64-контейнере chromedriver не работает — падает с SIGTRAP, поэтому Grid)
- `app` — Python 3.10 + зависимости + Chromium Playwright; entrypoint сам
  применяет миграции перед любой командой
- Настройки БД в `settings.py` читаются из env-переменных с локальными
  значениями по умолчанию, поэтому один и тот же код работает и локально, и в Docker

## Пошаговая инструкция создания проекта с нуля (локально, без Docker)

### 1. PostgreSQL

```bash
brew install postgresql@16
brew services start postgresql@16
export PATH="/usr/local/opt/postgresql@16/bin:$PATH"

psql -d postgres -c "CREATE ROLE parser_user WITH LOGIN PASSWORD 'parser_pass';"
psql -d postgres -c "ALTER ROLE parser_user CREATEDB;"
createdb -O parser_user braincomua_db
```

### 2. Виртуальное окружение и зависимости

```bash
python3.10 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/playwright install chromium
```

### 3. Django проект

```bash
./venv/bin/django-admin startproject braincomua_project
cd braincomua_project
../venv/bin/python manage.py startapp parser_app
```

В `braincomua_project/settings.py`:
- добавить `'parser_app'` в `INSTALLED_APPS`
- заменить `DATABASES` на:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'braincomua_db',
        'USER': 'parser_user',
        'PASSWORD': 'parser_pass',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

Описать модель `Product` в `parser_app/models.py` (все поля `null=True`,
списки в `ArrayField`, характеристики в `JSONField`, поле `status`).

```bash
../venv/bin/python manage.py makemigrations parser_app
../venv/bin/python manage.py migrate
```

### 4. Папка modules и load_django.py

В `modules/load_django.py` прописать абсолютный путь к папке проекта и
название модуля настроек:

```python
import sys
import os
import django

sys.path.append('/Users/sergeyvoronov/ParserTest/braincomua/braincomua_project')
os.environ['DJANGO_SETTINGS_MODULE'] = 'braincomua_project.settings'
django.setup()
```

Проверка соединения из папки modules:

```bash
cd modules
../venv/bin/python -c "from load_django import *; from parser_app.models import Product; print(Product.objects.count())"
```

## Запуск парсеров

```bash
cd modules
../venv/bin/python 1_get_product_bs4.py
../venv/bin/python 2_get_product_selenium.py
../venv/bin/python 3_get_product_playwright.py
```

Каждый скрипт печатает собранный словарь через `pprint` и сохраняет запись
в БД через `get_or_create` (без `defaults`).

## Выгрузка результатов

CSV (аналог экспорта из pgAdmin, можно и через pgAdmin: ПКМ по таблице →
Import/Export Data):

```bash
psql -d braincomua_db -c "\copy (SELECT * FROM parser_app_product ORDER BY id) TO 'results/products.csv' WITH CSV HEADER"
```

Дамп БД:

```bash
pg_dump braincomua_db > results/braincomua_db_dump.sql
```
