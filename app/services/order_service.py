"""
@deprecated
Este archivo es Legacy del sistema de productos/ordenes
El sistema actual se enfoca en SERVICIOS y CITAS
Ver: app/services/appointment_service.py
Mantenido solo para referencia histórica.
"""

# import logging
# import re
# import json
# from typing import Dict, List, Optional, Tuple
# from sqlalchemy.orm import Session
# from ..models.order import Order, OrderStatus
# from ..models.business import Business
# from ..models.product import Product
# from .rag_service import rag_service

# _logger = logging.getLogger(__name__)

# class OrderDetectionService:
#     """Servicio para detectar intenciones de compra y gestionar órdenes"""
    
#     # Palabras que confirman una orden
#     CONFIRMATION_KEYWORDS = [
#         "sí", "si", "confirmo", "está bien", "perfecto", "de acuerdo", 
#         "correcto", "exacto", "procedemos", "finalizar"
#     ]
    
#     @staticmethod
#     async def extract_order_details(message: str, business_id: int, conversation_context: List[Dict]) -> Optional[Dict]:
#         """Extrae detalles de la orden usando GPT para análisis preciso"""
        
#         # Importar aquí para evitar dependencias circulares
#         from .rag_service import rag_service
        
#         if not rag_service.llm:
#             _logger.info("No hay LLM disponible para extraer detalles de orden")
#             return None
        
#         try:
#             # Obtener productos disponibles del negocio
#             vector_store = rag_service.get_vector_store(business_id)
#             if not vector_store:
#                 return None
            
#             # Usar todo el contexto disponible si no hay mensaje específico
#             if not message.strip():
#                 # Modo: extraer del contexto completo
#                 recent_messages = conversation_context[-10:]  # Más mensajes para mejor contexto
#                 full_context = " ".join([msg.get("content", "") for msg in recent_messages])
#                 search_query = full_context
#                 context_mode = True
#             else:
#                 # Modo: mensaje específico + contexto
#                 recent_messages = conversation_context[-6:]
#                 full_context = " ".join([msg.get("content", "") for msg in recent_messages])
#                 search_query = f"{full_context} {message}"
#                 context_mode = False

#             available_products = await rag_service.retrieve_for_order_extraction(search_query, business_id, k=20)
            
#             if not available_products:
#                 return None
            
#             # Formatear productos disponibles para el prompt
#             products_catalog = ""
#             for i, doc in enumerate(available_products, 1):
#                 product_name = doc.metadata.get("name", "N/A")
#                 product_price = doc.metadata.get("price", 0)
#                 product_id = doc.metadata.get("product_id", "N/A")
                
#                 # Información básica del producto
#                 product_info = f"{i}. ID: {product_id} | Nombre: {product_name} | Precio base: ${product_price}"
                
#                 # Agregar información detallada de variantes si existen
#                 has_variants = doc.metadata.get("has_variants", False)
#                 if has_variants:
#                     variant_count = doc.metadata.get("variant_count", 0)
#                     product_info += f"\n   Tiene {variant_count} variantes disponibles:"
                    
#                     # Extraer información detallada de variantes del contenido del documento
#                     content = doc.page_content
#                     if "Variantes disponibles:" in content:
#                         lines = content.split('\n')
#                         capturing_variants = False
                        
#                         for line in lines:
#                             if "Variantes disponibles:" in line:
#                                 capturing_variants = True
#                                 continue
#                             elif capturing_variants and line.strip().startswith("Variante"):
#                                 # Parsear cada línea de variante para extraer precio específico
#                                 variant_line = line.strip()
#                                 product_info += f"\n     {variant_line}"
#                             elif capturing_variants and line.strip() and not line.strip().startswith(" "):
#                                 # Terminó la sección de variantes
#                                 break
            
#                 products_catalog += product_info + "\n\n"

#             # Formatear contexto de conversación
#             conversation_text = ""
#             for msg in recent_messages:
#                 role = "Cliente" if msg.get("role") == "user" else "Asistente"
#                 conversation_text += f"{role}: {msg.get('content', '')}\n"
            
#             # Adaptar prompt según el modo
#             if context_mode:
#                 extraction_prompt = f"""Eres un asistente experto en procesar pedidos de clientes. El cliente ha solicitado realizar un pedido basado en la conversación previa. Tu tarea es extraer los productos específicos y cantidades que se mencionaron en el contexto de la conversación.

# CATÁLOGO DE PRODUCTOS DISPONIBLES:
# {products_catalog}

# CONTEXTO COMPLETO DE LA CONVERSACIÓN:
# {conversation_text}

# INSTRUCCIONES:
# 1. Analiza TODA la conversación para identificar productos que el cliente mostró interés o consultó
# 2. Si el cliente mencionó cantidades específicas, úsalas; si no, usa 1 como cantidad por defecto
# 3. SOLO usa productos que existan en el catálogo proporcionado
# 4. Si el cliente preguntó por productos pero no confirmó interés de compra, NO los incluyas
# 5. Busca indicios de interés real como: "me gusta", "me interesa", "quiero", "necesito", etc.
# 6. Extrae información adicional del cliente como nombre, dirección de entrega y número de teléfono si se mencionó

