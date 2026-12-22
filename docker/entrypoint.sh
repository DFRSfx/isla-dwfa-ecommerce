#!/bin/sh
# Arranque do backend no compose.prod.yaml.
# migrate e collectstatic correm em cada arranque (são idempotentes); o seed não,
# porque é um passo explícito de demonstração: ver README, "Modo de produção local".
set -e

# Limpa métricas multiprocess de arranques anteriores do Gunicorn.
if [ -n "$PROMETHEUS_MULTIPROC_DIR" ]; then
  rm -rf "$PROMETHEUS_MULTIPROC_DIR"
  mkdir -p "$PROMETHEUS_MULTIPROC_DIR"
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
