"""
Servicio de gestión de assets de negocio (logos, banners, etc.)
Fase 3: Sistema de Imágenes - UI Redesign

Funciones:
- Validación de archivos de imagen
- Almacenamiento local (MVP) en app/static/uploads/
- Generación de thumbnails con Pillow
- Limpieza de archivos antiguos
"""
import io
import uuid
import logging
from pathlib import Path
from typing import Tuple, Literal
from PIL import Image
from fastapi import UploadFile, HTTPException

_logger = logging.getLogger(__name__)

# Configuración de assets
# 🆕 Usar volumen persistente montado en /app/uploads
UPLOAD_DIR = Path("/app/uploads")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

# Cap de almacenamiento: reducir a 2048px si la imagen es más grande
LOGO_MAX_STORAGE_PX = 2048

# Especificaciones por tipo de asset
ASSET_SPECS = {
    "logo": {
        "max_file_size_mb": 10,
        "max_aspect_ratio": 1.5,     # ancho/alto ≤ 1.5 (logo cuadrado o casi)
        "max_storage_px": LOGO_MAX_STORAGE_PX,
        "description": "Logo del negocio (cuadrado, ≤10MB)"
    },
    "cover": {
        "max_file_size_mb": 10,
        "min_width": 1200,           # mínimo para OG image
        "min_height": 630,           # mínimo para OG image
        "max_storage_width": 1920,
        "description": "Imagen de portada (≥1200x630px, paisaje)"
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
    def _validate_file_size_bytes(contents: bytes, max_mb: int) -> None:
        """Valida el tamaño del archivo ya leído"""
        max_size_bytes = max_mb * 1024 * 1024
        if len(contents) > max_size_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"Archivo demasiado grande. Máximo: {max_mb}MB"
            )

    @staticmethod
    def _generate_logo_variants(image: Image.Image, business_id: int) -> dict:
        """Genera todas las variantes del logo desde la imagen original."""
        business_dir = AssetStorageService._ensure_upload_directory(business_id)
        unique_id = uuid.uuid4().hex[:8]
        urls = {}

        # Convertir modo P (paleta) a RGBA para preservar transparencia
        if image.mode == "P":
            image = image.convert("RGBA")

        # Cap de almacenamiento: reducir a 2048px si es más grande
        if max(image.size) > LOGO_MAX_STORAGE_PX:
            image = image.copy()
            image.thumbnail((LOGO_MAX_STORAGE_PX, LOGO_MAX_STORAGE_PX), Image.Resampling.LANCZOS)

        # Variantes PNG — preservar canal alfa si existe
        for name, size in [("main", 512), ("pwa512", 512), ("pwa192", 192), ("apple", 180), ("small", 128), ("favicon", 32)]:
            variant = image.copy()
            variant.thumbnail((size, size), Image.Resampling.LANCZOS)
            fname = f"logo_{name}_{unique_id}.png"
            variant.save(business_dir / fname, "PNG", optimize=True)
            urls[name] = f"/uploads/business_{business_id}/{fname}"

        urls["logo"] = urls.pop("main")

        # Favicon ICO — aplanar a fondo blanco (ICO no soporta alfa bien en todos los OS)
        ico_base = image.copy()
        if ico_base.mode == "RGBA":
            background = Image.new("RGB", ico_base.size, (255, 255, 255))
            background.paste(ico_base, mask=ico_base.split()[3])
            ico_base = background
        elif ico_base.mode != "RGB":
            ico_base = ico_base.convert("RGB")

        ico_path = business_dir / f"favicon_{unique_id}.ico"
        ico_base.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
        urls["favicon_ico"] = f"/uploads/business_{business_id}/favicon_{unique_id}.ico"

        return urls

    @staticmethod
    async def generate_logo_with_variants(business_id: int, file: UploadFile) -> dict:
        """
        Valida el logo, genera todas las variantes y retorna sus URLs.

        Returns:
            dict con claves: logo, small, favicon (PNG 32x32), favicon_ico,
            pwa512, pwa192, apple
        """
        try:
            AssetStorageService._validate_file_extension(file.filename)

            if file.content_type not in ALLOWED_MIME_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail=f"Tipo de contenido no permitido: {file.content_type}"
                )

            contents = await file.read()
            specs = ASSET_SPECS["logo"]
            AssetStorageService._validate_file_size_bytes(contents, specs["max_file_size_mb"])

            image = Image.open(io.BytesIO(contents))
            width, height = image.size

            # Validar aspect ratio (debe ser cuadrado o casi cuadrado)
            ratio = max(width, height) / min(width, height)
            if ratio > specs["max_aspect_ratio"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"El logo debe ser cuadrado o casi cuadrado (máximo 1.5:1). "
                           f"La imagen subida tiene ratio {ratio:.2f}:1."
                )

            urls = AssetStorageService._generate_logo_variants(image, business_id)
            _logger.info(f"Logo con variantes generado para negocio {business_id}")
            return urls

        except HTTPException:
            raise
        except Exception as e:
            _logger.error(f"Error generando variantes de logo: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error procesando imagen: {str(e)}")

    @staticmethod
    async def save_cover(business_id: int, file: UploadFile) -> dict:
        """
        Valida y guarda la imagen de portada (≥1200x630, landscape).

        Returns:
            dict con url, file_size, dimensions
        """
        try:
            AssetStorageService._validate_file_extension(file.filename)

            if file.content_type not in ALLOWED_MIME_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail=f"Tipo de contenido no permitido: {file.content_type}"
                )

            contents = await file.read()
            specs = ASSET_SPECS["cover"]
            AssetStorageService._validate_file_size_bytes(contents, specs["max_file_size_mb"])

            image = Image.open(io.BytesIO(contents))
            width, height = image.size

            if width < specs["min_width"] or height < specs["min_height"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"La imagen de portada debe ser al menos {specs['min_width']}x{specs['min_height']}px. "
                           f"La imagen subida es {width}x{height}px."
                )

            if width < height:
                raise HTTPException(
                    status_code=400,
                    detail="La imagen de portada debe ser horizontal (paisaje)."
                )

            # Cap de almacenamiento: reducir si supera max_storage_width
            if width > specs["max_storage_width"]:
                ratio = specs["max_storage_width"] / width
                image = image.resize(
                    (specs["max_storage_width"], int(height * ratio)),
                    Image.Resampling.LANCZOS
                )
                width, height = image.size

            # Convertir a RGB si es necesario
            if image.mode in ("RGBA", "P"):
                background = Image.new("RGB", image.size, (255, 255, 255))
                if image.mode == "RGBA":
                    background.paste(image, mask=image.split()[3])
                else:
                    background.paste(image)
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")

            business_dir = AssetStorageService._ensure_upload_directory(business_id)
            unique_id = uuid.uuid4().hex[:8]
            fname = f"cover_{unique_id}.jpg"
            image.save(business_dir / fname, "JPEG", optimize=True, quality=90)

            url = f"/uploads/business_{business_id}/{fname}"
            _logger.info(f"Cover guardado: {url} ({width}x{height}px)")

            return {
                "url": url,
                "file_size": len(contents),
                "dimensions": {"width": width, "height": height}
            }

        except HTTPException:
            raise
        except Exception as e:
            _logger.error(f"Error guardando cover: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error procesando imagen: {str(e)}")

    @staticmethod
    def delete_asset(business_id: int, url: str) -> bool:
        """
        Elimina un asset del filesystem.

        Args:
            business_id: ID del negocio
            url: URL del asset (ej: "/uploads/business_1/logo_main_abc123.png")

        Returns:
            True si se eliminó correctamente
        """
        try:
            path_parts = Path(url).parts
            if len(path_parts) < 3 or path_parts[1] != "uploads":
                raise HTTPException(status_code=400, detail="URL de asset inválida")

            filename = path_parts[-1]
            business_dir = UPLOAD_DIR / f"business_{business_id}"
            file_path = business_dir / filename

            if file_path.exists():
                file_path.unlink()
                _logger.info(f"Asset eliminado: {file_path}")

            return True

        except HTTPException:
            raise
        except Exception as e:
            _logger.error(f"Error eliminando asset: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error eliminando asset: {str(e)}")

    @staticmethod
    def delete_logo_variants(business_id: int, logo_url: str) -> None:
        """Elimina el logo principal y todas sus variantes generadas automáticamente."""
        try:
            # Extraer el unique_id del nombre del archivo logo principal
            # Formato: /uploads/business_{id}/logo_main_{unique_id}.png
            filename = Path(logo_url).name
            parts = filename.split("_")
            if len(parts) >= 3:
                unique_id = parts[-1].replace(".png", "")
                business_dir = UPLOAD_DIR / f"business_{business_id}"
                # Eliminar todas las variantes con ese unique_id
                for variant_file in business_dir.glob(f"*_{unique_id}.*"):
                    variant_file.unlink()
                    _logger.info(f"Variante de logo eliminada: {variant_file}")
            else:
                # Fallback: eliminar solo el archivo indicado
                AssetStorageService.delete_asset(business_id, logo_url)
        except Exception as e:
            _logger.warning(f"Error eliminando variantes de logo: {str(e)}")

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
