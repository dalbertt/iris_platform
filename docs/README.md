# Documentación del Proyecto - Telegram SaaS Platform

Índice completo de la documentación técnica organizada por categorías.

---

## � Security (Seguridad) ⭐ **¡IMPORTANTE!**

**Directorio:** `docs/` (raíz)

Guías de seguridad VPS, protección contra ataques y análisis de logs.

| Archivo | Descripción |
|---------|-------------|
| **`GUIA_SEGURIDAD_COMPLETA.md`** ⭐ | **¡EMPIEZA AQUÍ!** Guía completa de seguridad VPS con análisis de logs, plan de acción prioritario (urgente/importante/recomendado), protección Cloudflare, Fail2Ban, restricción SSH y troubleshooting. |
| `DESPLIEGUE_SEGURIDAD.md` | Despliegue paso a paso de mejoras de seguridad (headers, rate limiting) con procedimientos de rollback. |
| `SEGURIDAD_BASICA.md` | Conceptos básicos de seguridad VPS y checklist inicial. |

**Scripts relacionados:**
- `scripts/verificar_seguridad_completa.sh` - Script automatizado de verificación de seguridad (Nginx, Docker, Fail2Ban, UFW, SSL, logs)

**Configuraciones de Nginx:**
- `nginx/iris.lab406.com.conf` - Configuración básica con security headers
- `nginx/iris.lab406.com.conf.cloudflare` - Configuración avanzada con Cloudflare IP whitelist (bloquea acceso directo a IP del VPS)

### 🚨 ¿Ves logs sospechosos (BCSCOL, CSCOE, escaneos)?
👉 Lee **`GUIA_SEGURIDAD_COMPLETA.md`** que explica:
- Qué significan esos escaneos (bots buscando vulnerabilidades Cisco VPN)
- Por qué ves IP 172.18.0.1 (es Docker, no el atacante)
- Cómo protegerte completamente con Cloudflare + Fail2Ban + SSH restringido

---

## �📐 Architecture (Arquitectura del Sistema)

**Directorio:** `docs/architecture/`

Documentación sobre decisiones arquitectónicas, diseño del sistema y optimizaciones técnicas.

| Archivo | Descripción |
|---------|-------------|
| `ANALISIS_PLATAFORMAS_IA.md` | Análisis comparativo entre FastAPI y N8N/Agent Builder. Justifica la elección de FastAPI para el sistema conversacional. |
| `INFORME_SISTEMA_RAG_CONVERSACIONAL.md` | Documentación técnica detallada del sistema RAG (Retrieval-Augmented Generation) con ChromaDB y OpenAI. |
| `MVP_MODELS_ALIGNMENT.md` | Directrices de diseño de modelos (Business, Customer, BusinessUser). Alineación con arquitectura MVP multi-tenant. |
| `Optimización_RAG.md` | Customer journey, optimizaciones del pipeline RAG y estrategias para mejorar respuestas conversacionales. |

---

## 🚀 Deployment (Despliegue)

**Directorio:** `docs/deployment/`

Guías de configuración, despliegue y comandos operativos para producción y desarrollo.

| Archivo | Descripción |
|---------|-------------|
| `docker-commands.md` | Comandos Docker de referencia para gestión de contenedores (build, logs, restart, etc.). |
| `DOCUMENTATION.md` | Documentación técnica general del proyecto. Incluye setup, modelos, servicios y endpoints (pendiente actualización con sistema de citas). |

---

## 📘 Guides (Guías de Uso)

**Directorio:** `docs/guides/`

Tutoriales y guías paso a paso para funcionalidades específicas del sistema.

| Archivo | Descripción |
|---------|-------------|
| `BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md` | Guía de emergencia para crear admin de plataforma mediante script directo a base de datos. |
| `SISTEMA_INVITACIONES_COMPLETADO.md` | Documentación del sistema de invitaciones implementado. Incluye flujo completo y validaciones. |

---

## 🔄 Migrations (Migraciones y Refactorizaciones)

**Directorio:** `docs/migrations/`

Documentación histórica de migraciones arquitectónicas, refactorizaciones completadas y cambios mayores.

| Archivo | Descripción |
|---------|-------------|
| `AUTH_DEPENDENCY_UNIFIED.md` | Migración de simplificación de autenticación. Unificación de dependencias OAuth y reducción de complejidad. |
| `DASHBOARD_MIGRATION_COMPLETED.md` | Migración del dashboard para usar modelo BusinessUser en lugar de User. |
| `INFORME_REFACTORIZACION.md` | Reporte histórico de refactorización masiva: ~3,231 líneas eliminadas, 7 archivos borrados. Migración a OpenAI Tools. |
| `MIGRATION_AUTH_BUSINESSUSER_COMPLETED.md` | Migración completa a arquitectura MVP con BusinessUser. Incluye ajustes de autenticación y modelos. |
| `MIGRATION_SERVICES.md` | Guía de creación de servicios para Customer y BusinessUser. Patrones de acceso a datos y validaciones. |

