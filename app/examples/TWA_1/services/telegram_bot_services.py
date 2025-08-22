from telegram import Update, WebAppInfo, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import json
import logging

logger = logging.getLogger(__name__)

class TelegramBotService:
    def __init__(self, token: str, base_url: str):
        self.token = token
        self.base_url = base_url
        self.application = Application.builder().token(token).build()
        self._setup_handlers()

    def _setup_handlers(self):
        """Configura los handlers del bot"""
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("add_product", self.add_product_command))
        self.application.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, self.web_app_data))

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /start"""
        keyboard = [
            [KeyboardButton("📦 Agregar Producto", web_app=WebAppInfo(url=f"{self.base_url}/webapp/product-form"))],
            [KeyboardButton("📋 Ver Productos"), KeyboardButton("📊 Estadísticas")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            "¡Bienvenido al gestor de productos!\n\n"
            "Usa el botón 'Agregar Producto' para crear nuevos productos de forma fácil y rápida.",
            reply_markup=reply_markup
        )

    async def add_product_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /add_product"""
        keyboard = [
            [KeyboardButton("📦 Crear Producto", web_app=WebAppInfo(url=f"{self.base_url}/webapp/product-form"))]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
        
        await update.message.reply_text(
            "Presiona el botón para abrir el formulario de productos:",
            reply_markup=reply_markup
        )

    async def web_app_data(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Maneja los datos enviados desde la Web App"""
        try:
            data = json.loads(update.message.web_app_data.data)
            
            # Aquí puedes procesar los datos del producto
            # Por ejemplo, guardarlos en la base de datos
            product_name = data.get('name', 'Sin nombre')
            product_price = data.get('price', 0)
            
            # Simular guardado en base de datos
            await self.save_product_to_db(data)
            
            await update.message.reply_text(
                f"✅ Producto '{product_name}' creado exitosamente!\n"
                f"💰 Precio: ${product_price}\n"
                f"🏷️ Atributos: {len(data.get('attributes', {}))}\n"
                f"📦 Variantes: {len(data.get('variants', []))}"
            )
            
        except json.JSONDecodeError:
            await update.message.reply_text("❌ Error al procesar los datos del formulario.")
        except Exception as e:
            logger.error(f"Error processing web app data: {e}")
            await update.message.reply_text("❌ Error interno. Intenta nuevamente.")

    async def save_product_to_db(self, product_data: dict):
        """Guarda el producto en la base de datos"""
        # Aquí implementarías la lógica para guardar en tu base de datos
        # usando tus modelos SQLAlchemy existentes
        pass

    def run(self):
        """Inicia el bot"""
        self.application.run_polling()