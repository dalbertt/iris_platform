# Telegram SaaS Platform - AI Coding Agent Instructions

## Project Overview
Multi-tenant SaaS platform for creating AI-powered Telegram chatbots with RAG (Retrieval-Augmented Generation). Each business gets its own bot with conversational AI for product/service queries, **complete appointment booking system**, automatic order detection, catalog management, schedule handling, and multi-channel support (Telegram + Instagram via Manychat).

## Architecture

### Core Stack
- **Backend**: FastAPI 0.115.0 (async) + Python 3.11
- **Database**: PostgreSQL 15 + SQLAlchemy 2.0.36 (ORM) + Alembic (migrations)
- **Cache/Sessions**: Redis 7 (conversation context, user sessions)
- **Vector DB**: ChromaDB 0.5.23 (per-business product + service + knowledge embeddings)
- **AI**: LangChain 0.3.26 + OpenAI (GPT-4o-mini for chat, Whisper for audio, text-embedding-3-small)
- **Multi-channel**: python-telegram-bot 21.9 + Manychat (Instagram integration)
- **Deploy**: Docker Compose with health checks

### Key Architecture Decisions
1. **Multi-tenancy via Business Model**: Each `Business` has isolated ChromaDB collections (`chroma_db/business_<id>/`), separate bot tokens, and independent product/service catalogs
2. **Dual Bot Modes**: Webhooks (production) or long polling (dev) - controlled by `USE_WEBHOOKS` env var
3. **Hybrid RAG Pipeline**: Products + services + knowledge documents + **appointment availability** → Redis context retrieval → ChromaDB semantic search → Customer analysis → OpenAI response generation → Redis context update
4. **Auto-sync Pattern**: Product/Service/Knowledge CRUD operations automatically sync to ChromaDB via service layer methods
5. **Multi-channel Support**: Shared RAG pipeline between Telegram and Instagram (via Manychat webhooks)
6. **Audio Processing**: Whisper integration for voice message transcription with file size/duration limits
7. **Service-Oriented Architecture**: Dedicated services for business logic with validation utilities (`app/api/utils/`)
8. **🆕 Appointment System**: Complete conversational booking flow with intent detection, availability validation, and empathetic customer analysis integration

## Critical Developer Workflows

### Local Development Setup
```bash
# Clone and configure
cp .env.example .env  # Add OPENAI_API_KEY, DATABASE_URL, etc.

# Start services
docker-compose up --build

# Access
# API: http://localhost:8000
# Docs: http://localhost:8000/docs
# Health: http://localhost:8000/health
```

### Database Migrations (Alembic)
```bash
# Inside Docker container or with Poetry
alembic revision --autogenerate -m "description"
alembic upgrade head
alembic downgrade -1
```

### Package Management (Poetry)
```bash
poetry add <package>           # Add dependency
poetry install --no-root       # Install all deps (Docker uses this)
poetry config virtualenvs.create false  # Docker pattern
```

### Testing Bot Changes
1. Create test business via `/api/v1/businesses/` POST endpoint
2. Register bot token from @BotFather
3. Start conversation with `/start` in Telegram
4. Admin commands: `/producto_agregar`, `/producto_listar`, `/productos_web`
5. **🆕 Test appointment flow**: Send messages like "quiero agendar una cita" or "necesito un turno"

### 🆕 Testing Appointment System
- **Manual testing scripts**: Use `test/test_simple.py`, `test/test_appointment_flow.py`, or `test/test_final_validation.py`
- **Run appointment tests**: `python test/test_final_validation.py` (validates complete flow with 100% success rate)
- **Intent detection test**: Try messages like "quiero agendar una cita", "necesito un turno", "¿cuándo tienen disponibilidad?"
- **Callback testing**: Appointment flow includes service selection, date picking, and time slot confirmation via Telegram inline keyboards

## Service Layer Patterns

### Service Organization (`app/services/`)
- **telegram_service.py**: Bot lifecycle, message routing, webhook/polling management
  - `BotInstance` dataclass holds per-business bot config
  - `active_bots: Dict[int, BotInstance]` global cache
  - `handle_update()` routes to RAG or command handlers
  - **🆕 Appointment intent detection**: Processes appointment requests BEFORE RAG pipeline
- **rag_service.py**: RAG pipeline orchestration for products + services + knowledge documents + appointment availability
  - `RAGService._should_retrieve_documents()` filters greetings/farewells to avoid unnecessary vector searches
  - `query_rag_pipeline()` main entry point for conversational queries
  - `sync_service_to_rag()` and `sync_business_to_rag()` for service synchronization
  - **🆕 Appointment integration**: Includes availability info in business context for time-based responses
