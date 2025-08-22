# ...existing code...

async def handle_product_management(update: dict, bot_instance, db: Session):
    """Maneja comandos de gestión de productos"""
    chat_id = update["message"]["chat"]["id"]
    user_message = update["message"]["text"]
    telegram_user = update["message"]["from"]

    _logger.info(f"Procesando comando de gestión de productos: {user_message} de {chat_id}")
    
    # Obtener o crear usuario
    user = UserService.get_or_create_user(db, telegram_user, bot_instance.business_id)
    
    # Verificar permisos
    if not user.can_manage_products():
        return "❌ No tienes permisos para gestionar productos. Contacta al administrador."
    
    # Comando para abrir Web App
    if user_message == '/productos_web':
        return {
            'text': "🌐 Haz clic en el botón para abrir la gestión de productos",
            'reply_markup': {
                'inline_keyboard': [[
                    {
                        'text': '📦 Gestionar Productos',
                        'web_app': {
                            'url': 'https://tu-dominio.com/api/v1/webapp'  # Cambiar por tu dominio
                        }
                    }
                ]]
            }
        }
    
    # ...existing code...
    
    elif user_message in ['/help_admin', '/ayuda']:
        return """🔧 **Comandos de Administración:**

                📦 **Gestión de Productos:**
                /productos_web - Abrir interfaz web de productos
                /agregar_producto - Agregar nuevo producto
                /listar_productos - Listar productos
                /editar_producto [ID] - Editar producto

                👥 **Gestión de Usuarios:**
                /promover_usuario @username admin - Promocionar usuario
                /listar_administradores - Ver administradores

                ℹ️ **Información:**
                /ayuda - Mostrar esta ayuda"""

    # ...existing code...