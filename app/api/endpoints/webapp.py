from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os

router = APIRouter()

# Obtener la ruta del directorio static
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")

@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp():
    """
    Sirve la Telegram Web App principal
    """
    webapp_path = os.path.join(STATIC_DIR, "webapp", "index.html")
    
    try:
        with open(webapp_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(
            content="<h1>Error: Webapp no encontrada</h1>", 
            status_code=404
        )

@router.get("/webapp/health")
async def webapp_health():
    """
    Endpoint de salud para la webapp
    """
    return {"status": "ok", "app": "Business Manager TWA"}