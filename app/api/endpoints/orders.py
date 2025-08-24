from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_database
from ...models.order import Order
from ...models.business import Business

router = APIRouter(prefix="/orders", tags=["orders"])

@router.get("/", response_model=List[dict])
async def get_business_orders(
    business_id: int,
    status_filter: str = None,
    db: Session = Depends(get_database),
):
    """Obtiene órdenes de un negocio"""
    query = db.query(Order).filter(Order.business_id == business_id)
    
    if status_filter:
        query = query.filter(Order.status == status_filter)
    
    orders = query.order_by(Order.created_at.desc()).all()
    
    return [
        {
            "id": order.id,
            "customer_name": order.customer_name,
            "customer_username": order.customer_username,
            "total_amount": order.total_amount,
            "status": order.status,
            "created_at": order.created_at,
            "items": order.order_items
        }
        for order in orders
    ]

@router.put("/{order_id}/status")
async def update_order_status(
    order_id: int,
    new_status: str,
    db: Session = Depends(get_database),
):
    """Actualiza el estado de una orden"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    
    order.status = new_status
    db.commit()
    
    return {"message": "Estado actualizado correctamente"}