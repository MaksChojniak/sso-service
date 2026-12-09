DEV  = docker compose -f docker-compose.yml -f docker-compose.dev.yml

proxy-network:
	docker network inspect proxy >/dev/null 2>&1 || docker network create proxy


# DEV
dev-up: proxy-network
	$(DEV) up -d --build

dev-reload: proxy-network
	$(DEV) up -d --build --force-recreate

dev-down:
	$(DEV) down

dev-logs-backend:
	$(DEV) logs -f backend
dev-logs-frontend:
	$(DEV) logs -f frontend
dev-migrate:
	$(DEV) exec backend python manage.py migrate


# PROD
# Production is deployed by CI on a v* tag (.github/workflows/deploy.yml), which runs
# deploy.sh on the server. To deploy or roll back by hand, on the server:
#   IMAGE_TAG=v1.2.0 ./deploy.sh
