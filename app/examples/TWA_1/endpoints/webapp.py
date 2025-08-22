from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os

router = APIRouter()

@router.get("/product-form", response_class=HTMLResponse)
async def product_form():
    """Sirve el formulario de productos como Telegram Web App"""
    html_path = os.path.join(os.path.dirname(__file__), "../../static/product_form.html")
    with open(html_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content)

@router.get("/business/{business_id}/product-form", response_class=HTMLResponse)
async def business_product_form(business_id: int):
    """Formulario específico para un negocio"""
    html_path = os.path.join(os.path.dirname(__file__), "../../static/product_form.html")
    with open(html_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    # Puedes inyectar el business_id en el HTML si es necesario
    html_content = html_content.replace("<!-- BUSINESS_ID -->", f"<script>const BUSINESS_ID = {business_id};</script>")
    return HTMLResponse(content=html_content)