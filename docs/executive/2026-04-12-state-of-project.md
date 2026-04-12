# Estado del Proyecto — 12 de abril de 2026

## Hito: Validación orgánica de uso real

### Lo que pasó

El 11 de abril, gracias al sistema de notificaciones recién desplegado en producción, se descubrió que el segundo negocio cliente (que no estaba siendo monitoreado activamente) **ha estado generando citas reales a través del asistente durante todo el mes de abril**.

Se identificaron **6 citas agendadas** para los días 1, 2, 7, 10, 24 y 27 de abril. Ese mismo día (12 de abril) se agendó una **7ª cita para el 13 de abril**, que fue confirmada por la dueña del negocio el mismo día. Esto ocurrió sin intervención, seguimiento ni soporte del equipo — los clientes finales encontraron el asistente y lo usaron por cuenta propia.

El descubrimiento fue accidental: al activar notificaciones para el Platform Admin con fines de prueba, apareció una notificación de cita real con un nombre desconocido que redirigió al segundo negocio.

### Por qué es significativo

1. **Adopción orgánica confirmada**: Usuarios finales están agendando citas sin que nadie les enseñe a usar el sistema. El flujo conversacional es lo suficientemente intuitivo.
2. **El producto funciona en producción**: 6 citas en un mes con poca clientela (el negocio reporta menor volumen por cortes energéticos en el país) demuestra que el sistema es funcional y confiable.
3. **Las notificaciones ya entregaron valor**: La primera funcionalidad que el cliente pidió (notificación de nuevas citas) fue exactamente la que reveló esta información. Esto valida que escuchar al cliente y priorizar sus pedidos funciona.
4. **Punto ciego operativo detectado**: Sin notificaciones ni un panel de visibilidad cross-business, es imposible para el Platform Admin saber qué está pasando en los negocios clientes. Esto debe resolverse.

### Contexto del negocio cliente

La dueña reportó que su negocio ha tenido menos clientes de lo habitual debido a la crisis energética nacional. A pesar de este factor externo negativo, los clientes que sí acuden están adoptando el asistente. Esto sugiere que con volumen normal de clientes, el uso sería significativamente mayor.

### Estado de los clientes

| Cliente | Estado | Actividad |
|---------|--------|-----------|
| Negocio 1 (piloto original) | Activo, configurado | Bajo uso del asistente por parte de clientes finales; la dueña usa la plataforma como gestión |
| Negocio 2 | Activo, configurado | **6 citas en abril** — adopción orgánica confirmada |
| Negocio 3 | En configuración | Próximo a iniciar |
| Negocio 4 | En configuración | Próximo a iniciar |

### Implicaciones para la estrategia

- La estrategia de **"dueño como usuario principal"** (definida el 6/4/2026) sigue siendo correcta, pero ahora hay evidencia de que el canal directo cliente→asistente también funciona cuando el negocio difunde el link.
- El sistema de **notificaciones** pasa de "nice to have" a **infraestructura crítica** — es lo que conecta al dueño con la actividad real de su negocio en la plataforma.
- La prioridad de **visibilidad operativa** (dashboard del Platform Admin, historial de chats) sube en importancia. No se puede operar una plataforma multi-tenant a ciegas.

### Decisiones pendientes

1. ¿Se aceleran las funcionalidades pedidas por los clientes (cancelación/reprogramación de citas vía asistente) dado que ya hay uso real?
2. ¿Se implementa un dashboard mínimo de Platform Admin para ver actividad cross-business?
3. ¿Se prioriza el onboarding de los negocios 3 y 4 para aumentar la base de datos de uso antes de cobrar?

### Próximos pasos

1. Implementar mensaje post-agendamiento configurable para informar al cliente que la cita está pendiente de confirmación y proporcionar detalles de pago.
2. Personalizar modal para solicitar permiso de notificaciones a los clientes finales, explicando el valor de recibir actualizaciones sobre sus citas.
3. Desarrollar dashboard mínimo para Platform Admin con métricas clave (número de citas, negocios activos, etc.) y acceso a historial de chats.
4. OG meta tags y preview de Whatsapp para mejorar difusión del asistente por parte de los negocios.
