from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
import os

router = APIRouter()

@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp():
    """Sirve la Telegram Web App para gestión de productos"""
    try:
        # Leer el archivo HTML de la Web App
        webapp_path = os.path.join(os.path.dirname(__file__), "..", "..", "static", "webapp.html")
        
        # Si no existe el archivo, devolver el HTML directamente
        webapp_html = """
        <!DOCTYPE html>
        <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Gestión de Productos</title>
            <script src="https://telegram.org/js/telegram-web-app.js"></script>
            <!-- CSS y JavaScript van aquí - usar el código HTML de arriba -->
        </head>
        <body>
            <!-- Contenido de la Web App -->
        </body>
        </html>
        """
        
        return HTMLResponse(content=webapp_html)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al cargar la Web App: {str(e)}")