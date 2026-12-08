#!/bin/sh

set -e

echo "Application des migrations de la base de données..."

python manage.py migrate 

echo "Création du compte admin..."

python manage.py createsuperuser --noinput || true

python manage.py collectstatic --no-input

exec "$@"