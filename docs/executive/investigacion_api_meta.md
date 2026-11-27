Voy a revisar la documentación oficial de Meta y fuentes recientes sobre coexistencia de número, requisitos de la Cloud API, plantillas, ventana de 24 h y precios.

Lo que buscas tiene respuesta clara, y es mejor de lo que has escuchado. Lo de "no puede ser un número que use una persona" era cierto hasta hace poco, pero hoy hay una salida.

## 1. ¿Puede el salón conservar su número?

Depende de **qué app de WhatsApp use hoy**:

| Situación del salón | Qué pasa |
|---|---|
| **WhatsApp Business app** (la verde con "B") | Puede conservar el número. La función se llama *coexistencia*: el mismo número funciona a la vez en la app Business y en la Cloud API. Los chats que escriba el equipo desde el celular siguen funcionando. |
| **WhatsApp normal (personal)** | La coexistencia no aplica a un número de la app personal; un número en uso en WhatsApp no se puede registrar en la API hasta borrarlo ahí. Si lo migran a la API por la vía clásica, el historial de chats no se transfiere. |
| **Número nuevo** | No puede estar registrado en ningún WhatsApp y debe poder recibir llamadas para la verificación. Es la opción más limpia técnicamente y la peor para el salón, porque cambia el número que ya conocen sus clientas. |

Detalles de la coexistencia que debes conocer:
- **Disponible en Uruguay**: una tabla de un proveedor lista a Uruguay con soporte completo, y la elegibilidad se confirma número por número durante el alta.
- **Requisitos del lado del salón**: versión 2.24.17 o superior de la app Business y vincular la cuenta a una página de Facebook.
- **Historial**: se sincronizan hasta seis meses de chats uno a uno.
- **Lo que no pasa por la API**: grupos, llamadas y varias funciones exclusivas de la app no aparecen en la bandeja de la API.
- **Es de una sola vía**: va de la app Business a la API, no al revés.
- **Cómo se activa**: solo lo puede ofrecer un Solution Partner o Tech Provider mediante Embedded Signup. Esto es lo que más te afecta como desarrollador (ver punto 3).

## 2. Costos reales (cambiaron el 1 de octubre)

Muchos tutoriales viejos dicen que responder dentro de la ventana de 24 h es gratis. Ya no lo es:
- Desde el 1 de octubre de 2026, las respuestas dentro de la ventana de 24 h se cobran a tarifa utility después de 1.000 mensajes gratis por número cada mes. Y las respuestas de un agente de IA de terceros entran en ese cobro.
- Uruguay está en el grupo "Resto de Latinoamérica": USD 0,0113 por respuesta de servicio y USD 0,074 por plantilla de marketing. Otra fuente lista marketing en USD 0,0851, así que verifica la tarifa vigente en la tarjeta oficial de Meta.
- Los mensajes que envía el negocio con plantillas, como un recordatorio de cita, necesitan una plantilla aprobada. Un recordatorio es utility, no marketing.
- Los mensajes que escribe una persona desde la app Business siguen siendo gratis bajo coexistencia.

Aritmética ilustrativa (volúmenes inventados, cámbialos por los reales de las conversaciones): 1.600 respuestas del bot al mes menos las 1.000 gratis son 600 × 0,0113 ≈ USD 6,8, más 150 recordatorios × 0,0113 ≈ USD 1,7. Son unos **USD 8–9 al mes** de costo Meta. Es poco, pero tu cuota mensual tiene que cubrirlo con margen, y conviene decidir si lo pasas aparte o lo incluyes.

## 3. Lo que necesitas tú para construir esto

**Para el prototipo/demo (hoy mismo):**
- El número de prueba gratuito de Meta permite mensajes gratis a hasta 5 destinatarios verificados. Eso alcanza para una demo: agregas el número del dueño del salón como destinatario y chatea en vivo con el bot durante la reunión. Es más persuasivo que un video.

**Para operar con salones reales hay dos caminos:**
- **A. Usar un BSP** (Twilio, 360dialog, etc.): ellos ya son Tech Provider y te dan el Embedded Signup y la coexistencia. Menos fricción inicial; pagas fees de plataforma que no pude averiguar (pide cotizaciones).
- **B. Ser tú mismo Tech Provider**: hace falta verificar tu negocio y pasar App Review, que además incluye dos videos de demostración. La verificación de negocio suele tardar de 2 a 5 días hábiles. Por defecto puedes dar de alta 10 clientes nuevos por semana, y 200 si completas todas las verificaciones. Sin intermediario, pero con más trabajo previo.

El cuello de botella aquí es que la verificación de negocio pide documentación legal. **No sé si un desarrollador individual con cédula en trámite puede pasarla**; verifícalo antes de apostar por el camino B, y hazlo junto con la consulta legal pendiente por el NDA.

## 4. Límites que afectan lo que prometes

- **Plantillas y mensajes de salida**: una cuenta nueva puede iniciar conversaciones con 250 clientes únicos por 24 h, y las respuestas dentro de una ventana abierta no cuentan para ese límite. Para un salón que responde, 250 sobra.
- **Sin verificación de negocio** del salón: se puede operar con 250 clientes por 24 h, 250 plantillas y 2 números. Pero un proveedor reporta que tras 30 días sin verificar se deja de poder enviar; las fuentes se contradicen, así que confírmalo.
- **Política de IA de Meta**: los bots de IA para tareas de negocio, como atención o agendamiento de citas, siguen permitidos; lo prohibido son los chatbots de propósito general. Prohíben los envoltorios de un LLM que aceptan entrada sin restricciones. Iris encaja, pero **tu bot debe negarse a hablar de temas ajenos al salón**. Además, Meta se reserva la definición de qué es propósito general, así que es un riesgo de plataforma que debes asumir.

