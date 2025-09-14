from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os
import logging

router = APIRouter()

# Configurar logging
logger = logging.getLogger(__name__)

# Obtener la ruta del directorio static de forma más robusta
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
STATIC_DIR = os.path.join(APP_DIR, "static")

@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp():
    """
    Sirve la Telegram Web App principal
    """
    webapp_path = os.path.join(STATIC_DIR, "webapp", "index.html")
    
    # Debug: imprimir rutas para diagnóstico
    logger.info(f"CURRENT_DIR: {CURRENT_DIR}")
    logger.info(f"APP_DIR: {APP_DIR}")
    logger.info(f"STATIC_DIR: {STATIC_DIR}")
    logger.info(f"Buscando webapp en: {webapp_path}")
    logger.info(f"¿Existe el archivo?: {os.path.exists(webapp_path)}")
    
    try:
        with open(webapp_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        
        logger.info(f"Archivo leído exitosamente, tamaño: {len(html_content)} caracteres")
        return HTMLResponse(content=html_content)
        
    except FileNotFoundError:
        logger.info(f"Archivo no encontrado: {webapp_path}")
        # Listar contenido del directorio para debug
        try:
            static_contents = os.listdir(STATIC_DIR)
            logger.info(f"Contenido de {STATIC_DIR}: {static_contents}")
            
            webapp_dir = os.path.join(STATIC_DIR, "webapp")
            if os.path.exists(webapp_dir):
                webapp_contents = os.listdir(webapp_dir)
                logger.info(f"Contenido de {webapp_dir}: {webapp_contents}")
        except Exception as e:
            logger.info(f"Error listando directorios: {e}")
            
        return HTMLResponse(
            content="<h1>Error: Webapp no encontrada</h1><p>Revisa los logs del servidor para más detalles</p>", 
            status_code=404
        )
    except Exception as e:
        logger.info(f"Error leyendo archivo: {e}")
        return HTMLResponse(
            content=f"<h1>Error interno: {str(e)}</h1>", 
            status_code=500
        )

@router.get("/webapp/health")
async def webapp_health():
    """
    Endpoint de salud para la webapp
    """
    return {"status": "ok", "app": "Business Manager TWA"}