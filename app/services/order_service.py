import logging
import re
import json
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from ..models.order import Order, OrderStatus
from ..models.business import Business
from ..models.product import Product
from .rag_service import rag_service

_logger = logging.getLogger(__name__)

class OrderDetectionService:
    """Servicio para detectar intenciones de compra y gestionar órdenes"""
    
    # Palabras clave que indican intención de compra
    # PURCHASE_KEYWORDS = [
    #     "quiero comprar", "me llevo", "lo compro", "hacer pedido", 
    #     "encargar", "solicitar", "pedir", "ordenar", "llevar",
    #     "confirmar pedido", "finalizar compra", "proceder con la compra",
    #     "está bien", "perfecto", "de acuerdo", "sí, lo quiero",
    #     "cuánto cuesta todo", "total", "precio final"
    # ]
    
    # Palabras que confirman una orden
    CONFIRMATION_KEYWORDS = [
        "sí", "si", "confirmo", "está bien", "perfecto", "de acuerdo", 
        "correcto", "exacto", "procedemos", "finalizar"
    ]
    
    # @staticmethod
    # async def detect_purchase_intent(message: str, conversation_context: List[Dict]) -> bool:
    #     """Detecta si el mensaje contiene intención de compra"""
    #     message_lower = message.lower()
        
    #     # Verificar palabras clave directas
    #     for keyword in OrderDetectionService.PURCHASE_KEYWORDS:
    #         if keyword in message_lower:
    #             return True
        
    #     # Verificar patrones con cantidades
    #     quantity_patterns = [
    #         r'\d+\s+(unidades?|piezas?|kilos?|gramos?)',
    #         r'(uno|dos|tres|cuatro|cinco|\d+)\s+de',
    #         r'me\s+(das?|vendes?)\s+\d+'
    #     ]
        
    #     for pattern in quantity_patterns:
    #         if re.search(pattern, message_lower):
    #             return True
        
    #     return False
    
    @staticmethod
    async def extract_order_details(message: str, business_id: int, conversation_context: List[Dict]) -> Optional[Dict]:
        """Extrae detalles de la orden usando GPT para análisis preciso"""
        
        # Importar aquí para evitar dependencias circulares
        from .rag_service import rag_service
        
        if not rag_service.llm:
            _logger.info("No hay LLM disponible para extraer detalles de orden")
            return None
        
        try:
            # Obtener productos disponibles del negocio
            vector_store = rag_service.get_vector_store(business_id)
            if not vector_store:
                return None
            
            # Buscar productos relevantes basado en el contexto completo
            recent_messages = conversation_context[-6:]
            full_context = " ".join([msg.get("content", "") for msg in recent_messages])
            available_products = await rag_service.retrieve_from_vector_db(full_context, business_id, k=15)
            
            if not available_products:
                return None
            
            # Formatear productos disponibles para el prompt
            products_catalog = ""
            for i, doc in enumerate(available_products, 1):
                product_name = doc.metadata.get("name", "N/A")
                product_price = doc.metadata.get("price", 0)
                product_id = doc.metadata.get("product_id", "N/A")
                sku = doc.metadata.get("sku", "N/A")
                
                products_catalog += f"{i}. ID: {product_id} | Nombre: {product_name} | Precio: ${product_price} | SKU: {sku}\n"
            
            # Formatear contexto de conversación
            conversation_text = ""
            for msg in recent_messages:
                role = "Cliente" if msg.get("role") == "user" else "Asistente"
                conversation_text += f"{role}: {msg.get('content', '')}\n"
            
            # Prompt especializado para extracción de orden (SIN verificar intención de compra)
            extraction_prompt = f"""Eres un asistente experto en procesar pedidos de clientes. El cliente YA HA CONFIRMADO que quiere hacer un pedido. Tu tarea es extraer los productos específicos y cantidades que menciona.

CATÁLOGO DE PRODUCTOS DISPONIBLES:
{products_catalog}

CONTEXTO DE LA CONVERSACIÓN:
{conversation_text}

MENSAJE DEL CLIENTE CON SU PEDIDO: "{message}"

INSTRUCCIONES:
1. Extrae TODOS los productos que el cliente menciona en su mensaje
2. Si el cliente no especifica cantidad, usa 1 como cantidad por defecto
3. Si hay ambigüedad en las cantidades, distribúyelas de manera lógica
4. SOLO usa productos que existan en el catálogo proporcionado
5. Si mencionan un producto que no existe, NO lo incluyas en la lista

FORMATO DE RESPUESTA REQUERIDO (JSON válido):
{{
    "products_found": true/false,
    "items": [
        {{
            "product_id": "ID_del_producto",
            "name": "Nombre_exacto_del_producto",
            "price": precio_numérico,
            "sku": "SKU_del_producto",
            "quantity": cantidad_numérica,
            "subtotal": precio_total_calculado
        }}
    ],
    "reasoning": "Explicación breve de los productos identificados",
    "total_amount": suma_total_de_todos_los_subtotales
}}

EJEMPLOS:

Ejemplo 1 - Cliente dice "2 zapatillas rojas y una camiseta azul":
{{
    "products_found": true,
    "items": [
        {{
            "product_id": "123",
            "name": "Zapatillas deportivas rojas",
            "price": 45.00,
            "sku": "ZAP001",
            "quantity": 2,
            "subtotal": 90.00
        }},
        {{
            "product_id": "456",
            "name": "Camiseta azul",
            "price": 25.00,
            "sku": "CAM002",
            "quantity": 1,
            "subtotal": 25.00
        }}
    ],
    "reasoning": "Cliente solicita 2 zapatillas rojas y 1 camiseta azul",
    "total_amount": 115.00
}}

Ejemplo 2 - Cliente dice "Dame algo de la marca Nike":
{{
    "products_found": false,
    "items": [],
    "reasoning": "Cliente no especificó productos concretos, solo mencionó una marca",
    "total_amount": 0
}}

Ejemplo 3 - Cliente dice "Lo que me mostraste antes":
{{
    "products_found": false,
    "items": [],
    "reasoning": "Cliente hace referencia a productos previos sin especificar cuáles exactamente",
    "total_amount": 0
}}

IMPORTANTE: Responde ÚNICAMENTE con el JSON válido, sin texto adicional."""

            # Procesar con GPT
            response = rag_service.llm.invoke(extraction_prompt)
            result_text = response.content.strip()
            
            # Limpiar respuesta si viene con markdown
            if result_text.startswith("```json"):
                result_text = result_text.replace("```json", "").replace("```", "").strip()
            elif result_text.startswith("```"):
                result_text = result_text.replace("```", "").strip()
            
            # Parsear JSON
            try:
                order_data = json.loads(result_text)
            except json.JSONDecodeError as e:
                _logger.error(f"Error parsing JSON from GPT response: {e}")
                _logger.error(f"Raw response: {result_text}")
                return None
            
            # Validar estructura de respuesta
            if not isinstance(order_data, dict) or not order_data.get("products_found", False):
                return None
            
            items = order_data.get("items", [])
            if not items:
                return None
            
            # Validar que todos los productos existan y tengan datos válidos
            validated_items = []
            for item in items:
                if (item.get("product_id") and 
                    item.get("name") and 
                    isinstance(item.get("price"), (int, float)) and
                    isinstance(item.get("quantity"), int) and
                    item.get("quantity") > 0):
                    
                    # Recalcular subtotal para seguridad
                    item["subtotal"] = float(item["price"]) * int(item["quantity"])
                    validated_items.append(item)
            
            if not validated_items:
                return None
            
            # Construir respuesta final
            final_order_details = {
                "items": validated_items,
                "customer_message": message,
                "context_used": full_context,
                "reasoning": order_data.get("reasoning", ""),
                "total_amount": sum(item["subtotal"] for item in validated_items)
            }
            
            _logger.info(f"Orden extraída exitosamente: {len(validated_items)} items, total: ${final_order_details['total_amount']}")
            return final_order_details
            
        except Exception as e:
            _logger.error(f"Error extrayendo detalles de orden con GPT: {e}")
            return None
    
    @staticmethod
    async def create_pending_order(db: Session, business_id: int, customer_chat_id: str, 
                                 customer_info: Dict, order_details: Dict) -> Optional[Order]:
        """Crea una orden pendiente"""
        try:
            total_amount = sum(item["subtotal"] for item in order_details["items"])
            
            order = Order(
                business_id=business_id,
                customer_chat_id=str(customer_chat_id),
                customer_name=customer_info.get("first_name", ""),
                customer_username=customer_info.get("username", ""),
                order_items=order_details["items"],
                total_amount=total_amount,
                notes=order_details.get("customer_message", ""),
                status=OrderStatus.PENDING.value
            )
            
            db.add(order)
            db.commit()
            db.refresh(order)
            
            _logger.info(f"Orden creada: {order.id} para negocio {business_id}")
            return order
            
        except Exception as e:
            _logger.info(f"Error creando orden: {e}")
            db.rollback()
            return None
    
    @staticmethod
    def format_order_summary(order: Order) -> str:
        """Formatea un resumen de la orden para el cliente"""
        items_text = ""
        for item in order.order_items:
            items_text += f"• {item['name']} x{item['quantity']} - ${item['subtotal']:.2f}\n"
        
        return f"""
📋 **Resumen de tu pedido:**

{items_text}
💰 **Total: ${order.total_amount:.2f}**

¿Confirmas este pedido? Responde 'sí' para confirmar o 'no' para cancelar.
        """.strip()
    
    @staticmethod
    def format_order_for_manager(order: Order, business: Business) -> str:
        """Formatea la orden para notificar al manager"""
        items_text = ""
        for item in order.order_items:
            items_text += f"• {item['name']} x{item['quantity']} - ${item['subtotal']:.2f}\n"
        
        customer_info = f"👤 Cliente: {order.customer_name}"
        if order.customer_username:
            customer_info += f" (@{order.customer_username})"
        customer_info += f"\n📱 Chat ID: {order.customer_chat_id}"
        
        return f"""
🛒 **NUEVO PEDIDO - {business.name}**
📋 Orden #{order.id}

{customer_info}

**Productos:**
{items_text}

💰 **Total: ${order.total_amount:.2f}**

📝 Notas: {order.notes or 'Sin notas'}

⏰ Fecha: {order.created_at.strftime('%d/%m/%Y %H:%M')}
        """.strip()

# Instancia global del servicio
order_service = OrderDetectionService()