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
    PURCHASE_KEYWORDS = [
        "quiero comprar", "me llevo", "lo compro", "hacer pedido", 
        "encargar", "solicitar", "pedir", "ordenar", "llevar",
        "confirmar pedido", "finalizar compra", "proceder con la compra",
        "está bien", "perfecto", "de acuerdo", "sí, lo quiero",
        "cuánto cuesta todo", "total", "precio final"
    ]
    
    # Palabras que confirman una orden
    CONFIRMATION_KEYWORDS = [
        "confirmo", "está bien", "perfecto", "de acuerdo", "sí",
        "correcto", "exacto", "procedemos", "finalizar"
    ]
    
    @staticmethod
    async def detect_purchase_intent(message: str, conversation_context: List[Dict]) -> bool:
        """Detecta si el mensaje contiene intención de compra"""
        message_lower = message.lower()
        
        # Verificar palabras clave directas
        for keyword in OrderDetectionService.PURCHASE_KEYWORDS:
            if keyword in message_lower:
                return True
        
        # Verificar patrones con cantidades
        quantity_patterns = [
            r'\d+\s+(unidades?|piezas?|kilos?|gramos?)',
            r'(uno|dos|tres|cuatro|cinco|\d+)\s+de',
            r'me\s+(das?|vendes?)\s+\d+'
        ]
        
        for pattern in quantity_patterns:
            if re.search(pattern, message_lower):
                return True
        
        return False
    
    @staticmethod
    async def extract_order_details(message: str, business_id: int, conversation_context: List[Dict]) -> Optional[Dict]:
        """Extrae detalles de la orden desde el mensaje y contexto"""
        
        # Buscar productos mencionados en el contexto reciente
        recent_messages = conversation_context[-6:]  # Últimos 6 mensajes
        mentioned_products = []
        
        vector_store = rag_service.get_vector_store(business_id)
        if not vector_store:
            return None
            
        try:
            # Buscar productos relevantes en todo el contexto
            full_context = " ".join([msg.get("content", "") for msg in recent_messages])
            relevant_docs = await rag_service.retrieve_from_vector_db(full_context, business_id, k=10)
            
            # Extraer información de productos
            for doc in relevant_docs:
                product_info = {
                    "product_id": doc.metadata.get("product_id"),
                    "name": doc.metadata.get("name"),
                    "price": doc.metadata.get("price"),
                    "sku": doc.metadata.get("sku")
                }
                mentioned_products.append(product_info)
            
            if not mentioned_products:
                return None
            
            # Detectar cantidades (simplificado)
            quantities = re.findall(r'\d+', message)
            default_quantity = int(quantities[0]) if quantities else 1
            
            order_details = {
                "items": [
                    {
                        **product,
                        "quantity": default_quantity,
                        "subtotal": product["price"] * default_quantity
                    }
                    for product in mentioned_products[:3]  # Máximo 3 productos
                ],
                "customer_message": message,
                "context_used": full_context
            }
            
            return order_details
            
        except Exception as e:
            _logger.error(f"Error extrayendo detalles de orden: {e}")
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
            _logger.error(f"Error creando orden: {e}")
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