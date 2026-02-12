# Plan de Limpieza: Eliminación de Código Manychat

## 📋 Contexto del Proyecto

Inicialmente el proyecto estaba enfocado en Telegram y buscaba integrar Instagram a través de Manychat, pero no fue técnicamente posible.

El proyecto se ha **refocado** en:
- ✅ Plataforma de gestión para negocios
- ✅ Chat propio para clientes finales
- ✅ Desarrollos propios (sin dependencias de terceros como Manychat)

## 🎯 Objetivo
Eliminar **TODO** el código relacionado con Manychat para limpiar el proyecto y prepararlo para futuros desarrollos propios.

---

## 📊 Plan de Limpieza (Orden Recomendado)

### **FASE 1: Preparación y Respaldo** ✅
**Prioridad:** CRÍTICA  
**Tiempo estimado:** 15 minutos

#### Tareas:
- [ ] **1.1** Crear una rama de respaldo
  ```bash
  git checkout -b backup/before-manychat-cleanup
  git push origin backup/before-manychat-cleanup
  ```

- [ ] **1.2** Crear snapshot de la base de datos (si está en producción)
  ```bash
  docker-compose exec db pg_dump -U postgres telegram_saas > backup_$(date +%Y%m%d_%H%M%S).sql
  ```

- [ ] **1.3** Documentar configuraciones actuales de Manychat (si hay negocios que lo usan)
  ```sql
  SELECT id, name, manychat_enabled, manychat_api_token IS NOT NULL as has_token 
  FROM businesses 
  WHERE manychat_enabled = true;
  ```

---

### **FASE 2: Análisis de Impacto** 📍
**Prioridad:** ALTA  
**Tiempo estimado:** 20 minutos

#### Archivos Afectados (Inventario Completo):

**🔴 Archivos a ELIMINAR COMPLETAMENTE:**
```
app/api/endpoints/manychat.py (509 líneas)
app/services/manychat_service.py (245 líneas)
docs/guides/manychat-api-implementation.md
docs/guides/manychat-timeout-solution-analysis.md
```

**🟡 Archivos a MODIFICAR (eliminar referencias):**
```
app/models/business.py (líneas 44-46)
app/schemas/business.py (líneas 20-22, 44-46, 77-79)
app/main.py (línea 72)
README.md (11 referencias)
.github/copilot-instructions.md (13 referencias)
docker-compose.yml (línea 15 - comentario DNS)
test/test_business_settings.py (líneas 62, 71)
```

**🟢 MIGRACIONES de Base de Datos:**
```
alembic/versions/0b7b9fdfcf6e_add_manychat_api_token_and_webhook_.py
alembic/versions/d10219718a46_initial_database_refactored.py (línea 36)
```

#### Tareas de Análisis:
- [x] **2.1** Verificar que no hay negocios activos usando Manychat en producción
- [x] **2.2** Revisar logs para ver si hay llamadas recientes a endpoints de Manychat
- [x] **2.3** Confirmar que no hay integraciones externas apuntando a `/api/v1/manychat/`

---

### **FASE 3: Base de Datos - Migración de Limpieza** 🗄️
**Prioridad:** ALTA  
**Tiempo estimado:** 30 minutos

**IMPORTANTE:** Esta fase debe hacerse con cuidado para no corromper la base de datos.

#### Tareas:
- [x] **3.1** Crear nueva migración para **eliminar** columnas de Manychat
  ```bash
  alembic revision --autogenerate -m "remove_manychat_fields_from_business"
  ```

- [x] **3.2** Editar la migración generada para asegurar:
  ```python
  def upgrade():
      op.drop_column('businesses', 'manychat_enabled')
      op.drop_column('businesses', 'manychat_api_token')
      op.drop_column('businesses', 'manychat_webhook_secret')
  
  def downgrade():
      op.add_column('businesses', sa.Column('manychat_enabled', sa.Boolean(), default=True))
      op.add_column('businesses', sa.Column('manychat_api_token', sa.String(500), nullable=True))
      op.add_column('businesses', sa.Column('manychat_webhook_secret', sa.String(255), nullable=True))
  ```

- [x] **3.3** Probar la migración en entorno de desarrollo
  ```bash
  alembic upgrade head
  ```

- [x] **3.4** Verificar que la base de datos funciona correctamente
  ```bash
  # Probar que los negocios se cargan sin errores
  docker-compose logs app | grep -i error
  ```

- [ ] **3.5** Opcional: Eliminar migraciones antiguas de Manychat
  - ⚠️ **SOLO** si la base de datos ya tiene las columnas eliminadas
  - Archivos: `0b7b9fdfcf6e_add_manychat_api_token_and_webhook_.py` 
  - Editar `d10219718a46_initial_database_refactored.py` (línea 36)

---

### **FASE 4: Backend - Código Python** 🐍
**Prioridad:** ALTA  
**Tiempo estimado:** 45 minutos

#### 4.1 Eliminar Archivos Completos
- [x] **4.1.1** Eliminar endpoint de Manychat
  ```bash
  rm app/api/endpoints/manychat.py
  ```

