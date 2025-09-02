from fastapi import APIRouter
from app.database import get_database
from sqlalchemy.orm import Session
from fastapi import Depends

router = APIRouter()

@router.get("/health")
async def health_check(db: Session = Depends(get_database)):
    try:
        # Verificar conexión a la base de datos
        db.execute("SELECT 1")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}