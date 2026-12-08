#!/bin/sh

if [ ! -f .env ]; then
    touch .env

    password=$(tr -dc 'A-Za-z0-9!?%=' < /dev/urandom | head -c 24)
    secret=$(tr -dc 'A-Za-z0-9!?%=' < /dev/urandom | head -c 50)

    echo "PASSWORD_DB=$password" >> .env
    echo "DJANGO_SECRET_KEY=$secret" >> .env
    echo "NAME_DB=taurus_db" >> .env
    echo "USERNAME_DB=taurus" >> .env
    echo "PORT_DB=5432" >> .env
    echo "DJANGO_SUPERUSER_USERNAME=admin" >> .env
    echo "DJANGO_SUPERUSER_PASSWORD=projetinfo1A" >> .env
    echo "DJANGO_SUPERUSER_EMAIL=admin@example.com" >> .env

fi

docker compose up --build