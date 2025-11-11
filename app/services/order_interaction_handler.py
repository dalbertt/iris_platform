"""
@deprecated
Este archivo es Legacy del sistema de productos/ordenes
El sistema actual se enfoca en SERVICIOS y CITAS
Ver: app/services/appointment_interaction_handler.py
Mantenido solo para referencia histórica.

Order Interaction Handler - Gestión de interacciones de pedidos en Telegram
Responsabilidades:
- Procesamiento de callbacks de confirmación/cancelación de pedidos
- Gestión del modo pedido manual
- Creación y formateo de botones de pedido
- Notificaciones a managers sobre pedidos confirmados
"""

# import logging
# from typing import Dict, List, Optional
# from sqlalchemy.orm import Session

# from ..database import get_database
# from ..models.business import Business
# from ..models.order import Order
# from app.services.telegram_bot_manager import BotInstance
# from app.services.conversation_context_service import conversation_context_service
# from .order_service import order_service, OrderDetectionService

# _logger = logging.getLogger(__name__)


# class OrderInteractionHandler:
#     """Handler especializado para todas las interacciones relacionadas con pedidos"""

#     @staticmethod
#     def create_order_button() -> Dict:
#         """
#         Crea un botón inline para realizar pedido
#         Returns:
#             Dict con estructura de botón inline para Telegram
#         """
#         return {
#             "inline_keyboard": [
#                 [
#                     {
#                         "text": "📤 CREAR PEDIDO",
#                         "callback_data": "/realizar_pedido"
#                     }
#                 ]
#             ]
#         }

#     @staticmethod
#     def create_order_confirmation_buttons(order_id: int) -> Dict:
#         """
#         Crea botones de confirmación y cancelación para un pedido
#         Args:
#             order_id: ID del pedido a confirmar/cancelar
#         Returns:
#             Dict con estructura de botones inline
#         """
#         return {
#             "inline_keyboard": [
#                 [
#                     {"text": "✅ Confirmar", "callback_data": f"/confirmar_pedido:{order_id}"},
#                     {"text": "❌ Cancelar", "callback_data": f"/cancelar_pedido:{order_id}"}
#                 ]
#             ]
#         }

#     @staticmethod
#     async def activate_manual_order_mode(chat_id: int, send_message_func) -> bool:
#         """
#         Activa el modo pedido manual para un usuario
#         Args:
#             chat_id: ID del chat de Telegram
#             send_message_func: Función async para enviar mensajes
#         Returns:
#             True si se activó correctamente
#         """
#         success = conversation_context_service.set_manual_order_mode(chat_id, True)
        
#         if success:
#             await send_message_func(
#                 chat_id,
#                 "📝 Modo pedido activado. Por favor escribe tu pedido (ejemplo: '2 pizzas margarita y 1 coca cola')."
#             )
#             _logger.info(f"Modo pedido manual activado para {chat_id}")
#         else:
#             await send_message_func(
#                 chat_id,
#                 "Error activando el modo pedido. Por favor intenta de nuevo."
#             )
#             _logger.error(f"Error activando modo pedido manual para {chat_id}")
        
#         return success

#     @staticmethod
#     async def process_manual_order(
#         user_message: str, 
#         chat_id: int, 
#         telegram_user: dict, 
#         bot_instance: BotInstance, 
#         context: List[Dict], 
#         db: Session,
#         send_message_func
#     ) -> bool:
#         """
#         Procesa un mensaje en modo pedido manual
#         Args:
#             user_message: Mensaje del usuario
#             chat_id: ID del chat de Telegram
#             telegram_user: Datos del usuario de Telegram
#             bot_instance: Instancia del bot
#             context: Contexto conversacional
#             db: Sesión de base de datos
#             send_message_func: Función async para enviar mensajes
#         Returns:
#             True si se procesó exitosamente el pedido
#         """
#         _logger.info(f"Procesando mensaje en modo pedido manual de {chat_id}")
        
#         try:
#             # Extraer detalles de la orden del mensaje actual
#             order_details = await OrderDetectionService.extract_order_details(
#                 user_message, bot_instance.business_id, context
#             )

#             if order_details and order_details["items"]:
#                 # Crear orden borrador
#                 order = await order_service.create_order_from_conversation(
#                     telegram_user_id=telegram_user["id"],
#                     business_id=bot_instance.business_id,
#                     order_details=order_details,
#                     db=db
#                 )

#                 if order:
#                     # Guardar orden pendiente
#                     conversation_context_service.set_pending_order(chat_id, order.id)

