#!/bin/sh
# Arranque do backend no compose.prod.yaml.
# migrate e collectstatic correm em cada arranque (são idempotentes); o seed não,
# porque é um passo explícito de demonstração: ver README, "Modo de produção local".
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
