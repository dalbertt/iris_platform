# Metodos de Costeo para Inventario Basico

**Fecha**: 27 mayo 2026  
**Contexto**: Documento explicativo para conversar con clientes sobre dos formas simples de calcular la rentabilidad de productos dentro de Iris Platform: promedio movil y ultimo costo.

---

## Objetivo de este documento

Este documento no busca entrar en tecnicismos contables.

Su objetivo es explicar, de forma clara y practica, dos maneras de calcular el costo de los productos vendidos cuando el precio de compra cambia con el tiempo:

- **Promedio movil**
- **Ultimo costo**

Esto es importante porque en el mercado cubano los costos pueden variar con mucha frecuencia, especialmente por la subida del dolar, y eso afecta directamente la percepcion de ganancia del negocio.

---

## Problema que queremos resolver

Un negocio compra hoy un producto a un costo. Dentro de unas semanas vuelve a comprar el mismo producto, pero a un costo diferente.

La pregunta es:

**Cuando se vende una unidad, que costo debemos usar para calcular la ganancia?**

Segun la respuesta, la rentabilidad mostrada por el sistema puede cambiar.

---

## Metodo 1: Promedio movil

El promedio movil mezcla los costos de las compras anteriores con los de las compras nuevas y obtiene un costo promedio actualizado.

Ese promedio se usa como referencia para calcular la rentabilidad de las ventas futuras.

### Idea simple

Si antes comprabas mas barato y ahora compras mas caro, el costo promedio sube poco a poco, no de golpe.

### Ejemplo simple

Tienes 10 unidades a costo promedio 5.

Compras 10 mas a costo 7.

Nuevo promedio:

`(10 x 5 + 10 x 7) / 20 = 6`

Ahora vendes 3 unidades a precio 10.

Esa venta usa:

- `unit_cost = 6`
- `unit_price = 10`

Entonces:

- Revenue de la venta: `3 x 10 = 30`
- Costo de la venta: `3 x 6 = 18`
- Ganancia bruta: `30 - 18 = 12`

### Que ventaja tiene

- Es estable.
- No cambia de forma brusca por una sola compra cara.
- Refleja mejor la realidad de reposiciones sucesivas.
- Es facil de explicar al cliente: el sistema usa un costo promedio actualizado.

### Que limitacion tiene

- No refleja exactamente el costo del ultimo lote comprado.
- En un contexto de inflacion fuerte, puede quedarse un poco por detras del costo mas reciente.

---

## Metodo 2: Ultimo costo

El metodo de ultimo costo toma como referencia el costo mas reciente registrado para ese producto.

Cada venta nueva se analiza usando ese ultimo costo.

### Idea simple

Si la compra mas reciente fue mas cara, el sistema asume que ese es el costo que debe usarse para calcular la rentabilidad actual.

### Ejemplo simple

Tienes 10 unidades compradas a costo 5.

Despues compras 10 mas a costo 7.

Con ultimo costo, el sistema toma como referencia el valor mas reciente: `7`.

Si luego vendes 3 unidades a precio 10:

- Revenue de la venta: `3 x 10 = 30`
- Costo de la venta: `3 x 7 = 21`
- Ganancia bruta: `30 - 21 = 9`

### Que ventaja tiene

- Se acerca mas al costo de reposicion actual.
- En mercados inflacionarios puede dar una lectura mas conservadora de la ganancia.
- Puede ayudar al negocio a no sobreestimar su margen cuando reponer mercancia es cada vez mas caro.

### Que limitacion tiene

- Puede cambiar la rentabilidad de forma brusca por una sola compra reciente.
- Si la ultima compra fue pequena pero cara, puede afectar mucho la ganancia mostrada.
- A algunos negocios les puede parecer inestable o dificil de entender.

---

## Comparacion rapida

### Promedio movil

- Suaviza los cambios de costo.
- Es mas estable para el dia a dia.
- Suele ser mejor para paneles operativos y negocios pequenos.

### Ultimo costo

- Reacciona rapido al costo mas reciente.
- Protege mas frente a inflacion fuerte.
- Puede hacer que la rentabilidad suba o baje de manera mas brusca.

---

## Ejemplo comparativo directo

Supongamos este caso:

1. Compra inicial: 10 unidades a costo 5.
2. Nueva compra: 10 unidades a costo 7.
3. Venta: 8 unidades a precio 10.

### Si usamos promedio movil

Costo promedio nuevo:

`(10 x 5 + 10 x 7) / 20 = 6`

Entonces:

- Revenue: `8 x 10 = 80`
- Costo: `8 x 6 = 48`
- Ganancia bruta: `80 - 48 = 32`

### Si usamos ultimo costo

El costo usado es `7`.

Entonces:

- Revenue: `8 x 10 = 80`
- Costo: `8 x 7 = 56`
- Ganancia bruta: `80 - 56 = 24`

### Que muestra este ejemplo

Los dos metodos son validos como forma de analisis, pero no entregan la misma lectura.

- **Promedio movil** da una vision mas estable.
- **Ultimo costo** da una vision mas conservadora frente a inflacion.

---

## Que metodo parece mas adecuado para Iris hoy

Tomando en cuenta el tipo de cliente actual de Iris Platform, especialmente salones de belleza y negocios pequenos que no estan listos para un ERP completo, el metodo que parece mas equilibrado hoy es **promedio movil**.

### Por que

- Es mas facil de entender para clientes no tecnicos.
- Evita cambios bruscos en la rentabilidad por una sola compra reciente.
- Encaja mejor con una solucion de inventario y finanzas basicas.
- Sigue reflejando el aumento progresivo de costos en un mercado inflacionario.

Esto no significa que el ultimo costo sea incorrecto.

De hecho, en algunos contextos de auditoria o de control interno puede ser util para tener una lectura mas conservadora.

Pero como comportamiento general de la plataforma para clientes pequenos, el promedio movil parece mas estable, mas entendible y mas facil de sostener como producto.

---

## Como explicarselo al cliente

Una forma simple de comunicarlo seria esta:

> El sistema no intenta reemplazar un ERP ni una contabilidad formal.
> Lo que busca es dar una vision util y clara del negocio.
> Para calcular la rentabilidad de productos, la opcion de promedio movil ayuda a reflejar mejor los cambios de costo sin producir saltos bruscos en los reportes.

Y si se quiere explicar el ultimo costo:

> El ultimo costo toma como referencia el precio de compra mas reciente.
> Eso puede ayudar en contextos de inflacion, pero tambien puede hacer que la ganancia mostrada cambie con mas brusquedad.

---

## Conclusion

Ambos metodos tienen sentido, pero responden a necesidades distintas.

- **Promedio movil**: mejor para estabilidad, claridad y operacion diaria.
- **Ultimo costo**: mejor para una vision mas conservadora del costo de reposicion.

Para el momento actual de Iris Platform, y considerando el perfil de clientes objetivo, **promedio movil** parece la opcion mas adecuada como comportamiento general del sistema.

---

## Nota final

Este documento busca facilitar una conversacion de producto con clientes actuales.

No sustituye el criterio de una contadora o asesor financiero del negocio, especialmente si el cliente necesita reportes contables formales o auditorias con reglas especificas.