#                     # Mensaje con resumen y botones de confirmación
#                     summary = order_service.format_order_summary(order)
#                     buttons = OrderInteractionHandler.create_order_confirmation_buttons(order.id)

#                     await send_message_func(chat_id, summary, buttons)
#                     context.append({"role": "assistant", "content": summary})
                    
#                     # Salir del modo pedido manual
#                     conversation_context_service.set_manual_order_mode(chat_id, False)
                    
#                     _logger.info(f"Orden {order.id} creada y pendiente de confirmación para {chat_id}")
#                     return True
#                 else:
#                     await send_message_func(
#                         chat_id,
#                         "No pude crear el pedido. Por favor verifica los productos y cantidades."
#                     )
#                     return False
#             else:
#                 await send_message_func(
#                     chat_id,
#                     "No pude identificar productos en tu mensaje. Por favor especifica qué productos deseas ordenar."
#                 )
#                 return False
                
#         except Exception as e:
#             _logger.error(f"Error procesando pedido manual para {chat_id}: {e}")
#             await send_message_func(
#                 chat_id,
#                 "Hubo un error procesando tu pedido. Por favor intenta de nuevo."
#             )
#             return False

#     @staticmethod
#     async def confirm_order(
#         order_id: int, 
#         chat_id: int, 
#         bot_instance: BotInstance, 
#         send_message_func,
#         send_immediate_message_func
#     ) -> bool:
#         """
#         Confirma un pedido pendiente
#         Args:
#             order_id: ID del pedido a confirmar
#             chat_id: ID del chat de Telegram
#             bot_instance: Instancia del bot
#             send_message_func: Función async para enviar mensajes normales
#             send_immediate_message_func: Función async para enviar mensajes inmediatos
#         Returns:
#             True si se confirmó exitosamente
#         """
#         db = next(get_database())
#         try:
#             order = order_service.confirm_order(order_id, db)
            
#             if order:
#                 # Limpiar orden pendiente
#                 conversation_context_service.clear_pending_order(chat_id)
                
#                 await send_message_func(
#                     chat_id,
#                     f"✅ ¡Pedido #{order.id} confirmado! Pronto nos pondremos en contacto contigo."
#                 )
                
#                 # Notificar al manager
#                 await OrderInteractionHandler._notify_manager_new_order(
#                     order, bot_instance, db, send_immediate_message_func
#                 )
                
#                 _logger.info(f"Pedido {order.id} confirmado exitosamente para {chat_id}")
#                 return True
#             else:
#                 await send_message_func(
#                     chat_id,
#                     "❌ No se pudo confirmar el pedido. Por favor intenta de nuevo."
#                 )
#                 _logger.error(f"Error confirmando pedido {order_id} para {chat_id}")
#                 return False
                
#         except Exception as e:
#             _logger.error(f"Error en confirmación de pedido {order_id}: {e}")
#             await send_message_func(
#                 chat_id,
#                 "Hubo un error confirmando el pedido. Por favor intenta de nuevo."
#             )
#             return False
#         finally:
#             db.close()

#     @staticmethod
#     async def cancel_order(order_id: int, chat_id: int, send_message_func) -> bool:
#         """
#         Cancela un pedido pendiente
#         Args:
#             order_id: ID del pedido a cancelar
#             chat_id: ID del chat de Telegram
#             send_message_func: Función async para enviar mensajes
#         Returns:
#             True si se canceló exitosamente
#         """
#         db = next(get_database())
#         try:
#             # Limpiar orden pendiente de Redis
#             conversation_context_service.clear_pending_order(chat_id)
            
#             # Eliminar orden de la base de datos
#             order = db.query(Order).filter(Order.id == order_id).first()
#             if order:
#                 db.delete(order)
#                 db.commit()
#                 _logger.info(f"Pedido {order_id} cancelado y eliminado de BD")
            
#             await send_message_func(
#                 chat_id,
#                 "❌ Pedido cancelado. ¿En qué más puedo ayudarte?"
#             )
            
#             _logger.info(f"Pedido {order_id} cancelado exitosamente para {chat_id}")
#             return True
            
#         except Exception as e:
#             _logger.error(f"Error cancelando pedido {order_id}: {e}")
#             await send_message_func(
#                 chat_id,
#                 "Hubo un error cancelando el pedido. Por favor intenta de nuevo."
#             )
#             return False
#         finally:
#             db.close()

