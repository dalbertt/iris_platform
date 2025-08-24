from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_database
from ...models.user import UserRole
from ...services.user_service import UserService
from pydantic import BaseModel

router = APIRouter(prefix="/users", tags=["User Management"])

class PromoteUserRequest(BaseModel):
    telegram_username: str
    business_id: int
    role: UserRole
    permissions: List[str] = []

@router.post("/promote")
def promote_user(
    request: PromoteUserRequest,
    db: Session = Depends(get_database)
):
    """Promociona un usuario a un rol específico"""
    user = UserService.promote_user(
        db=db,
        telegram_username=request.telegram_username,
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