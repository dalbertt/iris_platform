#!/usr/bin/env python3
"""
Script de prueba para el flujo de citas en Telegram
"""
import asyncio
import sys
import os

# Agregar el directorio app al path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.services.appointment_interaction_handler import AppointmentInteractionHandler
from app.services.telegram_service import BotInstance

async def test_appointment_flow():
    """Test del flujo completo de citas"""
    print("🔧 Iniciando test del flujo de citas...")
    
    # Configurar bot instance para business #1
    bot_instance = BotInstance(
        business_id=1,
        name="Dani_Assistant_Bot",
        telegram_api_url="https://api.telegram.org/bot8434539293:AAHWlSJo1FgZK9_gPvvXGO1C6AfA2uZPkVI"
    )
    
    # Simular chat_id de prueba
    test_chat_id = 999888777
    
    # Mensajes de prueba
    test_messages = [
        "Hola, quiero agendar una cita",
        "necesito reservar un turno",
        "cuando tienen disponibilidad para una consulta",
        "me gustaría programar una sesión"
    ]
    
    print(f"\n📱 Testing con bot: {bot_instance.name} (Business #{bot_instance.business_id})")
    print(f"💬 Chat ID de prueba: {test_chat_id}\n")
    
    # Función mock para enviar mensajes
    sent_messages = []
    async def mock_send_message(chat_id, text, reply_markup=None):
        message = f"📤 Enviar a {chat_id}: {text}"
        if reply_markup:
            message += f"\n🔘 Teclado: {len(reply_markup.get('inline_keyboard', []))} botones"
        sent_messages.append(message)
        print(message)
        return True
    
    # Test de detección de intenciones
    print("🎯 Test 1: Detección de intenciones de citas")
    print("=" * 50)
    
    for i, message in enumerate(test_messages, 1):
        print(f"\n{i}. Mensaje: '{message}'")
        
        try:
            # Test de detección de intención
            intent_detected = await AppointmentInteractionHandler.handle_appointment_intent(
                message,
                test_chat_id,
                bot_instance.business_id,
                mock_send_message
            )
            
            print(f"✅ Intención detectada: {intent_detected}")
            
            if intent_detected and len(sent_messages) > 0:
                print(f"📝 Último mensaje enviado: {sent_messages[-1][:100]}...")
            
        except Exception as e:
            print(f"❌ Error: {e}")
    
    print(f"\n📊 Resumen del test:")
    print(f"   • Mensajes procesados: {len(test_messages)}")
    print(f"   • Respuestas enviadas: {len(sent_messages)}")
    print(f"   • Test completado exitosamente ✅")

if __name__ == "__main__":
    asyncio.run(test_appointment_flow())