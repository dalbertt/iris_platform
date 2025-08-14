# Ejemplos de cómo se verían los productos con atributos JSONB

# Ejemplo 1: Camiseta
camiseta_data = {
    "name": "Camiseta Básica",
    "description": "Camiseta de algodón 100% para uso diario",
    "price": 25.99,
    "attributes": {
        "talla": "M",
        "color": "Azul",
        "material": "Algodón 100%",
        "genero": "Unisex",
        "cuidado": ["Lavar a máquina", "No usar blanqueador"]
    },
    "variants": [
        {
            "sku": "CAM-AZUL-S",
            "attributes": {"talla": "S", "color": "Azul"},
            "stock_quantity": 10
        },
        {
            "sku": "CAM-AZUL-M", 
            "attributes": {"talla": "M", "color": "Azul"},
            "stock_quantity": 15
        },
        {
            "sku": "CAM-ROJA-M",
            "attributes": {"talla": "M", "color": "Rojo"},
            "stock_quantity": 8
        }
    ],
    "tags": ["ropa", "casual", "algodón"],
    "keywords": ["camiseta", "remera", "playera", "básica"]
}

# Ejemplo 2: Servicio de consultoría
consultoria_data = {
    "name": "Consultoría Empresarial",
    "description": "Asesoramiento estratégico para empresas",
    "price": 150.00,
    "attributes": {
        "duracion": "2 horas",
        "modalidad": "Virtual",
        "incluye": ["Análisis inicial", "Propuesta de mejoras", "Seguimiento"],
        "experiencia_requerida": "Mínimo 5 años",
        "sectores": ["Tecnología", "Retail", "Manufactura"]
    },
    "tags": ["servicio", "consultoría", "estrategia"],
    "keywords": ["asesoría", "consulta", "estrategia", "empresa"]
}

# Ejemplo 3: Pizza (restaurante)
pizza_data = {
    "name": "Pizza Margherita",
    "description": "Pizza clásica con tomate, mozzarella y albahaca",
    "price": 18.50,
    "attributes": {
        "tamaño": "Mediana",
        "masa": "Tradicional",
        "ingredientes": ["Tomate", "Mozzarella", "Albahaca", "Aceite de oliva"],
        "calorias": 320,
        "vegetariana": True,
        "picante": False,
        "tiempo_preparacion": "15-20 minutos"
    },
    "variants": [
        {
            "sku": "PIZ-MAR-PEQ",
            "attributes": {"tamaño": "Pequeña"},
            "price": 14.50
        },
        {
            "sku": "PIZ-MAR-GRA", 
            "attributes": {"tamaño": "Grande"},
            "price": 22.50
        }
    ],
    "tags": ["pizza", "vegetariana", "italiana"],
    "keywords": ["margherita", "margarita", "pizza", "queso", "tomate"]
}