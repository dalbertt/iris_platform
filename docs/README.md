# Documentation

Technical documentation for Iris. Most documents are written in Spanish, the language of the team and its first markets; this index is in English.

Some documents predate the move from Telegram to the web chat and still mention it. The [project README](../README.md) describes the current state.

## Architecture

| Document | What it covers |
|----------|----------------|
| [ARCHITECTURE.md](architecture/ARCHITECTURE.md) | System overview: multi-tenant model, services, data model, API layout |
| [flujo_asistente_conversacional.md](architecture/flujo_asistente_conversacional.md) | The conversational pipeline end to end, from HTTP request to LLM response |
| [INFORME_SISTEMA_RAG_CONVERSACIONAL.md](architecture/INFORME_SISTEMA_RAG_CONVERSACIONAL.md) | Technical report on the RAG system for appointment booking, seen from the chat |
| [Optimización_RAG.md](architecture/Optimización_RAG.md) | Conversation strategy designed around the customer journey and sales funnel |
| [Soporte_Dual_Moneda_CUP_USD.md](architecture/Soporte_Dual_Moneda_CUP_USD.md) | Dual-currency (CUP/USD) pricing design |

## Specs

[specs/](specs/README.md): numbered feature specs (`NNNN-feature-name.md`), written before implementation. Examples: [SSE streaming chat](specs/0013-sse-streaming-chat.md), [intent-driven prompt routing](specs/0014-intent-driven-prompt-routing.md), [inventory management](specs/0007-inventory-management.md).

## Design decisions

| Document | Decision |
|----------|----------|
| [ANALISIS_ARQUITECTURA_CONVERSACIONAL.md](development/ANALISIS_ARQUITECTURA_CONVERSACIONAL.md) | Options and trade-offs for the conversational architecture |
| [IMPLEMENTACION_OPENAI_TOOLS_COMPLETA.md](development/IMPLEMENTACION_OPENAI_TOOLS_COMPLETA.md) | Adding OpenAI function calling for real bookings without losing conversational behavior |
| [rag-improvement-plan.md](development/rag-improvement-plan.md) | Fixing incomplete answers to broad questions with category summaries |
| [push-notifications-architecture.md](development/push-notifications-architecture.md) | Web push notifications through PWAs for business owners and customers |

## Deployment and operations

| Document | Purpose |
|----------|---------|
| [PRODUCTION_DEPLOYMENT.md](deployment/PRODUCTION_DEPLOYMENT.md) | Deploying and operating Iris on a VPS with Docker Compose |
| [2026-04-12-automated-deploy-cron.md](deployment/2026-04-12-automated-deploy-cron.md) | Nightly automated deploy with cron and an SSH deploy key |
| [docker-commands.md](deployment/docker-commands.md) | Docker commands used in the project, explained |
| [BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md](guides/BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md) | Creating the first platform admin on an empty system |
