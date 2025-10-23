import asyncio
from app.services.appointment_interaction_handler import AppointmentInteractionHandler

async def test_appointment_intent():
    print('🎯 Test de detección de intención de citas')
    
    # Función mock para enviar mensajes
    sent_messages = []
    async def mock_send_message(chat_id, text, reply_markup=None):
        message = f'📤 Chat {chat_id}: {text[:50]}...'
        if reply_markup:
            buttons = len(reply_markup.get('inline_keyboard', []))
            message += f' [+{buttons} botones]'
        sent_messages.append(message)
        print(message)
        return True
    
    # Test con mensaje de cita
    test_message = 'Hola, quiero agendar una cita'
    test_chat_id = 999888777
    business_id = 1
    
    print(f'📝 Mensaje: "{test_message}"')
    print(f'💬 Chat ID: {test_chat_id}')
    print(f'🏢 Business ID: {business_id}')
    
    try:
        intent_detected = await AppointmentInteractionHandler.handle_appointment_intent(
            test_message,
            test_chat_id,
            business_id,
            mock_send_message
        )
        
        print(f'✅ Intención detectada: {intent_detected}')
        print(f'📨 Mensajes enviados: {len(sent_messages)}')
        
        for msg in sent_messages:
            print(f'   {msg}')
            
    except Exception as e:
        print(f'❌ Error: {e}')
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_appointment_intent())