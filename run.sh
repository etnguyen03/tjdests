#!/bin/sh

cd /site/public
export DJANGO_SETTINGS_MODULE=tjdests.settings.production
exec /site/private/venv/bin/gunicorn -b "$HOST:$PORT" --workers 4 tjdests.wsgi