## 5. Qué significa esto para tu oferta

- **Pregunta de calificación obligatoria** en la primera conversación: *"¿Qué WhatsApp usan, el normal o el verde con B? ¿Es un número que usa una persona del equipo?"*. Si es Business, tu promesa es "tu mismo número, tu mismo celular, tú sigues respondiendo cuando quieras". Eso baja mucho el esfuerzo en la Ecuación de Valor.
- Si usan el WhatsApp normal, tienes que **convertirlos a Business primero** (no encontré fuente confirmada de cómo se migra sin perder chats; es conocimiento general mío, verifícalo).
- **Promete lo que sí hay**: responder, agendar, recordatorios. No prometas grupos, llamadas ni promociones masivas (el marketing cuesta unas 6–7 veces más por mensaje que el utility).
- **Diseño que debes resolver**: cuando una persona del salón responde desde la app, el bot debe callarse en ese chat. No verifiqué cómo llega ese evento desde la API; búscalo en la documentación de Meta.

Fuentes técnicas oficiales conviene que revises tú, porque casi todo lo anterior viene de proveedores: la página de Meta [Onboard WhatsApp Business app users](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users/) y su tarjeta de tarifas.

**Pregunta de diagnóstico:** ¿vas a averiguar esto con los salones o con Meta? Casi todo lo que queda abierto (¿qué WhatsApp usan?, ¿tienen RUT?, ¿cuántos mensajes reciben?) lo responde una conversación de 10 minutos con un dueño, no una hora más de documentación.

Sources:
- [WhatsApp Coexistence – 360dialog](https://docs.360dialog.com/partner/onboarding/whatsapp-coexistence)
- [WhatsApp Coexistence – Visito](https://www.visitoai.com/blog/whatsapp-business-coexistence)
- [WhatsApp Coexistence – UnifiedSend](https://blog.unifiedsend.com/whatsapp-coexistence-business-app-cloud-api/)
- [WhatsApp Business App vs API vs Coexistence – Broadnet](https://www.broadnet.me/blog/whatsapp-business-app-vs-api-coexistence-2026)
- [Coexistence – ATMET](https://atmet.app/en/blog/whatsapp-coexistence)
- [Coexistence support by country – Chakra](https://chakrahq.com/product/whatsapp/tools/whatsapp-coexistence-support/)
- [Coexistence FAQ – Woztell](https://support.woztell.com/portal/en/kb/articles/co-existance-faq)
- [Onboard WhatsApp Business app users – Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users/)
- [Migrate to Cloud API – HighLevel](https://help.gohighlevel.com/support/solutions/articles/155000007590-how-to-migrate-your-existing-whatsapp-account-to-whatsapp-cloud-api)
- [Connect with WhatsApp Cloud API – Rapidbott](https://docs.rapidbott.com/help-center/platform/whatsapp-channel/connect-with-whatsapp-cloud-api)
- [WhatsApp API pricing – Volga](https://www.volga-ai.com/en/guides/whatsapp-business-api-pricing-2026)
- [WhatsApp API pricing in Latin America – Contactship](https://contactship.ai/en/blog/whatsapp-business-api-pricing-latin-america-2026)
- [WhatsApp pricing guide – Manychat](https://help.manychat.com/hc/en-us/articles/14281380243740-WhatsApp-pricing-guide)
- [WhatsApp pricing worldwide – Sleekflow](https://sleekflow.io/blog/whatsapp-business-price)
- [Pricing 2026 – Getkanal](https://getkanal.com/blog/whatsapp-business-pricing-guide)
- [Cloud API limits – DEV Community](https://dev.to/dainik_times_363e0b9e9b18/whatsapp-cloud-api-the-limits-and-error-codes-nobody-documents-5g4g)
- [WhatsApp API limits – Conferbot](https://www.conferbot.com/limits/whatsapp)
- [WhatsApp API without verification – Blueticks](https://blueticks.co/blog/whatsapp-api-without-meta-verification)
- [Zoho Desk WhatsApp integration](https://help.zoho.com/portal/en/kb/desk/support-channels/instant-messaging/articles/integrating-whatsapp-with-zoho-desk)
- [Tech Provider integration – Infobip](https://www.infobip.com/docs/whatsapp/tech-provider-program/setup-and-integration)
- [Onboard businesses – Infobip](https://www.infobip.com/docs/whatsapp/tech-provider-program/business-onboarding)
- [Become a Meta Tech Provider – 360dialog](https://docs.360dialog.com/partner/get-started/tech-provider-program/become-a-meta-tech-provider)
- [Become a Tech Provider – Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers)
- [WhatsApp 2026 AI policy – Alibaba Cloud](https://www.alibabacloud.com/help/en/chatapp/use-cases/whatsapp-ai-policy-2026-guide)
- [WhatsApp AI chatbot ban – Galantis](https://whatsapp.galantis.com/blog/whatsapp-ai-chatbot-ban-2026)
- [Meta will ban rival AI chatbots – TechRadar](https://techradar.com/ai-platforms-assistants/meta-will-ban-rival-ai-chatbots-from-whatsapp)