- **🆕 appointment_service.py**: Complete appointment management with CRUD + availability validation
  - `AppointmentManagementService.create_appointment()` with conflict detection
  - `_is_slot_available()` validates business hours + service schedules + existing appointments
  - `get_available_slots()` generates available time slots for date ranges
  - `get_appointment_stats()` provides analytics (total, pending, confirmed, weekly/monthly)
- **🆕 appointment_interaction_handler.py**: Conversational appointment booking flow via Telegram
  - `AppointmentInteractionHandler.handle_appointment_intent()` detects booking intentions
  - `_start_appointment_flow()` begins service selection with empathetic messaging
  - `handle_callback_query()` manages service/date/time selection callbacks
  - **Customer analysis integration**: Uses `CustomerAnalysisService` for persona-based responses
- **product_management_service.py**: CRUD + ChromaDB auto-sync
  - Always call `_sync_product_to_vector_db()` after product changes
- **knowledge_service.py**: Knowledge document CRUD + ChromaDB auto-sync
  - `create_knowledge_document()` and `update_knowledge_document()` auto-sync to RAG
- **business_service.py**: Business management with bot lifecycle integration
  - `create_business()` handles bot config and RAG sync automatically
  - Manages business status and bot reloading
- **conversation_context_service.py**: Dedicated Redis context management
  - `ConversationContextService` handles context TTL, size limits (10 messages)
  - Special modes: order mode, pending orders with separate TTLs
- **order_service.py**: Intent detection for orders using LLM
  - `OrderDetectionService.detect_order_intent()` analyzes user messages
- **customer_analysis_service.py**: Customer stage and intent analysis
  - `CustomerAnalysisService.analyze_customer()` returns sales funnel stage and persona recommendations
  - **🆕 Appointment intent detection**: Recognizes `agendar_cita` and `agendar_consulta` intentions
- **audio_service.py**: Whisper integration for voice transcription
  - `download_telegram_file()` and `transcribe_audio()` handle voice messages
- **user_service.py**: User management and permissions

### Redis Context Management Pattern
```python
# Used in telegram_service.py and rag_service.py
redis_client.set(f"conversation_context:{chat_id}", json.dumps(messages), ex=timedelta(hours=24))
context = json.loads(redis_client.get(f"conversation_context:{chat_id}") or "[]")
```

### ChromaDB Multi-tenancy Pattern
```python
# Each business gets isolated vector store for products, services AND knowledge documents
persist_directory = f"./chroma_db/business_{business_id}"
vector_store = Chroma(
    collection_name=f"products_{business_id}",  # or f"services_{business_id}", f"knowledge_{business_id}"
    embedding_function=self.embeddings,
    persist_directory=persist_directory
)
```

## Database Schema Key Points

### Models (`app/models/`)
- **Business**: One-to-many with Products/Services/Users/Orders/Appointments. Key fields:
  - `telegram_bot_token` (unique)
  - `sales_notification_chat_id` for order alerts
  - `chatbot_enabled`, `auto_order_detection` feature flags
  - `manychat_enabled` for Instagram integration
- **Product**: JSONB columns for flexibility:
  - `attributes`: {"color": "red", "size": "M"}
  - `variants`: [{"price": 29.99, "stock_quantity": 10}]
  - `tags`, `keywords`: Arrays for RAG search optimization
- **Service**: Professional services with categories (BEAUTY, HEALTH, CONSULTING, etc.):
  - `category`: ServiceCategory enum (BEAUTY, HAIR, CONSULTING, THERAPY, etc.)
  - `service_type`: ServiceType enum (INDIVIDUAL, GROUP, PACKAGE, SUBSCRIPTION)
  - `duration_minutes`: Service duration
  - `requires_appointment`: Boolean flag for appointment-based services
  - `attributes`: JSONB for flexible metadata
- **🆕 Appointment**: Complete appointment management model:
  - `appointment_datetime`: DateTime with timezone support
  - `duration_minutes`: Inherited from service, customizable
  - `status`: AppointmentStatus enum (PENDING, CONFIRMED, CANCELLED, COMPLETED, NO_SHOW, RESCHEDULED)
  - `client_name`, `client_phone`, `client_email`: Client information
  - `client_notes`, `admin_notes`: Notes from both sides
  - `confirmed_at`, `cancelled_at`: Status tracking timestamps
  - `original_appointment_id`: Self-reference for rescheduled appointments
- **BusinessSchedule**: Operating hours per business:
  - `day_of_week`: DayOfWeek enum (MONDAY to SUNDAY)
  - `open_time`, `close_time`: Daily operating hours
  - `break_start_time`, `break_end_time`: Optional break periods
- **🆕 ServiceSchedule**: Service-specific availability (extends BusinessSchedule):
  - Links to specific services for customized scheduling
  - Overrides business hours for specialized services
