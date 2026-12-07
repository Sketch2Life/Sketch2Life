#!/bin/sh
set -eu

python -m alembic upgrade heads

# FEAT-108: the staging story pipeline runs its video and sweep workers beside the API.
case "${SKETCH2LIFE_STAGING_STORY_PIPELINE_ENABLED:-false}" in
  true|True|TRUE|1) story_workers=true ;;
  *) story_workers=false ;;
esac

if [ "${SKETCH2LIFE_EMAIL_WORKER_ENABLED:-false}" = "true" ]; then
  case "${SKETCH2LIFE_EMAIL_PROVIDER:-smtp}" in
    resend)
      if [ -z "${SKETCH2LIFE_RESEND_API_KEY:-}" ]; then
        echo "Email worker enabled but Resend API key is missing" >&2
        exit 1
      fi ;;
    smtp)
      if [ -z "${SKETCH2LIFE_SMTP_HOST:-}" ]; then
        echo "Email worker enabled but SMTP host is missing" >&2
        exit 1
      fi ;;
    *) echo "Unsupported email provider" >&2; exit 1 ;;
  esac
fi

if [ "${SKETCH2LIFE_EMAIL_WORKER_ENABLED:-false}" = "true" ] || [ "$story_workers" = "true" ]; then
  exec python /app/backend/service_processes.py
fi

exec python -m uvicorn sketch2life.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}"
