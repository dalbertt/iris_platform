.PHONY: deploy restart logs down build status help

# Deployment completo con migraciones y logs en tiempo real
deploy:
	@echo "🔄 Pull de cambios desde GitHub..."
	git pull
	@echo "🛑 Deteniendo contenedores..."
	docker compose down
	@echo "🚀 Reconstruyendo y levantando contenedores..."
	docker compose up -d --build
	@echo "⏳ Esperando que la base de datos esté lista..."
	@sleep 3
	@echo "🔧 Ejecutando migraciones de Alembic..."
	docker compose exec -T app alembic upgrade head
	@echo "✅ Migraciones completadas"
	@echo "📋 Mostrando logs en tiempo real (Ctrl+C para salir)..."
	@echo ""
	docker compose logs -f app

# Solo rebuild sin git pull (desarrollo rápido)
rebuild:
	@echo "🛑 Deteniendo contenedores..."
	docker compose down
	@echo "🚀 Reconstruyendo y levantando..."
	docker compose up -d --build
	@echo "📋 Mostrando logs en tiempo real (Ctrl+C para salir)..."
	@echo ""
	docker compose logs -f app

# Restart sin rebuild (cambios en .env o config)
restart:
	@echo "🔄 Reiniciando contenedores..."
	docker compose restart
	@echo "📋 Mostrando logs (Ctrl+C para salir)..."
	docker compose logs -f app

# Ver logs en tiempo real
logs:
	docker compose logs -f app

# Ver logs de todos los servicios
logs-all:
	docker compose logs -f

# Detener todo
down:
	docker compose down

# Rebuild de imagen sin caché (limpieza profunda)
build:
	docker compose build --no-cache

# Ver estado de contenedores
status:
	docker compose ps

# Ejecutar migraciones
migrate:
	docker compose exec app alembic upgrade head

# Shell interactivo en el contenedor
shell:
	docker compose exec app bash

# Ayuda
help:
	@echo "Comandos disponibles:"
	@echo "  make deploy     - Git pull + rebuild + logs en tiempo real"
	@echo "  make rebuild    - Solo rebuild sin git pull + logs"
	@echo "  make restart    - Restart rápido sin rebuild + logs"
	@echo "  make logs       - Ver logs de app en tiempo real"
	@echo "  make logs-all   - Ver logs de todos los servicios"
	@echo "  make down       - Detener todos los contenedores"
	@echo "  make build      - Rebuild sin caché (limpieza profunda)"
	@echo "  make status     - Ver estado de contenedores"
	@echo "  make migrate    - Ejecutar migraciones de Alembic"
	@echo "  make shell      - Shell interactivo en contenedor app"
	@echo "  make help       - Mostrar esta ayuda"
