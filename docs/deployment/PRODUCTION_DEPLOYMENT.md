# Production Deployment Guide

How to deploy and operate Iris on a single VPS with Docker Compose.

## Contents
1. [Requirements](#1-requirements)
2. [Environment variables](#2-environment-variables)
3. [First deployment](#3-first-deployment)
4. [Updating a running server](#4-updating-a-running-server)
5. [Database migrations and backups](#5-database-migrations-and-backups)
6. [ChromaDB maintenance](#6-chromadb-maintenance)
7. [Onboarding a business owner](#7-onboarding-a-business-owner)
8. [Monitoring](#8-monitoring)
9. [Security checklist](#9-security-checklist)
10. [Troubleshooting](#10-troubleshooting)

Related: [automated nightly deploy](2026-04-12-automated-deploy-cron.md), [Docker commands](docker-commands.md), [platform admin bootstrap](../guides/BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md).

---

## 1. Requirements

- Docker 20.10+ with the Compose plugin (`docker compose`)
- A domain pointing to the server, with TLS (Let's Encrypt via Certbot, or Cloudflare in front)
- 2 vCPU, 4 GB RAM minimum (8 GB recommended), 20 GB+ disk for PostgreSQL, ChromaDB and logs
- An OpenAI API key (chat, embeddings, Whisper)
- Optional: Google OAuth credentials (admin login), VAPID keys (push notifications), WhatsApp Cloud API credentials

PostgreSQL 15 and Redis 7 run as containers defined in `docker-compose.yml`; nginx runs on the host as a reverse proxy (see `nginx/`).

## 2. Environment variables

Copy `.env.example` to `.env` and fill it in. Groups:

| Group | Variables | Notes |
|-------|-----------|-------|
| OpenAI | `OPENAI_API_KEY`, `OPENAI_WHISPER_MODEL` | Required |
| Database | `DATABASE_URL`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Required; host is `db` inside Compose |
| Redis | `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB` | Required; host is `redis` inside Compose |
| Public URL | `USE_WEBHOOKS`, `WEBHOOK_BASE_URL`, `WEBHOOK_SECRET_TOKEN` | `WEBHOOK_BASE_URL` is the public HTTPS origin |
| Auth | `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`, `JWT_REFRESH_TOKEN_EXPIRE_DAYS`, `WEBAPP_REQUIRE_AUTH` | Required for the admin panel |
| Google OAuth | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Optional |
| Push | `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_CLAIMS_EMAIL` | Optional; private key uses literal `\n` |
| WhatsApp | `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_API_VERSION` | Optional, in development |
| Audio | `MAX_AUDIO_DURATION_SECONDS`, `MAX_AUDIO_FILE_SIZE_MB`, `TEMP_AUDIO_DIR`, `AUDIO_CLEANUP_INTERVAL_HOURS` | Optional |
| Bootstrap | `ALLOW_BOOTSTRAP`, `BOOTSTRAP_SECRET_KEY` | Only for the first platform admin, then set `ALLOW_BOOTSTRAP=false` |
| Misc | `CHROMA_TELEMETRY`, `ANONYMIZED_TELEMETRY`, `ENVIRONMENT` | Disable telemetry in production |

Generate secrets with a secure generator, never reuse example values:

```bash
openssl rand -hex 32      # JWT_SECRET_KEY
openssl rand -hex 24      # WEBHOOK_SECRET_TOKEN, BOOTSTRAP_SECRET_KEY
openssl rand -base64 32   # POSTGRES_PASSWORD
```

## 3. First deployment

```bash
git clone https://github.com/dalbertt/iris_platform.git
cd iris_platform
cp .env.example .env        # edit with production values

docker compose up -d --build
docker compose exec -T app alembic upgrade head
curl https://your-domain/health
```

Expected health response:

```json
{"status": "healthy", "mode": "webhooks", "webhook_url": "https://your-domain"}
```

Then create the first platform admin following the [bootstrap guide](../guides/BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md) and set `ALLOW_BOOTSTRAP=false`.

Minimal nginx server block (TLS terminated on the host, app on port 8000):

```nginx
server {
    listen 443 ssl http2;
    server_name your-domain;

    ssl_certificate     /etc/letsencrypt/live/your-domain/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_buffering off;   # required for SSE streaming in the chat
    }
}
```

## 4. Updating a running server

On the VPS, from the project directory:

```bash
make deploy
```

`make deploy` runs `git pull`, rebuilds the containers, applies Alembic migrations and tails the app logs. Other targets: `make rebuild` (no pull), `make restart` (after `.env` changes), `make logs`, `make status`, `make migrate`, `make shell`. To deploy automatically every night, see [the cron guide](2026-04-12-automated-deploy-cron.md).

## 5. Database migrations and backups

```bash
docker compose exec app alembic upgrade head        # apply
docker compose exec app alembic current             # current revision
docker compose exec app alembic downgrade -1        # roll back one revision
```

Always back up before a migration:

```bash
docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > backup_$(date +%Y%m%d_%H%M%S).sql.gz
gunzip -c backup_YYYYMMDD_HHMMSS.sql.gz | docker compose exec -T db psql -U "$POSTGRES_USER" "$POSTGRES_DB"
```

For daily backups, run the dump from cron and keep the last 7 days (`find <dir> -name "*.sql.gz" -mtime +7 -delete`). Back up `chroma_db/` and `uploads/` too: `tar -czf chroma_$(date +%Y%m%d).tar.gz chroma_db/`.

## 6. ChromaDB maintenance

Each business has isolated collections under `chroma_db/business_<id>/` (`business_docs_<id>`, `services_<id>`, `employees_<id>`, `knowledge_<id>`, `products_<id>`). CRUD through the service layer keeps them in sync automatically.

To rebuild a business's vector store from PostgreSQL (for example after changing how documents are built):

```bash
docker compose cp scripts/cleanup_and_resync_chromadb.py app:/app/cleanup_and_resync_chromadb.py
docker compose exec app python /app/cleanup_and_resync_chromadb.py   # asks for confirmation
docker compose exec app ls -la chroma_db/business_1/
```

The script deletes `chroma_db/business_<id>/`, recreates the collections and re-syncs business data, services, employees and knowledge documents.

## 7. Onboarding a business owner

Owners join through single-use invitation links (URL-safe token, configurable expiry, optional email restriction, roles `OWNER`, `ADMIN`, `EMPLOYEE`). Create one from the app container:

```bash
docker compose exec app python
```

```python
from app.database import get_database
from app.services.invitation_service import InvitationService
from app.models.business_user import BusinessRole

db = next(get_database())
invitation = InvitationService.create_invitation(
    db=db, business_id=1, role=BusinessRole.OWNER,
    email="owner@example.com", expires_in_days=30,
)
print(InvitationService.generate_invitation_link(invitation))
db.close()
```

The owner opens the link, signs in with Google, the `BusinessUser` is created with the invited role and they land on the admin dashboard.

## 8. Monitoring

- `GET /health`: liveness, also used by the Compose healthcheck (every 30 s, 3 retries).
- Logs: `docker compose logs -f app`, `docker compose logs --tail=100 app | grep -i "error\|warning"`.
- Resources: `docker stats`, `du -sh chroma_db/*`, `docker compose exec redis redis-cli info memory`.
- Worth adding externally: an uptime monitor on `/health` and error tracking (for example Sentry).

## 9. Security checklist

- [ ] Strong, unique `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `WEBHOOK_SECRET_TOKEN`
- [ ] PostgreSQL and Redis not exposed publicly (Compose network only)
- [ ] Firewall allows only 22, 80 and 443; app port 8000 bound to localhost
- [ ] Valid TLS certificate; direct-IP access blocked (`nginx/sites-available/000-block-direct-ip`)
- [ ] `ALLOW_BOOTSTRAP=false` after the first admin exists
- [ ] Daily PostgreSQL backups plus `chroma_db/` and `uploads/` backups
- [ ] Rate limiting at nginx or Cloudflare

Rotating `JWT_SECRET_KEY`: generate a new value, update `.env`, `make restart`. All active sessions are invalidated.

## 10. Troubleshooting

| Symptom | Check |
|---------|-------|
| App container restarts | `docker compose logs app`, `docker stats` (look for OOMKilled) |
| `password authentication failed` | `DATABASE_URL` matches `POSTGRES_*`; `docker compose logs db` |
| Assistant answers without business context | `docker compose logs -f app \| grep -i "chroma\|rag"`; rebuild the vector store (section 6) |
| OpenAI `429` or timeouts | Usage limits in the OpenAI dashboard; key present in `docker compose exec app env` |
| Invitation link rejected | Expired or already used: create a new one (section 7) |
| Permission errors on `chroma_db/` | `sudo chown -R 1000:1000 chroma_db/` (adjust to your container user) |
