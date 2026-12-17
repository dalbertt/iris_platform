# Iris Platform

**English** · [Español](README.md)

[![CI](https://github.com/dalbertt/iris_platform/actions/workflows/ci.yml/badge.svg)](https://github.com/dalbertt/iris_platform/actions/workflows/ci.yml)

A multi-tenant SaaS that gives each service business (beauty salons, lash studios, barbershops and similar) an AI assistant that **takes real actions**: it checks live staff availability, books the appointment in the database and notifies the team, instead of only answering questions.

**Stack:** FastAPI · PostgreSQL · Redis · ChromaDB · OpenAI GPT-4o-mini with tool calling · SSE · Docker Compose

**Demo:** [iris.lab406.com/demo](https://iris.lab406.com/demo) (a fictitious business; the chat is at [/chat/demo](https://iris.lab406.com/chat/demo)) · [Run it locally in 5 minutes](#run-it-in-5-minutes)

<!-- Screenshots: uncomment when the files exist in docs/img/ (see docs/img/README.md)
| Chat booking an appointment | Public catalog | Admin panel |
|---|---|---|
| ![Chat booking an appointment](docs/img/chat-booking.gif) | ![Public catalog](docs/img/catalog.png) | ![Admin panel](docs/img/admin-dashboard.png) |
-->

The assistant runs in production with real businesses. The UI and the assistant speak Spanish, the language of its market (first Cuba, now Uruguay).

## What it does

- **Customers** chat 24/7 at `/chat/{slug}` with no app to install. They ask in natural language ("can I get a lash appointment Tuesday afternoon?") and the assistant offers real free slots, books the chosen one and confirms it.
- **Answers are grounded** in each business's own services, prices, staff and knowledge documents through retrieval over its private vector collections.
- **Business owners** get an admin panel: appointments, services, staff and their weekly slots, opening hours, knowledge base, products and inventory, expenses and cash-flow reports, branding, users with roles, and web push notifications for new bookings.
- **Each business** also gets a public catalog page at `/{slug}` with its branding and the chat built in.

## How the assistant works

```mermaid
flowchart LR
    U([Customer in the web chat]) -->|message| IA[IntentAnalyzer<br/>GPT-4o-mini]
    IA --> RS[RetrievalStrategy<br/>document types and k]
    RS --> V[(ChromaDB<br/>per-business collections)]
    V --> LLM[GPT-4o-mini<br/>with tool calling]
    LLM <-->|check_availability<br/>get_available_slots<br/>create_appointment| DB[(PostgreSQL)]
    LLM -->|answer and progress over SSE| U
    R[(Redis<br/>24 h context)] <-.-> LLM
```

1. [`IntentAnalyzer`](app/services/intent_analyzer.py) classifies the message and extracts entities (service, staff member, date and time).
2. [`RetrievalStrategy`](app/services/retrieval_strategy.py) decides which document types to retrieve, and how many, for that intent.
3. [`RAGService`](app/services/rag_service.py) searches the business's ChromaDB collections (services, staff, knowledge, products).
4. [`UnifiedConversationWithTools`](app/services/unified_conversation_with_tools.py) runs GPT-4o-mini with the tools that fit the intent.
5. [`OpenAIToolsService`](app/services/openai_tools_service.py) executes the actions against the database: `check_availability`, `get_available_slots`, `create_appointment`, plus `search_products` and `create_order` for product businesses.

Progress events ("checking availability…") and the final answer are streamed to the browser over Server-Sent Events. Conversation context lives in Redis, and every create, update or delete on services, products and knowledge is synced to ChromaDB through the service layer.

## Design decisions and trade-offs

- **Isolated vector collections per business** (`chroma_db/business_{id}/`) instead of one shared index filtered by tenant: a filtering bug cannot leak one business's data into another's answers, and re-indexing one business never touches the others. The cost is more directories and a slower startup with many tenants.
- **Intent analysis before retrieval**: a short GPT-4o-mini call decides what to retrieve. Less context goes to the model and the instructions are specific to the intent; with a generic prompt the model tended to reply in prose instead of calling a tool ([spec 0014](docs/specs/0014-intent-driven-prompt-routing.md)).
- **Actions go through deterministic tools, not free text**: the LLM decides *when* to book, but availability and the booking itself are validated and written by code against PostgreSQL, so a hallucination cannot book an occupied slot.
- **SSE streaming**: a reply that needs several tool calls can take 5–15 s, so the chat shows what the assistant is doing instead of a static typing indicator ([spec 0013](docs/specs/0013-sse-streaming-chat.md)). SSE was chosen over WebSockets because the flow is one-way and works with a plain `POST` behind nginx.
- **Own web chat instead of WhatsApp**: the project started in Cuba, where businesses were blocked from the WhatsApp Business API. With the market now in Uruguay, a WhatsApp Cloud API integration is in development on top of the same pipeline.
- **Telegram deprecated**: it was the first channel, but end customers did not adopt it. The code remains, unmaintained; all new work targets the web chat.
- **Jinja2 and vanilla JavaScript**: one developer, server-rendered pages and lightweight PWAs with no build step, at the cost of more manual UI work.
- **Not done yet, by business priority**: automatic stock deduction for chat orders, prompts per business type (currently tuned for beauty) and voice messages in the web chat. Current customers book appointments, so that path came first.

## Run it in 5 minutes

You need Docker and an OpenAI API key.

```bash
git clone https://github.com/dalbertt/iris_platform.git
cd iris_platform
cp .env.example .env            # set OPENAI_API_KEY; the other defaults work locally
docker compose up -d --build
docker compose exec app alembic upgrade head
docker compose exec app python scripts/seed_demo_business.py
```

The last command creates **Estudio Aurora (demo)**, a fictitious business with 4 services, 2 staff members, weekly slots and knowledge documents, and builds its ChromaDB collections.

- Chat: http://localhost:8000/chat/demo. Try *"¿Qué servicios tienen?"* and then *"Quiero extensión de pestañas el martes, ¿qué horarios hay?"*. Give a name and a phone number and the appointment is stored.
- Public catalog: http://localhost:8000/demo
- Interactive API docs: http://localhost:8000/docs

The admin panel signs in with Google: set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` and create the first admin with the [bootstrap guide](docs/guides/BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md) (in Spanish).

## Project status

- **In production:** end-to-end booking through chat, the streaming web chat, the full admin panel, multi-tenant RAG with automatic sync, Google sign-in with role-based invitations, web push notifications and the public catalog.
- **Partial:** ordering products through chat (the tools exist; automatic stock deduction and the business notification are missing), product intents, and prompts per business type.
- **Not implemented:** voice messages in the web chat (Whisper transcription exists only in the legacy flow).

## More

- [Spanish README](README.md): full feature list, stack details, environment variables and deployment.
- [Documentation index](docs/README.md): architecture, numbered feature specs, design notes and the [production deployment guide](docs/deployment/PRODUCTION_DEPLOYMENT.md).

## License

The source is published for reading and evaluation only; all rights reserved. No permission is granted to use, copy, modify or deploy it without written consent. See [LICENSE](LICENSE).
