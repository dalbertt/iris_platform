# Despliegue Automático Nocturno (Cron + SSH Deploy Key)

## Contexto

Con usuarios reales usando el sistema, los reinicios manuales durante el día generan interrupciones. La solución es automatizar `make deploy` a las 3am hora de La Habana (cuando el tráfico es mínimo).

## Plan de implementación

### Paso 1 — Agregar `deploy-nocron` al Makefile

El `make deploy` actual termina con `docker compose logs -f`, que nunca sale. Un cron job quedaría bloqueado indefinidamente. Agregar una variante sin follow de logs:

```makefile
# Deploy silencioso para cron (sin logs -f al final)
deploy-cron:
	@echo "🔄 Pull de cambios desde GitHub..."
	git pull
	@echo "🛑 Deteniendo contenedores..."
	docker compose down
	@echo "🚀 Reconstruyendo y levantando contenedores..."
	docker compose up -d --build
	@sleep 3
	@echo "🔧 Ejecutando migraciones de Alembic..."
	docker compose exec -T app alembic upgrade head
	@echo "✅ Deploy completado: $$(date)"
```

### Paso 2 — SSH Deploy Key en el VPS

En lugar de usar la contraseña de tu cuenta GitHub, se genera una clave SSH dedicada solo a este repositorio:

```bash
# En el VPS, como el usuario que corre el proyecto
ssh-keygen -t ed25519 -f ~/.ssh/iris_deploy_key -N "" -C "iris-vps-deploy"
cat ~/.ssh/iris_deploy_key.pub  # Copiar esta clave
```

Luego en GitHub:
- Ir a `Settings` → `Deploy keys` → `Add deploy key`
- Pegar la clave pública
- Marcar **solo lectura** (no necesita escribir)

Configurar el cliente SSH del VPS para usar esa clave con GitHub:

```bash
# Agregar a ~/.ssh/config
Host github.com
    IdentityFile ~/.ssh/iris_deploy_key
    IdentitiesOnly yes
```

Verificar que funciona:
```bash
ssh -T git@github.com
git pull  # Debe funcionar sin contraseña
```

### Paso 3 — Cron job en el VPS

La Habana es UTC-4 en verano (CDT) y UTC-5 en invierno (CST). Para 3am hora de La Habana de forma conservadora, usar 8am UTC (cubre ambos horarios):

```bash
# Editar crontab del usuario
crontab -e

# Agregar esta línea:
0 8 * * * cd /ruta/del/proyecto && make deploy-cron >> /var/log/iris-autodeploy.log 2>&1
```

Reemplazar `/ruta/del/proyecto` con la ruta real (verificar con `pwd` en el VPS estando en el directorio del proyecto).

### Verificación

Después de configurar, verificar que el cron está activo:
```bash
crontab -l  # Listar crons del usuario
tail -f /var/log/iris-autodeploy.log  # Ver log del último deploy
```

## Notas

- Si un deploy falla a las 3am, el log en `/var/log/iris-autodeploy.log` tiene el detalle. Revisar a primera hora de la mañana.
- Si no hay cambios en el repo (`git pull` no descarga nada), `docker compose up -d --build` igual rehace los contenedores. Para optimizar a futuro se puede agregar una verificación de si hubo cambios antes de hacer down/up.
- La Deploy Key es de **solo lectura** — si alguien accede al VPS no puede hacer push al repositorio con esa clave.