#     @staticmethod
#     async def handle_callback_query(
#         callback_data: str, 
#         chat_id: int, 
#         bot_instance: BotInstance,
#         send_message_func,
#         send_immediate_message_func
#     ) -> bool:
#         """
#         Procesa callbacks relacionados con pedidos
#         Args:
#             callback_data: Datos del callback
#             chat_id: ID del chat de Telegram
#             bot_instance: Instancia del bot
#             send_message_func: Función async para enviar mensajes normales
#             send_immediate_message_func: Función async para enviar mensajes inmediatos
#         Returns:
#             True si el callback fue procesado por este handler
#         """
#         try:
#             # Callback: Realizar pedido manual
#             if callback_data == "/realizar_pedido":
#                 await OrderInteractionHandler.activate_manual_order_mode(
#                     chat_id, 
#                     lambda chat_id, text: send_message_func(chat_id, text)
#                 )
#                 return True
            
#             # Callback: Confirmar pedido
#             elif callback_data.startswith("/confirmar_pedido:"):
#                 order_id = int(callback_data.split(":")[1])
#                 await OrderInteractionHandler.confirm_order(
#                     order_id, chat_id, bot_instance, 
#                     lambda chat_id, text: send_message_func(chat_id, text),
#                     send_immediate_message_func
#                 )
#                 return True
            
#             # Callback: Cancelar pedido
#             elif callback_data.startswith("/cancelar_pedido:"):
#                 order_id = int(callback_data.split(":")[1])
#                 await OrderInteractionHandler.cancel_order(
#                     order_id, chat_id,
#                     lambda chat_id, text: send_message_func(chat_id, text)
#                 )
#                 return True
            
#             # Callback no relacionado con pedidos
#             return False
            
#         except ValueError as e:
#             _logger.error(f"Error parseando callback_data '{callback_data}': {e}")
#             await send_message_func(
#                 chat_id,
#                 "Error procesando la solicitud. Formato de pedido inválido."
#             )
#             return False
#         except Exception as e:
#             _logger.error(f"Error procesando callback {callback_data}: {e}")
#             await send_message_func(
#                 chat_id,
#                 "Hubo un error procesando tu solicitud. Por favor intenta de nuevo."
#             )
#             return False

#     @staticmethod
#     async def _notify_manager_new_order(
#         order: Order, 
#         bot_instance: BotInstance, 
#         db: Session,
#         send_immediate_message_func
#     ):
#         """
#         Notifica al manager sobre una nueva orden confirmada (método privado)
#         Args:
#             order: Orden confirmada
#             bot_instance: Instancia del bot
#             db: Sesión de base de datos
#             send_immediate_message_func: Función async para enviar mensajes inmediatos
#         """
#         try:
#             business = db.query(Business).filter(Business.id == bot_instance.business_id).first()
            
#             if not business or not business.sales_notification_chat_id:
#                 _logger.warning(f"No se configuró chat de notificaciones para negocio {bot_instance.business_id}")
#                 return
            
#             summary = order_service.format_order_summary(order)
#             notification = f"🔔 <b>NUEVO PEDIDO CONFIRMADO</b>\n\n{summary}"
            
#             await send_immediate_message_func(
#                 business.sales_notification_chat_id,
#                 notification,
#                 bot_instance.telegram_api_url
#             )
            
#             _logger.info(f"Notificación de orden {order.id} enviada al manager")
            
#         except Exception as e:
#             _logger.error(f"Error notificando orden {order.id} al manager: {e}")

#     @staticmethod
#     def check_pending_order_state(chat_id: int) -> Optional[int]:
#         """
#         Verifica si hay una orden pendiente para un chat
#         Args:
#             chat_id: ID del chat de Telegram
#         Returns:
#             ID de la orden pendiente o None si no existe
#         """
#         return conversation_context_service.get_pending_order(chat_id)

#     @staticmethod
#     def is_in_manual_order_mode(chat_id: int) -> bool:
#         """
#         Verifica si un chat está en modo pedido manual
#         Args:
#             chat_id: ID del chat de Telegram
#         Returns:
#             True si está en modo pedido manual
#         """
#         return conversation_context_service.is_manual_order_mode(chat_id)

#     @staticmethod
#     def get_order_interaction_stats(chat_id: int) -> Dict[str, any]:
#         """
#         Obtiene estadísticas de interacción de pedidos para un chat
#         Args:
#             chat_id: ID del chat de Telegram
#         Returns:
#             Dict con estadísticas
#         """
#         return {
#             "chat_id": chat_id,
#             "is_manual_order_mode": OrderInteractionHandler.is_in_manual_order_mode(chat_id),
#             "pending_order_id": OrderInteractionHandler.check_pending_order_state(chat_id),
#             "has_pending_order": conversation_context_service.has_pending_order(chat_id)
#         }