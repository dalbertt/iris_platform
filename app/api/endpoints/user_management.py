from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from ...database import get_db
from ...models.user import UserRole
from ...services.user_service import UserService
from pydantic import BaseModel

router = APIRouter(prefix="/users", tags=["User Management"])

class PromoteUserRequest(BaseModel):
    telegram_user_id: int
    business_id: int
    role: UserRole
    permissions: List[str] = []

@router.post("/promote")
def promote_user(
    request: PromoteUserRequest,
    db: Session = Depends(get_db)
):
    """Promociona un usuario a un rol específico"""
    user = UserService.promote_user(
        db=db,
        telegram_user_id=request.telegram_user_id,
        business_id=request.business_id,
        new_role=request.role,
        permissions=request.permissions
    )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )
    
    return {"message": f"Usuario promocionado a {request.role.value}"}