- [x] **4.1.2** Eliminar servicio de Manychat
  ```bash
  rm app/services/manychat_service.py
  ```

#### 4.2 Modificar `app/models/business.py`
- [x] **4.2.1** Eliminar campos de Manychat:
  ```python
  # ELIMINAR estas 3 líneas (44-46):
  manychat_enabled = Column(Boolean, default=True)
  manychat_api_token = Column(String(500), nullable=True)
  manychat_webhook_secret = Column(String(255), nullable=True)
  ```

#### 4.3 Modificar `app/schemas/business.py`
- [x] **4.3.1** Eliminar de `BusinessBase` (líneas 20-22)
- [x] **4.3.2** Eliminar de `BusinessUpdate` (líneas 44-46)
- [x] **4.3.3** Eliminar de `BusinessInDB` (líneas 77-79)

#### 4.4 Modificar `app/main.py`
- [x] **4.4.1** Eliminar import de manychat:
  ```python
  # ELIMINAR de la línea 12-13:
  from app.api.endpoints import (
      # ... otros imports ...
      manychat,  # <-- ELIMINAR ESTA LÍNEA
      # ... otros imports ...
  )
  ```

- [x] **4.4.2** Eliminar router de manychat (línea 72):
  ```python
  # ELIMINAR esta línea:
  app.include_router(manychat.router, prefix="/api/v1")
  ```

#### 4.5 Verificar Importaciones
- [x] **4.5.1** Buscar cualquier otra referencia a manychat en el código:
  ```bash
  grep -r "manychat" app/ --include="*.py" | grep -v __pycache__
  ```

---

### **FASE 5: Testing** 🧪
**Prioridad:** MEDIA  
**Tiempo estimado:** 20 minutos

#### Tareas:
- [x] **5.1** Modificar `test/test_business_settings.py`
  - Eliminar líneas 62, 71 (referencias a manychat_enabled)

- [x] **5.2** Ejecutar tests básicos:
  ```bash
  # Verificar que la app arranca sin errores
  docker-compose up --build
  
  # Probar crear un negocio sin campos de manychat
  # Usar Swagger UI: http://localhost:8000/docs
  ```

- [x] **5.3** Verificar endpoints de salud:
  ```bash
  curl http://localhost:8000/health
  curl http://localhost:8000/api/v1/health
  ```

---

### **FASE 6: Documentación** 📚
**Prioridad:** MEDIA  
**Tiempo estimado:** 30 minutos

#### 6.1 Eliminar Documentación de Manychat
- [x] **6.1.1** Eliminar guías completas:
  ```bash
  rm docs/guides/manychat-api-implementation.md
  rm docs/guides/manychat-timeout-solution-analysis.md
  ```

#### 6.2 Actualizar README.md
- [ ] **6.2.1** Eliminar sección "Integración con Instagram (Manychat)" (líneas 112-114)
- [ ] **6.2.2** Actualizar descripción inicial (línea 7) - eliminar mención a Instagram/Manychat
- [ ] **6.2.3** Actualizar stack tecnológico (línea 20) - eliminar "+ Manychat (Instagram)"
- [ ] **6.2.4** Actualizar estructura de archivos (línea 145) - eliminar `manychat.py`
- [ ] **6.2.5** Eliminar paso de configuración (línea 177)
- [ ] **6.2.6** Eliminar endpoint de webhook (línea 190)
- [ ] **6.2.7** Actualizar features (línea 216)

#### 6.3 Actualizar `.github/copilot-instructions.md`
- [ ] **6.3.1** Eliminar menciones a multi-canal (líneas 4, 14, 22)
- [ ] **6.3.2** Eliminar campo `manychat_enabled` de Business model (línea 138)
- [ ] **6.3.3** Eliminar sección "Manychat Integration" (líneas 210-213)
- [ ] **6.3.4** Eliminar integración en Key Integration Points (línea 310)

#### 6.4 Actualizar este documento
- [ ] **6.4.1** Marcar el plan como completado
- [ ] **6.4.2** Agregar fecha de finalización
- [ ] **6.4.3** Documentar problemas encontrados (si los hubo)

---

### **FASE 7: Docker y Configuración** 🐳
**Prioridad:** BAJA  
**Tiempo estimado:** 10 minutos

#### Tareas:
- [ ] **7.1** Limpiar `docker-compose.yml`
  - Eliminar comentario DNS para api.manychat.com (línea 15)

- [ ] **7.2** Verificar variables de entorno (si existen)
  - Revisar `.env.example` y `.env` por cualquier variable MANYCHAT_*

---

### **FASE 8: Validación Final** ✅
**Prioridad:** CRÍTICA  
**Tiempo estimado:** 30 minutos

#### Checklist de Validación:
- [ ] **8.1** Búsqueda global de referencias:
  ```bash
  # Debe retornar SOLO referencias en este documento y backups
  grep -ri "manychat" . --exclude-dir={.git,__pycache__,chroma_db,node_modules} --exclude="*.md"
  ```

- [ ] **8.2** La aplicación debe arrancar sin errores:
  ```bash
  docker-compose down -v
  docker-compose up --build
  # Revisar logs: NO debe haber errores de importación de manychat
  ```