---

## 💻 Development (Desarrollo Activo)

**Directorio:** `docs/development/`

Contexto de desarrollo actual, planes de implementación y progreso de fases en ejecución.

| Archivo | Descripción |
|---------|-------------|
| `CONTEXTO_DESARROLLO.md` | **📍 CONTEXTO PRINCIPAL** - Estado actual Fase 5 (multi-empleados + chatbot integración). Progreso: 95% completado. |
| `phase5_progress.md` | Log detallado de implementación Fase 5 con 16 tests exitosos. Incluye timestamps y validaciones. |
| `PLAN_FASE5_CHATBOT_CITAS.md` | Roadmap de 5 fases para implementación completa (16-21 horas estimadas). Plan maestro de integración chatbot + citas. |
| `ANALISIS_ARQUITECTURA_CONVERSACIONAL.md` | Análisis de opciones arquitectónicas: OpenAI Tools vs FSM vs Híbrido. Justifica elección de OpenAI Function Calling. |
| `IMPLEMENTACION_OPENAI_TOOLS_COMPLETA.md` | Documentación completa de implementación de OpenAI Function Calling/Tools. Incluye estructura de herramientas. |
| `GUIA_OPENAI_TOOLS_INTEGRACION.md` | Guía de integración de OpenAI Tools en el sistema. Patrones de uso y mejores prácticas. |

---

## 📊 Executive (Resúmenes Ejecutivos)

**Directorio:** `docs/executive/`

Resúmenes de alto nivel para stakeholders no técnicos.

| Archivo | Descripción |
|---------|-------------|
| `FASE5_RESUMEN_EJECUTIVO.md` | Resumen ejecutivo de Fase 5 para stakeholders. Logros, KPIs y siguientes pasos. |

---

## 📂 Estructura de Carpetas

```
docs/
├── README.md (este archivo)
├── architecture/        # Diseño y decisiones arquitectónicas
├── deployment/          # Guías de despliegue y configuración
├── guides/              # Tutoriales y guías de uso
├── migrations/          # Histórico de refactorizaciones
├── development/         # Contexto y planes de desarrollo activo
└── executive/           # Resúmenes ejecutivos
```

---

## 🔍 Documentos Clave por Rol

### Para Desarrolladores Nuevos
1. **Comienza aquí:** `development/CONTEXTO_DESARROLLO.md`
2. **Arquitectura:** `architecture/INFORME_SISTEMA_RAG_CONVERSACIONAL.md`
3. **Despliegue local:** `deployment/DOCUMENTATION.md`
4. **Modelos:** `architecture/MVP_MODELS_ALIGNMENT.md`

### Para DevOps/Infraestructura
1. `deployment/docker-commands.md`
2. `deployment/DOCUMENTATION.md` (sección Docker Compose)

### Para Product Owners/Stakeholders
1. `executive/FASE5_RESUMEN_EJECUTIVO.md`
2. `development/PLAN_FASE5_CHATBOT_CITAS.md` (roadmap)

### Para Arquitectos/Tech Leads
1. `architecture/ANALISIS_PLATAFORMAS_IA.md`
2. `architecture/INFORME_SISTEMA_RAG_CONVERSACIONAL.md`
3. `development/ANALISIS_ARQUITECTURA_CONVERSACIONAL.md`
4. `migrations/INFORME_REFACTORIZACION.md`

---

## 📝 Notas

- **Documentación en español:** Todo el proyecto está documentado en español para facilitar colaboración del equipo.
- **Estado de implementación:** La Fase 5 (multi-empleados + chatbot) está al 95% completada según `development/CONTEXTO_DESARROLLO.md`.
- **Actualizaciones pendientes:** `deployment/DOCUMENTATION.md` necesita actualización con sistema de citas completado.
- **Obsolescencia:** Documentos de planificación pre-implementación fueron eliminados tras completarse (ej: PLAN_IMPLEMENTACION_TOOLS.md, PLAN_COLECCIONES_SEPARADAS.md).

---

**Última actualización:** Diciembre 2025  
**Versión del sistema:** Fase 5 (95% completado)  
**Branch activo:** `refactor/cleanup-legacy-code`
