#!/bin/sh
# apply migrations before any command, so a fresh database is ready to use
python /app/braincomua_project/manage.py migrate --noinput
exec "$@"
