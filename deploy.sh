#!/bin/sh
# Deploys IMAGE_TAG of the production stack. Run on the server, from DEPLOY_PATH.
# CI runs it over SSH; it also works by hand for a rollback:  IMAGE_TAG=v1.2.0 ./deploy.sh
#
# Optional: GHCR_USER and GHCR_TOKEN to log in to ghcr.io for the pull (CI passes the job token).
set -eu

cd "$(dirname "$0")"
: "${IMAGE_TAG:?IMAGE_TAG is not set, e.g. IMAGE_TAG=v1.2.0 ./deploy.sh}"
export IMAGE_TAG

compose() { docker compose -f docker-compose.prod.yml "$@"; }

# settings.py falls back to a public dev SECRET_KEY; with it anyone could forge sessions.
secret_key=$(sed -n 's/^DJANGO_SECRET_KEY=//p' docker/backend/.env 2>/dev/null | tail -n 1)
case "$secret_key" in
    ''|django-insecure-*)
        echo "ERROR: set a real DJANGO_SECRET_KEY in docker/backend/.env" >&2
        exit 1 ;;
esac
unset secret_key

echo "==> Deploying $IMAGE_TAG"

if [ -n "${GHCR_TOKEN:-}" ]; then
    printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "${GHCR_USER:?GHCR_USER is not set}" --password-stdin
    trap 'docker logout ghcr.io >/dev/null 2>&1 || true' EXIT
fi

echo "==> Pulling images"
compose --profile publish pull

echo "==> Running migrations"
compose run --rm backend python manage.py migrate --noinput

echo "==> Publishing frontend and static files"
compose run --rm frontend
compose run --rm static

echo "==> Starting services"
compose up -d --wait --wait-timeout 120 --remove-orphans

# Remember the deployed tag, so plain `docker compose -f docker-compose.prod.yml ...` uses it.
touch .env
grep -v '^IMAGE_TAG=' .env > .env.tmp || true
echo "IMAGE_TAG=$IMAGE_TAG" >> .env.tmp
mv .env.tmp .env

docker image prune -f >/dev/null
echo "==> Deployed $IMAGE_TAG"