# FORMATO DE RESPUESTA REQUERIDO (JSON válido):
# {{
#     "products_found": true/false,
#     "items": [
#         {{
#             "product_id": "ID_del_producto",
#             "name": "Nombre_exacto_del_producto",
#             "price": precio_especifico_de_la_variante_o_producto_base,
#             "variant_info": "informacion_de_la_variante_si_aplica",
#             "quantity": cantidad_numérica,
#             "subtotal": precio_total_calculado
#         }}
#     ],
#     "reasoning": "Explicación detallada de por qué estos productos fueron seleccionados basado en la conversación. Información adicional sobre el cliente: Nombre - , Dirección - , Teléfono - ",
#     "delivery_address": "dirección_si_se_mencionó",
#     "contact_phone": "teléfono_si_se_mencionó",
#     "customer_name": "nombre_si_se_mencionó",
#     "total_amount": suma_total_de_todos_los_subtotales
# }}

# INSTRUCCIONES ADICIONALES PARA VARIANTES:
# - Si el cliente menciona características específicas (talla, color, etc.), selecciona la variante que coincida
# - Usa el precio exacto de la variante seleccionada, NO el precio base del producto
# - Si no se especifica variante pero el producto tiene variantes, usa la primera variante disponible
# - Incluye en "variant_info" los atributos de la variante seleccionada (ej: "Talla: M, Color: Rojo")

# IMPORTANTE: Solo incluye productos donde haya clara evidencia de interés de compra en la conversación. Si no hay evidencia clara, devuelve products_found: false."""

#             else:
#                 extraction_prompt = f"""Eres un asistente experto en procesar pedidos de clientes. El cliente YA HA CONFIRMADO que quiere hacer un pedido. Tu tarea es extraer los productos específicos y cantidades que menciona.

# CATÁLOGO DE PRODUCTOS DISPONIBLES:
# {products_catalog}

# CONTEXTO DE LA CONVERSACIÓN:
# {conversation_text}

# MENSAJE DEL CLIENTE CON SU PEDIDO: "{message}"

# INSTRUCCIONES:
# 1. Extrae TODOS los productos que el cliente menciona en su mensaje
# 2. Si el cliente no especifica cantidad, usa 1 como cantidad por defecto
# 3. Si hay ambigüedad en las cantidades, distribúyelas de manera lógica
# 4. SOLO usa productos que existan en el catálogo proporcionado
# 5. Si mencionan un producto que no existe, NO lo incluyas en la lista
# 6. Extrae el resto de la información relevante del cliente como su nombre, dirección de entrega y número de teléfono.

# FORMATO DE RESPUESTA REQUERIDO (JSON válido):
# {{
#     "products_found": true/false,
#     "items": [
#         {{
#             "product_id": "ID_del_producto",
#             "name": "Nombre_exacto_del_producto",
#             "price": precio_numérico,
#             "quantity": cantidad_numérica,
#             "subtotal": precio_total_calculado
#         }}
#     ],
#     "reasoning": "Explicación breve de los productos identificados. Información adicional sobre el cliente: Nombre - , Dirección - , Teléfono - ",
#     "delivery_address": "dirección_si_se_mencionó",
#     "contact_phone": "teléfono_si_se_mencionó", 
#     "customer_name": "nombre_si_se_mencionó",
#     "total_amount": suma_total_de_todos_los_subtotales
# }}

# IMPORTANTE: Responde ÚNICAMENTE con el JSON válido, sin texto adicional."""

#             # Procesar con GPT
#             response = rag_service.llm.invoke(extraction_prompt)
#             result_text = response.content.strip()
            
#             # Limpiar respuesta si viene con markdown
#             if result_text.startswith("```json"):
#                 result_text = result_text.replace("```json", "").replace("```", "").strip()
#             elif result_text.startswith("```"):
#                 result_text = result_text.replace("```", "").strip()
            
#             # Parsear JSON
#             try:
#                 order_data = json.loads(result_text)
#             except json.JSONDecodeError as e:
#                 _logger.error(f"Error parsing JSON from GPT response: {e}")
#                 _logger.error(f"Raw response: {result_text}")
#                 return None
            
#             # Validar estructura de respuesta
#             if not isinstance(order_data, dict) or not order_data.get("products_found", False):
#                 return None
            
#             items = order_data.get("items", [])
#             if not items:
#                 return None
            
#             # Validar que todos los productos existan y tengan datos válidos
#             validated_items = []
#             for item in items:
#                 if (item.get("product_id") and 
#                     item.get("name") and 
#                     isinstance(item.get("price"), (int, float)) and
#                     isinstance(item.get("quantity"), int) and
#                     item.get("quantity") > 0):
                    