- **KnowledgeDocument**: FAQ/policies/services documents with categorization and auto-sync to RAG
- **Order**: Links User + Business, stores `order_items` as JSONB
- **User**: Telegram users with `telegram_chat_id` (NOT unique - users can exist in multiple businesses)
  - **🆕 Appointment relationship**: One-to-many with appointments

### Query Patterns
Always use `db: Session = Depends(get_database)` injection in endpoints. Close sessions automatically via context manager in `database.py`.

## API Endpoint Conventions

### Structure (`app/api/endpoints/`)
- All routers use prefix `/api/v1`
- Pydantic schemas in `app/schemas/` for request/response validation
- Validation utilities in `app/api/utils/` for business logic constraints
- Example pattern:
```python
@router.post("/products/", response_model=ProductResponse)
async def create_product(product: ProductCreate, db: Session = Depends(get_database)):
    # 1. Validate business_id exists
    # 2. Create product in PostgreSQL
    # 3. Sync to ChromaDB (product_management_service)
    # 4. Return response
```

### Service Management Endpoints (`service_management.py`)
- Full CRUD for services with categories (beauty, health, consulting, etc.)
- Bulk operations: `PUT /services/bulk/status` for batch status updates
- Service statistics: `GET /services/stats/{business_id}` for analytics
- Auto-sync to ChromaDB after all service CRUD operations

### 🆕 Appointment Management Endpoints (`appointments.py`)
- Complete CRUD API: `POST /appointments/`, `GET /appointments/{id}`, `PUT /appointments/{id}`, `DELETE /appointments/{id}`
- Availability checking: `POST /appointments/availability` - validates time slots against business hours and existing appointments
- Statistics: `GET /appointments/stats/{business_id}` - provides comprehensive analytics (total, pending, confirmed, weekly/monthly metrics)
- List with filters: `GET /appointments/?business_id={id}&status={status}&date_from={date}&date_to={date}`

### 🆕 WebApp Appointments (`webapp_appointments.py`)
- Administrative dashboard: `GET /webapp/appointments/dashboard/{business_id}` - full-featured appointment management interface
- Calendar view: `GET /webapp/appointments/calendar/{business_id}` - interactive calendar with appointment visualization
- Configuration interface: `GET /webapp/appointments/settings/{business_id}` - business schedule and service setup

### Webhook Endpoint (`telegram_webhook.py`)
- One dynamic endpoint per business: `/telegram/webhook/{business_id}`
- Looks up bot config from `active_bots` cache
- Always returns 200 (Telegram requirement)

### Manychat Integration (`manychat.py`)
- Instagram webhook endpoint: `/manychat/webhook/{business_id}`
- Shares RAG pipeline with Telegram for consistent responses
- Requires `manychat_enabled=True` on Business model

## Configuration & Environment

### Required Env Vars (.env)
```bash
OPENAI_API_KEY=sk-...              # Required for RAG
DATABASE_URL=postgresql://...       # PostgreSQL connection
REDIS_HOST=redis                   # Container name or localhost
USE_WEBHOOKS=false                 # true for production
WEBHOOK_BASE_URL=https://...       # Required if USE_WEBHOOKS=true

# Audio processing (Whisper)
MAX_AUDIO_DURATION_SECONDS=120     # Voice message limit
MAX_AUDIO_FILE_SIZE_MB=25          # File size limit
TEMP_AUDIO_DIR=./temp_audio        # Temp directory for audio files
```

### Settings Pattern (`app/config.py`)
Simple class with `os.getenv()`. No Pydantic BaseSettings (kept lightweight).

## Common Pitfalls & Conventions

1. **Always sync products to ChromaDB**: Use `ProductManagementService` methods, not direct SQLAlchemy
2. **Bot mode switching**: Check `settings.USE_WEBHOOKS` - don't mix polling/webhook operations
3. **Redis connection handling**: Service uses `get_redis_client()` with connection retry and graceful fallback to None
4. **Conversation context**: 24-hour TTL in Redis, cleared on new conversations
5. **RAG optimization**: `_should_retrieve_documents()` filters prevent expensive vector searches for greetings
6. **JSONB queries**: Use `.cast(JSONB)` for filtering JSONB columns in SQLAlchemy
7. **Docker volumes**: `chroma_db/` is mounted - persists between restarts
8. **Audio file handling**: Use `AudioService` for Whisper transcription, auto-cleanup after 24h
9. **Knowledge documents**: Always sync to RAG after CRUD operations via `KnowledgeService`
10. **Customer analysis**: Use `CustomerAnalysisService.analyze_customer()` for persona-based responses
11. **Service validation**: Use utilities in `app/api/utils/service_validators.py` for business constraints
12. **Context service pattern**: Use `ConversationContextService` for all Redis context operations
13. **🆕 Appointment flow priority**: Appointment intent detection runs BEFORE RAG pipeline in `telegram_service.py`
14. **🆕 Appointment testing**: Use test scripts in `test/` directory for validating appointment flows
15. **🆕 WebApp integration**: Appointment dashboard uses Jinja2 templates in `app/templates/appointments/`

