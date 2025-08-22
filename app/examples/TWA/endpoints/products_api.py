from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel

from ...database import get_database
from ...models.product import Product
from ...models.business import Business

router = APIRouter()

class ProductCreate(BaseModel):
    name: str
    price: float
    description: str = ""
    sku: str = None
    tags: List[str] = []
    keywords: List[str] = []

class ProductResponse(BaseModel):
    id: int
    name: str
    price: float
    description: str
    sku: str = None
    tags: List[str] = []
    keywords: List[str] = []
    
    class Config:
        from_attributes = True

@router.get("/businesses/{business_id}/products", response_model=List[ProductResponse])
async def get_products(business_id: int, db: Session = Depends(get_database)):
    """Obtiene todos los productos de un negocio"""
    # Verificar que el negocio existe
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    products = db.query(Product).filter(Product.business_id == business_id).all()
    return products

@router.post("/businesses/{business_id}/products", response_model=ProductResponse)
async def create_product(business_id: int, product_data: ProductCreate, db: Session = Depends(get_database)):
    """Crea un nuevo producto"""
    # Verificar que el negocio existe
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    # Verificar SKU único si se proporciona
    if product_data.sku:
        existing_sku = db.query(Product).filter(
            Product.business_id == business_id,
            Product.sku == product_data.sku
        ).first()
        if existing_sku:
            raise HTTPException(status_code=400, detail="SKU ya existe para este negocio")
    
    # Crear producto
    product = Product(
        name=product_data.name,
        price=product_data.price,
        description=product_data.description,
        sku=product_data.sku,
        tags=product_data.tags,
        keywords=product_data.keywords,
        business_id=business_id
    )
    
    db.add(product)
    db.commit()
    db.refresh(product)
    
    return product

@router.delete("/businesses/{business_id}/products/{product_id}")
async def delete_product(business_id: int, product_id: int, db: Session = Depends(get_database)):
    """Elimina un producto"""
    product = db.query(Product).filter(
        Product.id == product_id,
        Product.business_id == business_id
    ).first()
    
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    
    db.delete(product)
    db.commit()
    
    return {"message": "Producto eliminado exitosamente"}