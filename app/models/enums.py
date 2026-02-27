"""
Enums compartidos entre múltiples modelos.

Este archivo centraliza enums que son usados por varios modelos
para evitar duplicación y mantener consistencia.
"""

import enum


class Currency(enum.Enum):
    """Monedas soportadas para dualidad monetaria CUP/USD"""
    USD = "USD"  # Dólar estadounidense
    CUP = "CUP"  # Peso cubano
