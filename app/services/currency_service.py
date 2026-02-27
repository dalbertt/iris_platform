"""
Currency Service - Gestión de conversión de monedas CUP/USD
Responsabilidades:
- Conversión entre CUP y USD
- Formateo de precios con símbolo correcto
- Validación de tasas de cambio
"""

import logging
from decimal import Decimal
from typing import Dict
from app.models.enums import Currency

_logger = logging.getLogger(__name__)


class CurrencyService:
    """Servicio de gestión de conversión de monedas para dualidad CUP/USD"""
    
    # Rangos válidos para tasa de cambio (prevenir errores de entrada)
    MIN_EXCHANGE_RATE = Decimal('50.00')
    MAX_EXCHANGE_RATE = Decimal('1000.00')
    
    @staticmethod
    def convert(
        amount: Decimal,
        from_currency: Currency,
        to_currency: Currency,
        exchange_rate_cup_per_usd: Decimal
    ) -> Decimal:
        """
        Convierte monto entre CUP y USD.
        
        Args:
            amount: Monto a convertir
            from_currency: Moneda origen
            to_currency: Moneda destino
            exchange_rate_cup_per_usd: Tasa CUP/USD (ej: 410.00 = 1 USD = 410 CUP)
        
        Returns:
            Monto convertido, redondeado a 2 decimales
            
        Raises:
            ValueError: Si la conversión no es soportada o la tasa es inválida
        
        Examples:
            >>> convert(Decimal('10.00'), Currency.USD, Currency.CUP, Decimal('410.00'))
            Decimal('4100.00')  # $10 USD = 4100 CUP
            
            >>> convert(Decimal('500.00'), Currency.CUP, Currency.USD, Decimal('410.00'))
            Decimal('1.22')  # 500 CUP = $1.22 USD
        """
        
        # Validar tasa de cambio
        if not CurrencyService.is_valid_exchange_rate(exchange_rate_cup_per_usd):
            raise ValueError(
                f"Tasa de cambio inválida: {exchange_rate_cup_per_usd}. "
                f"Debe estar entre {CurrencyService.MIN_EXCHANGE_RATE} y {CurrencyService.MAX_EXCHANGE_RATE}"
            )
        
        # Si las monedas son iguales, no convertir
        if from_currency == to_currency:
            return amount.quantize(Decimal('0.01'))
        
        # USD → CUP: multiplicar por tasa
        if from_currency == Currency.USD and to_currency == Currency.CUP:
            converted = amount * exchange_rate_cup_per_usd
            _logger.debug(f"Conversión USD→CUP: ${amount} × {exchange_rate_cup_per_usd} = {converted} CUP")
            return converted.quantize(Decimal('0.01'))
        
        # CUP → USD: dividir por tasa
        if from_currency == Currency.CUP and to_currency == Currency.USD:
            converted = amount / exchange_rate_cup_per_usd
            _logger.debug(f"Conversión CUP→USD: {amount} CUP ÷ {exchange_rate_cup_per_usd} = ${converted}")
            return converted.quantize(Decimal('0.01'))
        
        raise ValueError(f"Conversión no soportada: {from_currency.value} → {to_currency.value}")
    
    @staticmethod
    def format_price(amount: Decimal, currency: Currency) -> str:
        """
        Formatea precio con símbolo correcto.
        
        Args:
            amount: Monto a formatear
            currency: Moneda del monto
        
        Returns:
            String formateado (ej: "$25.00" o "500.00 CUP")
        
        Examples:
            >>> format_price(Decimal('25.50'), Currency.USD)
            '$25.50'
            
            >>> format_price(Decimal('500.00'), Currency.CUP)
            '500.00 CUP'
        """
        if currency == Currency.USD:
            return f"${amount:.2f}"
        else:  # CUP
            return f"{amount:.2f} CUP"
    
    @staticmethod
    def is_valid_exchange_rate(rate: Decimal) -> bool:
        """
        Valida que la tasa de cambio esté en un rango razonable.
        
        Args:
            rate: Tasa de cambio a validar
        
        Returns:
            True si la tasa es válida, False en caso contrario
        """
        return CurrencyService.MIN_EXCHANGE_RATE <= rate <= CurrencyService.MAX_EXCHANGE_RATE
    
    @staticmethod
    def calculate_mixed_total(
        items_by_currency: Dict[Currency, Decimal],
        target_currency: Currency,
        exchange_rate_cup_per_usd: Decimal
    ) -> Decimal:
        """
        Calcula total unificado de montos en diferentes monedas.
        
        Útil para calcular totales de pedidos con productos/servicios en diferentes monedas.
        
        Args:
            items_by_currency: Dict con montos por moneda (ej: {Currency.USD: 45.00, Currency.CUP: 1000.00})
            target_currency: Moneda final del total
            exchange_rate_cup_per_usd: Tasa de cambio a usar
        
        Returns:
            Total unificado en target_currency
            
        Examples:
            >>> calculate_mixed_total(
            ...     {Currency.USD: Decimal('20.00'), Currency.CUP: Decimal('1000.00')},
            ...     Currency.USD,
            ...     Decimal('100.00')
            ... )
            Decimal('30.00')  # $20 + (1000 CUP ÷ 100) = $30
        """
        total = Decimal('0.00')
        
        for currency, amount in items_by_currency.items():
            converted = CurrencyService.convert(
                amount=amount,
                from_currency=currency,
                to_currency=target_currency,
                exchange_rate_cup_per_usd=exchange_rate_cup_per_usd
            )
            total += converted
            
            _logger.debug(
                f"Sumando {CurrencyService.format_price(amount, currency)} → "
                f"{CurrencyService.format_price(converted, target_currency)}"
            )
        
        return total.quantize(Decimal('0.01'))
    
    @staticmethod
    def get_currency_symbol(currency: Currency) -> str:
        """
        Obtiene el símbolo de la moneda.
        
        Args:
            currency: Moneda
        
        Returns:
            Símbolo de la moneda
        """
        return "$" if currency == Currency.USD else "CUP"
