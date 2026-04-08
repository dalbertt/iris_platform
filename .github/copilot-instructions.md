# Iris Platform - AI Coding Agent Instructions

## Mandatory Workflow Rules

1. **No code changes without approval**: Before implementing any code change, present the plan (what files change, what the changes are, why). Wait for explicit confirmation before modifying the codebase.
2. **Pattern-first development**: Before implementing anything new, search and analyze existing implementations of technically similar features in the codebase. Follow the same structure, naming conventions, and patterns. Do not invent new patterns when one already exists.
3. **English codebase**: Variable names, function names, comments, and user-facing strings are in English. Follow this convention.

## Project Overview

Multi-tenant SaaS platform for AI-powered business assistants. Each business gets a conversational AI assistant that can take real actions: book appointments (functional) and take product orders (planned). Two main channels: Telegram bots and a Chat Web App, both sharing the same RAG pipeline.

**Business types supported**: Services (appointments), Products (orders), Mixed (both).

## Core Stack

- **Backend**: FastAPI (async) + Python 3.11
- **Database**: PostgreSQL 15 + SQLAlchemy 2.0 + Alembic
- **Cache**: Redis 7 (conversation context, sessions)
- **Vector DB**: ChromaDB (per-business isolated collections in `chroma_db/business_<id>/`)
- **AI**: OpenAI GPT-4o-mini (chat) + Whisper (audio) + text-embedding-3-small | LangChain for orchestration
- **Frontend**: Jinja2 templates + vanilla JS (no frameworks)
- **Deploy**: Docker Compose

## File Organization

```
app/models/        → SQLAlchemy ORM models
app/schemas/       → Pydantic request/response validation
app/services/      → ALL business logic lives here (never in endpoints)
app/api/endpoints/ → Thin controllers: validate → call service → return
app/api/utils/     → Validation utilities
app/templates/     → Jinja2 HTML templates (admin panel, chat, webapp)
app/static/        → CSS, JS, images
alembic/versions/  → Database migrations
```

## Key Architecture Patterns

### Multi-tenancy
Each `Business` has isolated ChromaDB collections, separate bot tokens, and independent catalogs. Pattern: `chroma_db/business_{id}/`, collection names: `products_{id}`, `services_{id}`, `knowledge_{id}`.

### Conversation Pipeline (both Telegram and Web Chat)
```
User message → IntentAnalyzer (GPT-4o-mini, ~200ms)
  → RetrievalStrategy (doc_types + k based on intent)
  → ChromaDB retrieval (services, employees, knowledge, products)
  → UnifiedConversationWithTools (GPT-4o-mini + OpenAI Tools loop)
  → Response sent to user
```

### OpenAI Tools (deterministic actions via LLM)
The LLM has access to tools for real actions. Currently implemented for appointments:
- `check_availability` → verifies a specific time slot
- `get_available_slots` → lists available times for a date range
- `create_appointment` → books appointment in DB, notifies business

**Product tools (`search_products`, `create_order`) are NOT yet implemented** — this is the next development priority.

### Auto-sync to ChromaDB
Any CRUD operation on Products, Services, or KnowledgeDocuments must sync to ChromaDB. Always use the service layer methods, never direct SQLAlchemy for these models.

### Redis Context
Conversation context stored with 24h TTL. Key pattern: `conversation_context:{chat_id}`. Web chat uses prefix `webapp_{session_id}_{business_id}`.

## Critical Conventions

1. **Service layer owns logic**: Endpoints are thin controllers. All business logic in `app/services/`.
2. **DB sessions**: Always `db: Session = Depends(get_database)` in endpoints.
3. **API prefix**: All routes under `/api/v1`.
4. **ChromaDB sync**: CRUD on products/services/knowledge → always sync to vector DB via service layer.
5. **Logging**: `_logger = logging.getLogger(__name__)` everywhere.
6. **Config**: `app/config.py` uses simple `os.getenv()`, not Pydantic BaseSettings.
7. **Bot modes**: Webhooks (production, `USE_WEBHOOKS=true`) or long polling (dev). Never mix.
8. **Telegram webhooks**: Always return HTTP 200 regardless of processing result.
9. **CSS is mobile-first**: All stylesheets for both PWAs (admin panel and customer-facing catalog/chat) must follow the mobile-first approach. Define base styles for mobile, then use `@media (min-width: ...)` breakpoints to progressively enhance for larger screens. Never use `max-width` media queries as the primary responsive strategy.

## What's Functional vs Planned

### Working now:
- Full appointment booking via conversational AI (intent → tools → DB)
- Employee/schedule/slot management
- RAG pipeline (services, employees, knowledge documents, products in ChromaDB)
- Chat Web App at `/chat/{business_slug}` (same pipeline as Telegram)
- Admin panel with auth, dashboard, services, employees, appointments, knowledge
- Voice messages (Whisper transcription → normal pipeline)
- Business branding (logo, colors)
- Manager notifications on new appointments

### Exists partially (models/API, but not in conversational flow):
- Product model with variants, attributes, tags (in DB + ChromaDB)
- Product CRUD API endpoints
- Order model (in DB)
- Product catalog template (designed for Telegram WebApp, not public)

### Not yet implemented:
- Product/order OpenAI Tools for the LLM (the assistant can't take orders yet)
- Product-related intents in IntentAnalyzer
- Product retrieval in RetrievalStrategy
- Public catalog page (`/{slug}` with visual grid + integrated chat)
- Prompt templates by business type (currently hardcoded for beauty salon)

## Strategic Context

See `docs/executive/Plan_Estrategico_2026.md` for product vision, user flows, and development roadmap. Key point: the platform serves Cuban businesses blocked from WhatsApp Business API. The assistant's value is executing real actions (booking, ordering), not just answering questions.
