from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from pathlib import Path
import logging

from app.database import get_database
from app.models.product import Product
from app.schemas.product import (
    ProductCreate, ProductResponse, ProductUpdate,
    StockAdjustment, StockMoveResponse,
)
from app.services import product_service
from app.api.dependencies.auth import get_current_user
from app.models.business_user import BusinessUser

_logger = logging.getLogger(__name__)

# Configuración para upload de imágenes de productos
UPLOAD_DIR = Path("/app/uploads")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

router = APIRouter(prefix="/products", tags=["Products"])


@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    product_in: ProductCreate,
    db: Session = Depends(get_database),
    current_user: BusinessUser = Depends(get_current_user),
):
    try:
        return product_service.create_product(db, product_in, created_by=current_user.id)
    except Exception as e:
        _logger.error(f"Error al crear el producto: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al crear el producto: {str(e)}"
        )


@router.get("/business/{business_id}", response_model=list[ProductResponse])
def list_products_by_business(
    business_id: int,
    db: Session = Depends(get_database),
):
    return product_service.list_products(db, business_id)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    db: Session = Depends(get_database),
):
    try:
        return product_service.get_product(db, product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")


@router.post("/{product_id}/upload-image", response_model=ProductResponse)
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database),
):
    """
    Subir imagen para un producto.

    - **product_id**: ID del producto
    - **file**: Imagen del producto (jpg, jpeg, png, webp, máx 5MB)
    """
    try:
        product = product_service.get_product(db, product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Producto {product_id} no encontrado")

    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de archivo no permitido. Use: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    business_dir = UPLOAD_DIR / f"business_{product.business_id}" / "products"
    business_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{product_id}_image{file_ext}"
    file_path = business_dir / filename

    try:
        contents = await file.read()

        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Archivo muy grande. Máximo: {MAX_FILE_SIZE / (1024 * 1024):.1f}MB"
            )

        with open(file_path, "wb") as f:
            f.write(contents)

        image_url = f"/uploads/business_{product.business_id}/products/{filename}"
        product.image_url = image_url

        db.commit()
        db.refresh(product)

        _logger.info(f"Imagen subida para producto {product_id}: {image_url}")

        try:
            from app.services.rag_service import sync_product_to_rag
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
    db: Session = Depends(get_database),
):
    try:
        return product_service.update_product(db, product_id, product_in)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    db: Session = Depends(get_database),
):
    try:
        product_service.delete_product(db, product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")


# ===== STOCK ENDPOINTS =====

@router.post("/{product_id}/stock/adjust", response_model=ProductResponse)
def adjust_stock(
    product_id: int,
    adjustment: StockAdjustment,
    db: Session = Depends(get_database),
    current_user: BusinessUser = Depends(get_current_user),
):
    """Ajuste manual de stock para un producto."""
    try:
        product = product_service.get_product(db, product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")

    if product.business_id != current_user.business_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado")

    try:
        return product_service.adjust_stock(db, product_id, adjustment, created_by=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{product_id}/stock/history", response_model=list[StockMoveResponse])
def get_stock_history(
    product_id: int,
    db: Session = Depends(get_database),
):
    """Historial de movimientos de stock para un producto."""
    try:
        product_service.get_product(db, product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")

    return product_service.get_stock_history(db, product_id)