## Testing & Debugging

### Health Check Endpoints
- `/health` - Basic app health + mode (webhook/polling)
- `/api/v1/health` - Detailed service status

### 🆕 Testing Infrastructure
- **No formal test suite**: Validation via Swagger UI (`/docs`) and manual test scripts
- **Appointment validation scripts**: `test/test_final_validation.py` provides comprehensive appointment flow testing
- **100% validated appointment system**: Complete appointment flow tested and production-ready
- **Test patterns**: Mock `send_message_func` for testing Telegram interactions without real bot API calls

### Common Debug Commands
```bash
# Check logs
docker-compose logs -f app

# Check Redis connection
docker-compose exec redis redis-cli ping

# Check PostgreSQL
docker-compose exec db psql -U postgres -d telegram_saas

# Inspect ChromaDB
# Files are in chroma_db/business_<id>/ on host machine
```

### Manual RAG Testing
Use `/api/v1/products/` POST to create test products, then chat with bot. Check logs for:
- `_should_retrieve_documents()` decision
- ChromaDB retrieval results
- OpenAI API call timing

## Code Style & Patterns

- Spanish variable/function names and comments (matches existing codebase)
- Use async/await for all I/O operations (FastAPI, httpx, Telegram)
- Logging: `_logger = logging.getLogger(__name__)` pattern everywhere
- Type hints preferred but not strict (gradual typing)
- Pydantic models for API validation, SQLAlchemy models for database
- No explicit test suite - validate via Swagger UI (`/docs`)

## File Organization Logic

- **app/models/**: SQLAlchemy ORM (database schema)
- **app/schemas/**: Pydantic models (API validation)
- **app/services/**: Business logic (never in endpoints)
- **app/api/endpoints/**: Thin controllers (validate → call service → return)
- **app/static/**: Telegram Web App HTML/CSS/JS
- **alembic/versions/**: Database migrations (auto-generated)

## Key Integration Points

1. **Telegram ↔ FastAPI**: Webhooks hit `/telegram/webhook/{business_id}`, processed by `handle_update()`
2. **FastAPI ↔ RAG**: Endpoints call `query_rag_pipeline()` with business context
3. **Product CRUD ↔ ChromaDB**: Auto-sync via `_sync_product_to_vector_db()`
4. **Redis ↔ Conversation**: Context stored/retrieved with 24h TTL
5. **LangChain ↔ OpenAI**: Configured in `RAGService.__init__()` with retry logic
6. **Manychat ↔ Instagram**: Shared RAG pipeline via `/manychat/webhook/{business_id}`
7. **Whisper ↔ Audio**: Voice transcription via `AudioService.transcribe_audio()`
8. **🆕 Appointment Intent ↔ RAG**: Appointment detection runs BEFORE RAG, bypasses normal flow when booking detected
9. **🆕 Telegram Callbacks ↔ Appointment Flow**: Inline keyboard callbacks route through `AppointmentInteractionHandler.handle_callback_query()`

## When Modifying RAG Pipeline

1. **Adding product fields**: Update `_create_product_document()` in `rag_service.py` to include in embeddings
2. **Changing retrieval logic**: Modify `_should_retrieve_documents()` pattern matching
3. **Tuning responses**: Adjust `ChatOpenAI` temperature (default 0.3) or prompts in `query_rag_pipeline()`
4. **Optimizing performance**: ChromaDB collection size grows with products - consider archiving inactive products
5. **Customer analysis integration**: Use `CustomerAnalysisService.analyze_customer()` for persona-based prompts
6. **Adding knowledge document types**: Update category enums and sync logic in `KnowledgeService`
7. **Service integration**: Use `sync_service_to_rag()` for new service fields in embeddings
8. **Business schedule queries**: Schedule information is included in business context for time-based responses
9. **🆕 Appointment availability integration**: RAG pipeline now includes availability data when customer intent includes appointment booking
10. **🆕 Appointment priority handling**: Customer messages with appointment intent bypass normal RAG flow - handled directly by `AppointmentInteractionHandler`

## Production Deployment Notes

- Use `USE_WEBHOOKS=true` with valid `WEBHOOK_BASE_URL`
- Configure webhook via `/api/v1/telegram/setup-webhooks` POST
- Set up Redis persistence (`--appendonly yes` in docker-compose)
- Monitor health checks (30s intervals configured)
- ChromaDB data persists in Docker volume - backup `chroma_db/` directory
- Uvicorn runs with `--reload` (remove for production)
