from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from pathlib import Path
import logging

from app.database import get_database
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductResponse, ProductUpdate
from app.services.rag_service import remove_product_from_rag, sync_product_to_rag

_logger = logging.getLogger(__name__)

# Configuración para upload de imágenes de productos
UPLOAD_DIR = Path("/app/uploads")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

router = APIRouter(prefix="/products", tags=["Products"])

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    product_in: ProductCreate,
    db: Session = Depends(get_database)
):
    try:
        variants_dict = [variant.dict() for variant in product_in.variants]
        product = Product(
            name=product_in.name,
            description=product_in.description,
            price=product_in.price,
            business_id=product_in.business_id,
            image_url=product_in.image_url,
            attributes=product_in.attributes,
            variants=variants_dict,
            tags=product_in.tags,
            keywords=product_in.keywords,
            is_featured=product_in.is_featured,
            status=product_in.status,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        # Sincroniza con RAG si es necesario
        sync_product_to_rag(product)

        return product
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al crear el producto: {str(e)}"
        )
    
@router.get("/business/{business_id}", response_model=list[ProductResponse])
def list_products_by_business(
    business_id: int,
    db: Session = Depends(get_database)
):
    products = db.query(Product).filter(Product.business_id == business_id).all()
    return products

@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    db: Session = Depends(get_database)
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado"
        )
    return product

@router.post("/{product_id}/upload-image", response_model=ProductResponse)
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir imagen para un producto.
    
    - **product_id**: ID del producto
    - **file**: Imagen del producto (jpg, jpeg, png, webp, máx 5MB)
    """
    
    # Validar que el producto existe
    product = db.query(Product).filter(Product.id == product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Producto {product_id} no encontrado"
        )
    
    # Validar extensión del archivo
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de archivo no permitido. Use: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Crear directorio para el negocio si no existe
    business_dir = UPLOAD_DIR / f"business_{product.business_id}" / "products"
    business_dir.mkdir(parents=True, exist_ok=True)
    
    # Generar nombre de archivo: {product_id}_image{ext}
    filename = f"{product_id}_image{file_ext}"
    file_path = business_dir / filename
    
    try:
        # Leer contenido del archivo
        contents = await file.read()
        
        # Validar tamaño
        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Archivo muy grande. Máximo: {MAX_FILE_SIZE / (1024 * 1024):.1f}MB"
            )
        
        # Guardar archivo
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # Actualizar URL de la imagen en base de datos
        image_url = f"/uploads/business_{product.business_id}/products/{filename}"
        product.image_url = image_url
        
        db.commit()
        db.refresh(product)
        
        _logger.info(f"✅ Imagen subida para producto {product_id}: {image_url}")
        
        # Re-sincronizar producto al RAG con nueva imagen
        try:
            sync_product_to_rag(product)
        except Exception as e:
            _logger.error(f"Error sincronizando producto al RAG: {e}")
        
        return product
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error al subir imagen: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar el archivo"
        )

@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    product_in: ProductUpdate,
    db: Session = Depends(get_database)
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado"
        )
        
    update_data = product_in.dict(exclude_unset=True)

    if 'variants' in update_data and update_data['variants'] is not None:
        update_data['variants'] = [variant.dict() for variant in product_in.variants]

    # Actualizar campos
    for key, value in update_data.items():
        setattr(product, key, value)
        
    db.commit()
    db.refresh(product)
    sync_product_to_rag(product)
    return product

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    db: Session = Depends(get_database)
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado"
        )
    remove_product_from_rag(product.id, product.business_id)
    
    db.delete(product)
    db.commit()
    return