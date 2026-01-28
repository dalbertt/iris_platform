"""
Servicio de gestión de assets de negocio (logos, banners, etc.)
Fase 3: Sistema de Imágenes - UI Redesign

Funciones:
- Validación de archivos de imagen
- Almacenamiento local (MVP) en app/static/uploads/
- Generación de thumbnails con Pillow
- Limpieza de archivos antiguos
"""
import os
import uuid
import logging
from pathlib import Path
from typing import Optional, Tuple, Literal
from PIL import Image
from fastapi import UploadFile, HTTPException

_logger = logging.getLogger(__name__)

# Configuración de assets
# 🆕 Usar volumen persistente montado en /app/uploads
UPLOAD_DIR = Path("/app/uploads")
MAX_FILE_SIZE_MB = 5  # 5MB máximo
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

# Especificaciones por tipo de asset
ASSET_SPECS = {
    "logo": {
        "max_dimension": 512,  # 512x512px
        "thumbnail_size": (128, 128),
        "description": "Logo principal (512x512px)"
    },
    "logo_small": {
        "max_dimension": 64,  # 64x64px
        "thumbnail_size": (32, 32),
        "description": "Logo pequeño para favicon (64x64px)"
    },
    "banner": {
        "max_width": 1920,
        "max_height": 400,
        "thumbnail_size": (768, 200),
        "description": "Banner de header (1920x400px)"
    },
    "favicon": {
        "max_dimension": 32,  # 32x32px
        "thumbnail_size": None,  # No necesita thumbnail
        "description": "Favicon (32x32px)"
    }
}


