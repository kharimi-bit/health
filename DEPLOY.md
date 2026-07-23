# Деплой бота на Railway (работает 24/7 без ноутбука)

Бот — long-polling воркер (публичный порт не нужен). Данные — в Supabase (уже в облаке).
После деплоя бот крутится на сервере сам, ты управляешь им из Телеграма с телефона откуда угодно.

## Предусловие
Пройден этап 1: есть `BOT_TOKEN`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, схема прогнана, локально бот отвечает.

## Файлы для деплоя (уже в проекте)
- `Procfile` → `worker: python bot.py` (запускает бота как фоновый воркер)
- `runtime.txt` → пин версии Python
- `requirements.txt` → зависимости
- `.gitignore` → `.env` в git НЕ попадает (секреты вводим в Railway вручную)

## Шаги

**1. Залить код на GitHub**
```bash
cd ~/Documents/Claude/Projects/DnevnikZdorovya
git init && git add . && git commit -m "Дневник здоровья — бот"
```
Создать пустой приватный репозиторий на github.com → следовать его подсказке `git remote add origin ...` + `git push -u origin main`.
⚠️ Убедись, что `.env` НЕ закоммитился (он в `.gitignore`) — секреты в публичный/любой репозиторий не кладём.

**2. Railway**
- railway.app → New Project → Deploy from GitHub repo → выбрать репозиторий.
- Railway сам увидит Python + `Procfile` и соберёт воркер.

**3. Переменные окружения (Variables)**
В сервисе → вкладка **Variables** → добавить три (те же, что в `.env`):
- `BOT_TOKEN`
- `SUPABASE_URL`
- `SUPABASE_SERVICE_KEY`

**4. Проверка**
- Deployments → Logs: должны идти строки INFO, без трейсбеков.
- В Телеграме `/start` → жми кнопки → запись должна лечь в Supabase (Table Editor).
- Выключи ноутбук/локальный процесс — бот всё равно отвечает (значит, живёт на сервере).

## Стоимость
Railway — платный после стартового кредита (~$5/мес хватает для такого воркера). Supabase free tier достаточно.

## Если что-то не так
- Бот не отвечает, в логах пусто → воркер не стартовал: проверь, что процесс `worker` активен (не `web`).
- `KeyError: 'BOT_TOKEN'` в логах → не заданы Variables.
- `401 / permission denied` при записи → в `SUPABASE_SERVICE_KEY` вставлен `anon` вместо `service_role`.
