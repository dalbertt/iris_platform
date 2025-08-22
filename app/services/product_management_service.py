import logging
from sqlalchemy.orm import Session
from ..database import get_database
from ..models.product import Product
from ..models.user import User
from .user_service import UserService
from .rag_service import sync_product_to_rag, remove_product_from_rag
from typing import Dict, Optional

_logger = logging.getLogger(__name__)

class ProductManagementService:
    
    @staticmethod
    def parse_product_command(message: str) -> Optional[Dict]:
        """
        Parsea comandos de producto del formato:
        /add_product
        Nombre: Camiseta Básica
        Precio: 25.99
        Descripción: Camiseta de algodón
        Categoría: Ropa
        SKU: CAM-001
        Tags: ropa,básica,algodón
        """
        lines = message.strip().split('\n')
        if not lines[0].startswith('/agregar_producto'):
            return None
        
        product_data = {}
        
        for line in lines[1:]:
            if ':' in line:
                key, value = line.split(':', 1)
                key = key.strip().lower()
                value = value.strip()
                
                if key == 'nombre':
                    product_data['name'] = value
                elif key == 'precio':
                    try:
                        product_data['price'] = float(value)
                    except ValueError:
                        return None
                elif key == 'descripción' or key == 'descripcion':
                    product_data['description'] = value
                elif key == 'sku':
                    product_data['sku'] = value
                elif key == 'tags':
                    product_data['tags'] = [tag.strip() for tag in value.split(',')]
                elif key == 'keywords':
                    product_data['keywords'] = [keyword.strip() for keyword in value.split(',')]
        
        # Validar campos requeridos
        if 'name' not in product_data or 'price' not in product_data:
            return None
        
        return product_data
    
    @staticmethod
    def parse_edit_product_block(message: str) -> Optional[Dict]:
        """
        Parsea comandos de edición por bloque:
        /editar_producto 123
        Nombre: Nuevo nombre
        Precio: 35.99
        Descripción: Nueva descripción
        """
        lines = message.strip().split('\n')
        if not lines[0].startswith('/editar_producto'):
            return None
        
        try:
            product_id = int(lines[0].split()[1])
            updates = {}
            
            for line in lines[1:]:
                if ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip().lower()
                    value = value.strip()
                    
                    if key == 'nombre':
                        updates['name'] = value
                    elif key == 'precio':
                        try:
                            updates['price'] = float(value)
                        except ValueError:
                            continue
                    elif key in ['descripción', 'descripcion']:
                        updates['description'] = value
                    elif key == 'sku':
                        updates['sku'] = value
                    elif key == 'tags':
                        updates['tags'] = [tag.strip() for tag in value.split(',')]
                    elif key == 'keywords':
                        updates['keywords'] = [keyword.strip() for keyword in value.split(',')]
            
            return {
                'product_id': product_id,
                'updates': updates
            } if updates else None
            
        except (ValueError, IndexError):
            return None
    
    @staticmethod
    def create_product_from_telegram(product_data: Dict, business_id: int) -> Optional[Product]:
        """Crea un producto desde datos de Telegram"""
        db = next(get_database())
        
        try:
            product = Product(
                name=product_data['name'],
                price=product_data['price'],
                description=product_data.get('description', ''),
                business_id=business_id,
                sku=product_data.get('sku'),
                tags=product_data.get('tags', []),
                keywords=product_data.get('keywords', [])
            )
            
            db.add(product)
            db.commit()
            db.refresh(product)

            sync_product_to_rag(product)
            
            _logger.info(f"Producto creado: {product.name} (ID: {product.id})")
            return product
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error al crear producto: {e}")
            return None
        finally:
            db.close()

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
    
    # Verificar si es comando de agregar producto
    if user_message.startswith('/agregar_producto'):
        product_data = ProductManagementService.parse_product_command(user_message)
        
        if not product_data:
            return """❌ Formato incorrecto. Usa:
                    /agregar_producto
                    Nombre: Nombre del producto
                    Precio: 25.99
                    Descripción: Descripción del producto
                    SKU: PROD-001
                    Tags: tag1,tag2,tag3
                    Keywords: palabra1,palabra2"""
        
        product = ProductManagementService.create_product_from_telegram(
            product_data, bot_instance.business_id
        )
        
        if product:
            return f"✅ Producto '{product.name}' agregado exitosamente (ID: {product.id})"
        else:
            return "❌ Error al crear el producto. Verifica que el SKU no esté duplicado."
    
    elif user_message == '/listar_productos':
        products = db.query(Product).filter(Product.business_id == bot_instance.business_id).all()
        if not products:
            return "No hay productos disponibles."
        
        response = "📦 **Lista de Productos:**\n"
        for prod in products:
            response += f"- ID: {prod.id}, Nombre: {prod.name}, Precio: ${prod.price}, Descripción: {prod.description}\n\n"
        return response
    elif user_message.startswith('/editar_producto'):
        edit_data = ProductManagementService.parse_edit_product_block(user_message)
        if not edit_data:
            return "❌ Formato incorrecto. Usa el siguiente formato:\n" \
                   "/editar_producto [ID]\n" \
                   "Nombre: Nuevo nombre\n" \
                   "Precio: 35.99\n" \
                   "Descripción: Nueva descripción\n" \
                   "SKU: NUEVO-SKU\n" \
                   "Tags: tag1,tag2,tag3\n" \
                   "Keywords: palabra1,palabra2"
        
        product = db.query(Product).filter(Product.id == edit_data['product_id']).first()
        if not product:
            return "❌ Producto no encontrado."

        for key, value in edit_data['updates'].items():
            setattr(product, key, value)

        db.commit()

        sync_product_to_rag(product)

        return f"✅ Producto '{product.name}' actualizado exitosamente."
    
    elif user_message.startswith('/eliminar_producto'):
        product_id = user_message.split(" ")[1]
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return "❌ Producto no encontrado."

        db.delete(product)
        db.commit()

        remove_product_from_rag(product.id, bot_instance.business_id)

        return f"✅ Producto '{product.name}' eliminado exitosamente."
    
    elif user_message in ['/help_admin', '/ayuda']:
        return """🔧 **Comandos de Administración:**

                📦 **Gestión de Productos:**
                /agregar_producto - Agregar nuevo producto
                /listar_productos - Listar productos
                /editar_producto [ID] - Editar producto

                👥 **Gestión de Usuarios:**
                /promover_usuario @username admin - Promocionar usuario
                /listar_administradores - Ver administradores

                ℹ️ **Información:**
                /ayuda - Mostrar esta ayuda"""

    else:
        return "❓ Comando no reconocido. Usa /ayuda para ver los comandos disponibles."