class AssetStorageService:
    """Servicio para gestión de almacenamiento de assets"""
    
    @staticmethod
    def _ensure_upload_directory(business_id: int) -> Path:
        """Crea el directorio de uploads para un negocio si no existe"""
        business_dir = UPLOAD_DIR / f"business_{business_id}"
        business_dir.mkdir(parents=True, exist_ok=True)
        return business_dir
    
    @staticmethod
    def _validate_file_extension(filename: str) -> None:
        """Valida la extensión del archivo"""
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Extensión de archivo no permitida. Permitidas: {', '.join(ALLOWED_EXTENSIONS)}"
            )
    
    @staticmethod
    def _validate_file_size(file: UploadFile) -> None:
        """Valida el tamaño del archivo"""
        # Mover al inicio del archivo
        file.file.seek(0, 2)  # Seek to end
        file_size = file.file.tell()
        file.file.seek(0)  # Reset to beginning
        
        max_size_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
        if file_size > max_size_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"Archivo demasiado grande. Máximo: {MAX_FILE_SIZE_MB}MB"
            )
    
    @staticmethod
    def _validate_image_content(image: Image.Image, asset_type: str) -> None:
        """Valida dimensiones de la imagen según el tipo de asset"""
        specs = ASSET_SPECS.get(asset_type)
        if not specs:
            raise HTTPException(status_code=400, detail=f"Tipo de asset desconocido: {asset_type}")
        
        width, height = image.size
        
        # Validar dimensiones máximas
        if asset_type in ["logo", "logo_small", "favicon"]:
            max_dim = specs["max_dimension"]
            if width > max_dim * 2 or height > max_dim * 2:
                raise HTTPException(
                    status_code=400,
                    detail=f"Imagen demasiado grande para {asset_type}. Máximo recomendado: {max_dim}x{max_dim}px"
                )
        elif asset_type == "banner":
            if width > specs["max_width"] * 1.5 or height > specs["max_height"] * 1.5:
                raise HTTPException(
                    status_code=400,
                    detail=f"Banner demasiado grande. Máximo recomendado: {specs['max_width']}x{specs['max_height']}px"
                )
    
    @staticmethod
    def _resize_image(
        image: Image.Image,
        asset_type: str
    ) -> Image.Image:
        """Redimensiona imagen según especificaciones del tipo de asset"""
        specs = ASSET_SPECS.get(asset_type)
        if not specs:
            return image
        
        width, height = image.size
        
        if asset_type in ["logo", "logo_small", "favicon"]:
            max_dim = specs["max_dimension"]
            if width > max_dim or height > max_dim:
                # Mantener aspect ratio, limitar dimensión más grande
                if width > height:
                    new_width = max_dim
                    new_height = int((max_dim / width) * height)
                else:
                    new_height = max_dim
                    new_width = int((max_dim / height) * width)
                image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        elif asset_type == "banner":
            max_width = specs["max_width"]
            max_height = specs["max_height"]
            if width > max_width or height > max_height:
                # Mantener aspect ratio
                ratio = min(max_width / width, max_height / height)
                new_width = int(width * ratio)
                new_height = int(height * ratio)
                image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        return image
    
    @staticmethod
    def _create_thumbnail(
        image: Image.Image,
        thumbnail_size: Tuple[int, int]
    ) -> Image.Image:
        """Crea thumbnail de una imagen"""
        thumbnail = image.copy()
        thumbnail.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
        return thumbnail
    
    @staticmethod
    def _generate_unique_filename(original_filename: str, asset_type: str) -> str:
        """Genera nombre único para archivo"""
        ext = Path(original_filename).suffix.lower()
        unique_id = uuid.uuid4().hex[:8]
        return f"{asset_type}_{unique_id}{ext}"
    
    @staticmethod
    async def save_asset(
        business_id: int,
        file: UploadFile,
        asset_type: Literal["logo", "logo_small", "banner", "favicon"]
    ) -> dict:
        """
        Guarda un asset de negocio y genera thumbnail si es necesario
        
        Returns:
            dict con url, thumbnail_url, file_size, dimensions
        """
        try:
            # Validaciones de archivo
            AssetStorageService._validate_file_extension(file.filename)
            AssetStorageService._validate_file_size(file)
            
            # Validar tipo MIME
            if file.content_type not in ALLOWED_MIME_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail=f"Tipo de contenido no permitido: {file.content_type}"
                )
            
            # Leer archivo en memoria
            contents = await file.read()
            
            # Abrir imagen con Pillow
            image = Image.open(file.file)
            
            # Validar contenido de imagen
            AssetStorageService._validate_image_content(image, asset_type)
            
            # Redimensionar si es necesario
            image = AssetStorageService._resize_image(image, asset_type)
            
            # Convertir a RGB si es necesario (para JPEGs)
            if image.mode in ("RGBA", "P"):
                # Crear fondo blanco para transparencias
                background = Image.new("RGB", image.size, (255, 255, 255))
                if image.mode == "RGBA":
                    background.paste(image, mask=image.split()[3])  # Alpha channel como mask
                else:
                    background.paste(image)
                image = background
            
            # Crear directorio de negocio
            business_dir = AssetStorageService._ensure_upload_directory(business_id)
            
            # Generar nombre único
            filename = AssetStorageService._generate_unique_filename(file.filename, asset_type)
            file_path = business_dir / filename
            
            # Guardar imagen principal
            image.save(file_path, optimize=True, quality=90)
            
            # Obtener dimensiones finales
            width, height = image.size
            
            # Generar thumbnail si aplica
            thumbnail_url = None
            specs = ASSET_SPECS[asset_type]
            if specs.get("thumbnail_size"):
                thumbnail = AssetStorageService._create_thumbnail(image, specs["thumbnail_size"])
                thumbnail_filename = f"{asset_type}_thumb_{uuid.uuid4().hex[:8]}.jpg"
                thumbnail_path = business_dir / thumbnail_filename
                thumbnail.save(thumbnail_path, optimize=True, quality=85)
                # 🆕 URL para servir desde /uploads (volumen Docker)
                thumbnail_url = f"/uploads/business_{business_id}/{thumbnail_filename}"
            
            # URL relativa para servir vía FastAPI
            # 🆕 URL para servir desde /uploads (volumen Docker)
            url = f"/uploads/business_{business_id}/{filename}"
            
            _logger.info(f"Asset guardado: {url} ({width}x{height}px)")
            
            return {
                "url": url,
                "thumbnail_url": thumbnail_url,
                "file_size": len(contents),
                "dimensions": {"width": width, "height": height}
            }
            
        except HTTPException:
            raise
        except Exception as e:
            _logger.error(f"Error guardando asset: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error procesando imagen: {str(e)}")
    
    @staticmethod
    def delete_asset(business_id: int, url: str) -> bool:
        """
        Elimina un asset y su thumbnail si existe
        
        Args:
            business_id: ID del negocio
            url: URL del asset (ej: "/static/uploads/business_1/logo_abc123.png")
        
        Returns:
            True si se eliminó correctamente
        """
        try:
            # Extraer filename de la URL
            path_parts = Path(url).parts
            # 🆕 Validar nueva estructura de URL: /uploads/business_{id}/{filename}
            if len(path_parts) < 3 or path_parts[1] != "uploads":
                raise HTTPException(status_code=400, detail="URL de asset inválida")
            
            filename = path_parts[-1]
            business_dir = UPLOAD_DIR / f"business_{business_id}"
            file_path = business_dir / filename
            
            # Eliminar archivo principal
            if file_path.exists():
                file_path.unlink()
                _logger.info(f"Asset eliminado: {file_path}")
            
            # Buscar y eliminar thumbnail asociado
            # El thumbnail tiene el patrón: {asset_type}_thumb_{uuid}.jpg
            asset_type = filename.split("_")[0]  # Extraer tipo (logo, banner, etc.)
            for thumb_file in business_dir.glob(f"{asset_type}_thumb_*.jpg"):
                thumb_file.unlink()
                _logger.info(f"Thumbnail eliminado: {thumb_file}")
            
            return True
            
        except Exception as e:
            _logger.error(f"Error eliminando asset: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error eliminando asset: {str(e)}")
    
    @staticmethod
    def cleanup_business_assets(business_id: int) -> None:
        """Elimina todos los assets de un negocio (para cuando se elimina el negocio)"""
        try:
            business_dir = UPLOAD_DIR / f"business_{business_id}"
            if business_dir.exists():
                for file_path in business_dir.iterdir():
                    file_path.unlink()
                business_dir.rmdir()
                _logger.info(f"Assets del negocio {business_id} eliminados")
        except Exception as e:
            _logger.error(f"Error limpiando assets del negocio {business_id}: {str(e)}")