- [ ] **8.3** CRUD de Business funciona correctamente:
  - Crear negocio nuevo
  - Actualizar negocio existente
  - Listar negocios
  - Eliminar negocio de prueba

- [ ] **8.4** Bot de Telegram funciona correctamente:
  - Enviar mensaje de prueba al bot
  - RAG responde correctamente
  - No hay referencias a Manychat en logs

- [ ] **8.5** Base de datos está limpia:
  ```sql
  -- Debe retornar error "column does not exist"
  SELECT manychat_enabled FROM businesses LIMIT 1;
  ```

- [ ] **8.6** Swagger UI funciona sin errores:
  - http://localhost:8000/docs
  - No debe haber endpoint `/manychat/`
  - Schemas de Business no deben tener campos manychat_*

---

### **FASE 9: Commit y Deploy** 🚀
**Prioridad:** CRÍTICA  
**Tiempo estimado:** 20 minutos

#### Tareas:
- [ ] **9.1** Hacer commit de los cambios:
  ```bash
  git add .
  git commit -m "refactor: remove Manychat integration completely
  
  - Removed manychat endpoint and service files
  - Dropped manychat fields from Business model
  - Cleaned up documentation and references
  - Updated migration to remove manychat columns
  
  Reason: Project refocus on proprietary chat platform"
  ```

- [ ] **9.2** Push a rama de desarrollo:
  ```bash
  git push origin main  # o tu rama de trabajo
  ```

- [ ] **9.3** Si está en producción, planificar deployment:
  - Notificar a usuarios si hay negocios usando Manychat
  - Aplicar migración de base de datos
  - Desplegar nueva versión
  - Monitorear logs post-deployment

---

## 📝 Notas y Consideraciones

### ⚠️ Advertencias Importantes:
1. **Base de Datos en Producción:** Si hay negocios con `manychat_enabled=true`, notificarlos antes de eliminar
2. **Webhooks Externos:** Si Manychat tenía webhooks configurados, estos comenzarán a fallar (404)
3. **Rollback:** La rama de backup permite revertir si algo falla
4. **Testing:** Probar EXHAUSTIVAMENTE en desarrollo antes de producción

### 🔄 Plan de Rollback (si algo sale mal):
```bash
# 1. Volver a rama de backup
git checkout backup/before-manychat-cleanup

# 2. Revertir migración de base de datos
alembic downgrade -1

# 3. Reiniciar servicios
docker-compose down -v
docker-compose up --build
```

### 📊 Métricas de Limpieza:
- **Archivos eliminados:** ~6 archivos
- **Líneas de código eliminadas:** ~800+ líneas
- **Campos de base de datos eliminados:** 3 columnas
- **Endpoints eliminados:** 1 (`/api/v1/manychat/webhook/{business_id}`)
- **Dependencias externas eliminadas:** api.manychat.com

---

## ✅ Estado del Plan
- **Estado:** 🔴 PENDIENTE
- **Fecha de creación:** 2026-02-11
- **Fecha de finalización:** _Pendiente_
- **Responsable:** _Tu nombre_

---

## 📋 Checklist Rápido (Para Copiar y Pegar)

Si prefieres un checklist más condensado, aquí está la versión ejecutiva:

```markdown
## Checklist Ejecutivo - Limpieza Manychat

### Pre-requisitos
- [x] Backup de base de datos hecho
- [x] Rama de respaldo creada
- [x] No hay uso activo de Manychat

### Eliminaciones
- [x] rm app/api/endpoints/manychat.py
- [x] rm app/services/manychat_service.py
- [x] rm docs/guides/manychat-*.md

### Modificaciones de Código
- [x] app/models/business.py (eliminar 3 campos)
- [x] app/schemas/business.py (eliminar de 3 clases)
- [x] app/main.py (eliminar import y router)

### Base de Datos
- [x] Crear migración: remove_manychat_fields
- [x] Aplicar migración: alembic upgrade head

### Documentación
- [x] Actualizar README.md (11 referencias)
- [x] Actualizar copilot-instructions.md (13 referencias)
- [x] Actualizar docker-compose.yml (1 comentario)

### Testing
- [ ] App arranca sin errores
- [ ] CRUD de Business funciona
- [ ] Bot de Telegram funciona
- [ ] grep -ri "manychat" retorna solo este archivo

### Deploy
- [ ] Commit y push
- [ ] Deploy a producción (si aplica)
- [ ] Monitorear logs
```

---

## 🆘 Soporte y Problemas

Durante el proceso de limpieza, si encuentras algún problema:

1. **No toques la rama de backup** hasta confirmar que todo funciona
2. **Documenta el problema** en la sección de notas adicionales abajo
3. **Consulta los logs** para entender la causa raíz
4. **Revierte si es necesario** usando el plan de rollback

### Notas Adicionales Durante la Limpieza:
```
(Espacio para documentar problemas encontrados durante el proceso)

Problema 1: ...
Solución: ...

Problema 2: ...
Solución: ...
```

---

**Última actualización:** 2026-02-11  
**Versión del plan:** 1.0