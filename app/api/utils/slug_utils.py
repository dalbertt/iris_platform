"""
Utilidades para generación de slugs
"""
import re
import unicodedata
from sqlalchemy.orm import Session
from typing import Optional


def generate_slug(text: str, max_length: int = 100) -> str:
    """
    Genera un slug a partir de un texto (estilo Instagram).
    - Todo en minúsculas
    - Sin espacios (todo pegado)
    - Sin caracteres especiales
    - Sin tildes
    
    Ejemplos:
        "Peluquería María" -> "peluqueriamaria"
        "Café & Bistró" -> "cafebistro"
        "Salón Odalis" -> "salonodalis"
    """
    # Normalizar unicode (eliminar tildes)
    text = unicodedata.normalize('NFKD', text)
    text = text.encode('ASCII', 'ignore').decode('ASCII')
    
    # Convertir a minúsculas
    text = text.lower()
    
    # Eliminar todos los caracteres que no sean letras o números
    text = re.sub(r'[^a-z0-9]+', '', text)
    
    # Limitar longitud
    text = text[:max_length]
    
    return text if text else "business"


def ensure_unique_slug(base_slug: str, business_id: Optional[int], db: Session) -> str:
    """
    Asegura que el slug sea único en la base de datos.
    Si existe, agrega un número al final (2, 3, etc.)
    
    Args:
        base_slug: Slug base generado
        business_id: ID del negocio (None si es nuevo, para excluir en query)
        db: Sesión de base de datos
    
    Returns:
        Slug único garantizado
    """
    from app.models import Business
    
    slug = base_slug
    counter = 1
    
    while True:
        # Verificar si existe
        query = db.query(Business).filter(Business.slug == slug)
        
        # Si estamos editando, excluir el negocio actual
        if business_id is not None:
            query = query.filter(Business.id != business_id)
        
        existing = query.first()
        
        if not existing:
            return slug
        
        # Si existe, agregar número (sin guión)
        counter += 1
        slug = f"{base_slug}{counter}"


def validate_slug_format(slug: str) -> bool:
    """
    Valida que un slug tenga el formato correcto (estilo Instagram).
    - Solo minúsculas y números
    - Sin espacios ni caracteres especiales
    - Longitud entre 3 y 100 caracteres
    """
    if not slug or len(slug) < 3 or len(slug) > 100:
        return False
    
    # Patrón: solo letras minúsculas y números
    pattern = r'^[a-z0-9]+$'
    return bool(re.match(pattern, slug))
