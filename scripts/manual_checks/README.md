# Manual checks

Exploratory scripts used during development to check a feature against a running stack. They print their results instead of asserting, are not part of the automated test suite (`test/`) and do not run in CI. Some may need updates before they run again.

Run them from the repository root, with the stack up (`docker compose up -d`):

```bash
docker compose exec app env PYTHONPATH=. python scripts/manual_checks/<script>.py
```

| Script | Checks | Needs |
|--------|--------|-------|
| `check_availability_queries.py` | Availability questions answered through RAG | DB, OpenAI |
| `check_bootstrap_admin_endpoint.py` | `POST /api/v1/auth/bootstrap/platform-admin` responses | Running API, `ALLOW_BOOTSTRAP=true` |
| `check_employee_api_endpoints.py` | Employee, employee-service and slot REST endpoints | Running API |
| `check_employee_rag_sync.py` | Employee documents built and synced to ChromaDB | DB, OpenAI |
| `check_intent_driven_retrieval.py` | Intent analysis and retrieval strategy end to end | OpenAI, ChromaDB data |
| `check_invitation_endpoints.py` | Invitation and OAuth endpoints are reachable | Running API |
| `check_rag_availability_context.py` | RAG context includes appointment availability | DB, OpenAI |
