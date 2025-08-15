from .rag_service import sync_product_to_rag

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
        
        # ✅ SINCRONIZAR AL VECTOR DB
        sync_product_to_rag(product)
        
        _logger.info(f"Producto creado y sincronizado: {product.name} (ID: {product.id})")
        return product
        
    except Exception as e:
        db.rollback()
        _logger.error(f"Error al crear producto: {e}")
        return None
    finally:
        db.close()