#                     # Recalcular subtotal para seguridad
#                     item["subtotal"] = float(item["price"]) * int(item["quantity"])
#                     validated_items.append(item)
            
#             if not validated_items:
#                 return None
            
#             # Construir respuesta final
#             final_order_details = {
#                 "items": validated_items,
#                 "customer_message": message if message else "Pedido basado en conversación previa",
#                 "context_used": full_context,
#                 "reasoning": order_data.get("reasoning", ""),
#                 "delivery_address": order_data.get("delivery_address", ""),
#                 "contact_phone": order_data.get("contact_phone", ""),
#                 "customer_name": order_data.get("customer_name", ""),
#                 "total_amount": sum(item["subtotal"] for item in validated_items)
#             }
            
#             _logger.info(f"Orden extraída exitosamente: {len(validated_items)} items, total: ${final_order_details['total_amount']}")
#             return final_order_details
            
#         except Exception as e:
#             _logger.error(f"Error extrayendo detalles de orden con GPT: {e}")
#             return None
    
#     @staticmethod
#     async def create_pending_order(db: Session, business_id: int, customer_chat_id: str, 
#                                  customer_info: Dict, order_details: Dict) -> Optional[Order]:
#         """Crea una orden pendiente"""
#         try:
#             total_amount = sum(item["subtotal"] for item in order_details["items"])
            
#             order = Order(
#                 business_id=business_id,
#                 customer_chat_id=str(customer_chat_id),
#                 customer_name=customer_info.get("first_name", ""),
#                 customer_username=customer_info.get("username", ""),
#                 order_items=order_details["items"],
#                 total_amount=total_amount,
#                 notes=order_details.get("reasoning", ""),
#                 delivery_address=order_details.get("delivery_address", ""),
#                 contact_phone=order_details.get("contact_phone", ""),
#                 status=OrderStatus.PENDING.value
#             )
            
#             db.add(order)
#             db.commit()
#             db.refresh(order)
            
#             _logger.info(f"Orden creada: {order.id} para negocio {business_id}")
#             return order
            
#         except Exception as e:
#             _logger.info(f"Error creando orden: {e}")
#             db.rollback()
#             return None
    
#     @staticmethod
#     def format_order_summary(order: Order) -> str:
#         """Formatea un resumen de la orden para el cliente"""
#         items_text = ""
#         for item in order.order_items:
#             items_text += f"• {item['quantity']}X {item['name']} - ${item['subtotal']:.2f}\n"

#         address_info = f"\n🏠 Dirección: {order.delivery_address}" if order.delivery_address else ""
#         phone_info = f"\n📱 Teléfono: {order.contact_phone}" if order.contact_phone else ""

#         return f"""
# 📋 **He preparado tu pedido basado en nuestra conversación:**

# {items_text}
# 💰 **Total: ${order.total_amount:.2f}**{address_info}{phone_info}

# 🗒️ Notas: {order.notes or 'Sin notas'}

# 🔽 **Usa los botones de abajo para confirmar o cancelar tu pedido**

# 💡 *Si falta algún producto o información, cancela este pedido, dime lo que falta y lo tendré en cuenta.*
#         """.strip()
    
#     @staticmethod
#     def create_order_confirmation_buttons(order_id: int):
#         """Crea botones inline para confirmar o cancelar un pedido"""
#         return {
#             "inline_keyboard": [
#                 [
#                     {
#                         "text": "✅ Confirmar Pedido",
#                         "callback_data": f"/confirmar_pedido:{order_id}"
#                     },
#                     {
#                         "text": "❌ Cancelar Pedido", 
#                         "callback_data": f"/cancelar_pedido:{order_id}"
#                     }
#                 ]
#             ]
#         }
    
#     @staticmethod
#     def format_order_for_manager(order: Order, business: Business) -> str:
#         """Formatea la orden para notificar al manager"""
#         items_text = ""
#         for item in order.order_items:
#             items_text += f"• {item['name']} x{item['quantity']} - ${item['subtotal']:.2f}\n"
        
#         customer_info = f"👤 Cliente: {order.customer_name}"
#         if order.customer_username:
#             customer_info += f" (@{order.customer_username})"
#         customer_info += f"\n💬 Chat ID: {order.customer_chat_id}"
#         customer_info += f"\n🏠 Dirección: {order.delivery_address or ''}"
#         customer_info += f"\n📱 Teléfono: {order.contact_phone or ''}"

#         return f"""
# 🛒 **NUEVO PEDIDO - {business.name}**
# 📋 Orden #{order.id}

# {customer_info}

# **Productos:**
# {items_text}

# 💰 **Total: ${order.total_amount:.2f}**

# 📝 Notas: {order.notes or 'Sin notas'}

# ⏰ Fecha: {order.created_at.strftime('%d/%m/%Y %H:%M')}
#         """.strip()

# # Instancia global del servicio
# order_service = OrderDetectionService()