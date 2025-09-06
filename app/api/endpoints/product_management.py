from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_database
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductResponse, ProductUpdate
from app.services.rag_service import remove_product_from_rag, sync_product_to_rag

router = APIRouter(prefix="/products", tags=["Products"])

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    product_in: ProductCreate,
    db: Session = Depends(get_database)
):
    # Verifica si el SKU ya existe
    if product_in.sku:
        existing = db.query(Product).filter(Product.sku == product_in.sku).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El SKU ya existe"
            )
    try:
        variants_dict = [variant.dict() for variant in product_in.variants]
        product = Product(
            name=product_in.name,
            description=product_in.description,
            price=product_in.price,
            business_id=product_in.business_id,
            sku=product_in.sku,
            attributes=product_in.attributes,
            variants=variants_dict,
            tags=product_in.tags,
            keywords=product_in.keywords,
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
    # Si se actualiza el SKU, verificar que no esté duplicado
    if product_in.sku and product_in.sku != product.sku:
        existing = db.query(Product).filter(Product.sku == product_in.sku).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El SKU ya existe"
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