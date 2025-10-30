# Simplificación: Dependency de Autenticación Unificada

## Problema identificado

Había duplicación innecesaria entre `get_current_user` y `get_current_user_webapp` que hacían básicamente lo mismo:

- **get_current_user_webapp**: Buscaba token en cookies + Authorization header, retornaba Optional[BusinessUser]
- **get_current_user**: Solo buscaba en Authorization header, retornaba BusinessUser (con excepción)

## Solución implementada

### ✅ Función unificada: `get_current_user`

```python
async def get_current_user(
    request: Request,
    db: Session = Depends(get_database),
    require_auth: bool = True
) -> Optional[BusinessUser]:
```

**Características:**
- **Fuentes de token unificadas**: Primero busca en cookies (webapp), luego en Authorization header (API)
- **Comportamiento configurable**: `require_auth=True` lanza HTTPException, `require_auth=False` retorna None
- **Compatible con ambos casos**: Webapp y API REST

### ✅ Aliases para compatibilidad

```python
# Para webapp - no lanza excepción si no autenticado
async def get_current_user_webapp(request, db) -> Optional[BusinessUser]:
    return await get_current_user(request, db, require_auth=False)

# Para webapp - lanza excepción si no autenticado  
async def require_webapp_auth(request, db) -> BusinessUser:
    return await get_current_user(request, db, require_auth=True)
```

## Beneficios de la simplificación

1. **Menos código duplicado**: Una sola lógica de autenticación
2. **Consistencia**: Mismo comportamiento en webapp y API
3. **Flexibilidad**: Parámetro `require_auth` controla el comportamiento
4. **Compatibilidad**: Los endpoints existentes siguen funcionando
5. **MVP simplificado**: Menos complejidad para mantener

## Compatibilidad preservada

- **Endpoints existentes**: No requieren cambios
- **BusinessAccessDep**: Sigue funcionando igual
- **Webapp y API**: Ambos flujos funcionan correctamente
- **Cookies y Bearer tokens**: Ambos métodos soportados

**Status**: ✅ SIMPLIFICADO - Una sola función de autenticación unificada