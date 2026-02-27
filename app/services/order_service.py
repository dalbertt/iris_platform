"""
Order Service - Gestión integral de órdenes/pedidos
Responsabilidades:
- CRUD completo de órdenes
- Validación de productos y disponibilidad
- Cálculo de totales (subtotal + entrega)
- Gestión de estados de órdenes
- Notificaciones al negocio
"""

import logging
from datetime import datetime
from typing import List, Optional, Dict, Tuple
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc

from app.models.order import Order, OrderStatus
from app.models.product import Product, ProductStatus
from app.models.business import Business
from app.models.delivery_zone import DeliveryZone
from app.models.enums import Currency
from app.services.delivery_zone_service import DeliveryZoneService
from app.services.currency_service import CurrencyService
from app.schemas.order import OrderCreate, OrderUpdate

_logger = logging.getLogger(__name__)


class OrderService:
    """Servicio de gestión integral de órdenes de productos"""
    
    @staticmethod
    def create_order(order_data: OrderCreate, db: Session) -> Order:
        """
        Crear nueva orden con validaciones completas.
        
        Validaciones:
        1. Negocio existe
        2. Productos existen, pertenecen al negocio y están activos
        3. Si requiere entrega, zona de entrega existe y está activa
        4. Variantes solicitadas existen en los productos
        
        Args:
            order_data: Datos de la orden (productos, cliente, entrega)
            db: Sesión de base de datos
            
        Returns:
            Order creada con todos los cálculos aplicados
            
        Raises:
            ValueError: Si alguna validación falla
        """
        
        # Validar que el negocio existe
        business = db.query(Business).filter(Business.id == order_data.business_id).first()
        if not business:
            raise ValueError(f"Negocio {order_data.business_id} no encontrado")
        
        # Validar y enriquecer items del pedido (con conversión de moneda)
        validated_items, subtotal_by_currency = OrderService._validate_and_calculate_items(
            order_items=order_data.order_items,
            business_id=order_data.business_id,
            db=db
        )
        
        # Convertir subtotal a moneda preferida del negocio
        subtotal_unified = CurrencyService.calculate_mixed_total(
            items_by_currency=subtotal_by_currency,
            target_currency=business.default_currency,
            exchange_rate_cup_per_usd=business.exchange_rate_cup_per_usd
        )
        
        # Calcular costo de entrega
        delivery_cost = Decimal('0.00')
        delivery_cost_unified = Decimal('0.00')
        delivery_zone = None
        delivery_cost_currency = None
        
        if order_data.requires_delivery:
            if not order_data.delivery_zone_name:
                raise ValueError(
                    "Para pedidos con entrega, debe especificar la zona de entrega"
                )
            
            if not order_data.delivery_address:
                raise ValueError(
                    "Para pedidos con entrega, debe proporcionar la dirección de entrega"
                )
            
            # Buscar zona de entrega
            delivery_zone = DeliveryZoneService.find_zone_by_name(
                business_id=order_data.business_id,
                zone_name=order_data.delivery_zone_name,
                db=db
            )
            
            if not delivery_zone:
                raise ValueError(
                    f"Zona de entrega '{order_data.delivery_zone_name}' no encontrada. "
                    f"Zonas disponibles: {OrderService._get_available_zones(order_data.business_id, db)}"
                )
            
            if not delivery_zone.is_active:
                raise ValueError(
                    f"La zona de entrega '{delivery_zone.zone_name}' no está activa actualmente"
                )
            
            delivery_cost = Decimal(str(delivery_zone.delivery_cost))
            delivery_cost_currency = delivery_zone.currency
            
            # Convertir costo de entrega a moneda del negocio
            delivery_cost_unified = CurrencyService.convert(
                amount=delivery_cost,
                from_currency=delivery_zone.currency,
                to_currency=business.default_currency,
                exchange_rate_cup_per_usd=business.exchange_rate_cup_per_usd
            )
        
        # Calcular total unificado en moneda del negocio
        total_amount = subtotal_unified + delivery_cost_unified
        
        # Crear orden con snapshots de moneda
        order = Order(
            business_id=order_data.business_id,
            customer_id=order_data.customer_id,  # FK relacional (preferido)
            customer_chat_id=order_data.customer_chat_id,  # Legacy (opcional)
            customer_name=order_data.customer_name,
            customer_username=order_data.customer_username,
            order_items=validated_items,  # JSON con detalles completos
            total_amount=float(total_amount),
            notes=order_data.notes,
            contact_phone=order_data.contact_phone,
            requires_delivery=order_data.requires_delivery,
            delivery_zone_id=delivery_zone.id if delivery_zone else None,
            delivery_cost=float(delivery_cost) if delivery_cost > 0 else None,
            delivery_address=order_data.delivery_address,
            status=OrderStatus.PENDING.value,
            # 💱 Snapshots de moneda para auditoría
            subtotal_currency=business.default_currency,
            delivery_cost_currency=delivery_cost_currency,
            total_currency=business.default_currency,
            exchange_rate_snapshot=business.exchange_rate_cup_per_usd
        )
        
        db.add(order)
        db.commit()
        db.refresh(order)
        
        _logger.info(
            f"✅ Orden #{order.id} creada para negocio {order_data.business_id}: "
            f"{len(validated_items)} items, subtotal={CurrencyService.format_price(subtotal_unified, business.default_currency)}, "
            f"entrega={CurrencyService.format_price(delivery_cost_unified, business.default_currency)}, "
            f"total={CurrencyService.format_price(total_amount, business.default_currency)} "
            f"(tasa: {business.exchange_rate_cup_per_usd} CUP/USD)"
        )
        
        return order
    
    @staticmethod
    def _validate_and_calculate_items(
        order_items: List[Dict],
        business_id: int,
        db: Session
    ) -> Tuple[List[Dict], Dict[Currency, Decimal]]:
        """
        Valida productos y calcula subtotal por moneda.
        
        Args:
            order_items: Lista de items del pedido
            business_id: ID del negocio
            db: Sesión de base de datos
            
        Returns:
            Tuple[validated_items, subtotal_by_currency]
            validated_items incluye: product_id, product_name, quantity, 
            unit_price, currency, variant_selection, subtotal
            subtotal_by_currency: Dict con totales por moneda
            
        Raises:
            ValueError: Si algún producto no es válido
        """
        
        if not order_items or len(order_items) == 0:
            raise ValueError("El pedido debe contener al menos un producto")
        
        validated_items = []
        subtotal_by_currency = {Currency.USD: Decimal('0.00'), Currency.CUP: Decimal('0.00')}
        
        for item in order_items:
            product_id = item.product_id
            quantity = item.quantity if hasattr(item, 'quantity') else 1
            variant_selection = item.variant_selection if hasattr(item, 'variant_selection') else {}
            
            if not product_id:
                raise ValueError("Cada item debe especificar un product_id")
            
            if quantity <= 0:
                raise ValueError(f"La cantidad debe ser mayor a 0 (producto {product_id})")
            
            # Buscar producto
            product = db.query(Product).filter(
                and_(
                    Product.id == product_id,
                    Product.business_id == business_id
                )
            ).first()
            
            if not product:
                raise ValueError(
                    f"Producto {product_id} no encontrado en este negocio"
                )
            
            # Validar que el producto está activo
            if product.status != ProductStatus.ACTIVE:
                raise ValueError(
                    f"Producto '{product.name}' no está disponible actualmente "
                    f"(estado: {product.status.value})"
                )
            
            # Validar variantes si se especificaron
            if variant_selection and product.variants:
                OrderService._validate_variant_selection(
                    product=product,
                    variant_selection=variant_selection
                )
            
            # Calcular subtotal del item
            unit_price = Decimal(str(product.price))
            item_subtotal = unit_price * Decimal(str(quantity))
            
            # Acumular por moneda
            subtotal_by_currency[product.currency] += item_subtotal
            
            # Agregar item validado con información completa (incluyendo moneda)
            validated_items.append({
                'product_id': product.id,
                'product_name': product.name,
                'quantity': quantity,
                'unit_price': float(unit_price),
                'currency': product.currency.value,  # Guardar moneda del producto
                'variant_selection': variant_selection,
                'subtotal': float(item_subtotal)
            })
        
        return validated_items, subtotal_by_currency
    
    @staticmethod
    def _validate_variant_selection(product: Product, variant_selection: Dict) -> None:
        """
        Valida que la selección de variantes es válida para el producto.
        
        Args:
            product: Producto a validar
            variant_selection: Diccionario con variantes seleccionadas (ej: {"talla": "M", "color": "Rojo"})
            
        Raises:
            ValueError: Si la combinación de variantes no existe
        """
        
        if not product.variants:
            return  # Producto sin variantes, no hay nada que validar
        
        # Los variants están almacenados como JSON array de dicts
        # Ejemplo: [{"talla": "S", "color": "Rojo", "stock": 5}, {"talla": "M", "color": "Azul", "stock": 3}]
        
        available_variants = product.variants
        
        # Verificar que la combinación existe
        variant_found = False
        for variant in available_variants:
            # Verificar si todas las claves seleccionadas coinciden
            match = all(
                variant.get(key) == value 
                for key, value in variant_selection.items()
            )
            if match:
                variant_found = True
                break
        
        if not variant_found:
            available_combinations = [
                ", ".join(f"{k}: {v}" for k, v in variant.items() if k != 'stock')
                for variant in available_variants
            ]
            raise ValueError(
                f"Variante solicitada no disponible para '{product.name}'. "
                f"Combinaciones disponibles: {'; '.join(available_combinations[:5])}"
            )
    
    @staticmethod
    def _get_available_zones(business_id: int, db: Session) -> str:
        """Obtiene lista de zonas disponibles como string para mensajes de error"""
        zones = DeliveryZoneService.get_delivery_zones_by_business(
            business_id=business_id,
            only_active=True,
            db=db
        )
        if zones:
            return ", ".join([z.zone_name for z in zones])
        return "ninguna zona configurada"
    
    @staticmethod
    def get_order_by_id(order_id: int, db: Session) -> Optional[Order]:
        """Obtener orden por ID"""
        return db.query(Order).filter(Order.id == order_id).first()
    
    @staticmethod
    def get_orders_by_business(
        business_id: int,
        status: Optional[OrderStatus] = None,
        limit: int = 50,
        db: Session = None
    ) -> List[Order]:
        """
        Obtener órdenes de un negocio, opcionalmente filtradas por estado.
        
        Args:
            business_id: ID del negocio
            status: Estado de orden (opcional)
            limit: Número máximo de resultados
            db: Sesión de base de datos
        """
        query = db.query(Order).filter(Order.business_id == business_id)
        
        if status:
            query = query.filter(Order.status == status.value)
        
        return query.order_by(desc(Order.created_at)).limit(limit).all()
    
    @staticmethod
    def get_orders_by_customer(
        customer_chat_id: str,
        business_id: int,
        db: Session
    ) -> List[Order]:
        """Obtener órdenes de un cliente específico en un negocio"""
        return db.query(Order).filter(
            and_(
                Order.customer_chat_id == customer_chat_id,
                Order.business_id == business_id
            )
        ).order_by(desc(Order.created_at)).all()
    
    @staticmethod
    def update_order_status(
        order_id: int,
        new_status: OrderStatus,
        db: Session
    ) -> Order:
        """
        Actualizar estado de una orden.
        
        Args:
            order_id: ID de la orden
            new_status: Nuevo estado
            db: Sesión de base de datos
            
        Returns:
            Order actualizada
            
        Raises:
            ValueError: Si la orden no existe
        """
        
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise ValueError(f"Orden {order_id} no encontrada")
        
        old_status = order.status
        order.status = new_status.value
        
        db.commit()
        db.refresh(order)
        
        _logger.info(
            f"✅ Orden #{order_id} actualizada: {old_status} → {new_status.value}"
        )
        
        return order
    
    @staticmethod
    def cancel_order(order_id: int, db: Session) -> Order:
        """
        Cancelar una orden (wrapper de update_order_status).
        
        Args:
            order_id: ID de la orden
            db: Sesión de base de datos
            
        Returns:
            Order cancelada
        """
        return OrderService.update_order_status(
            order_id=order_id,
            new_status=OrderStatus.CANCELLED,
            db=db
        )
    
    @staticmethod
    def calculate_order_summary(order: Order) -> Dict:
        """
        Calcula resumen de una orden para mostrar al usuario.
        
        Args:
            order: Orden a resumir
            
        Returns:
            Dict con subtotal, delivery_cost, total, items_count, currencies
        """
        
        items_count = sum(item['quantity'] for item in order.order_items)
        subtotal = sum(item['subtotal'] for item in order.order_items)
        
        # Formatear total con moneda
        total_currency = order.total_currency if order.total_currency else Currency.USD
        total_formatted = CurrencyService.format_price(Decimal(str(order.total_amount)), total_currency)
        
        # Formatear delivery cost con su moneda
        delivery_cost_formatted = None
        if order.delivery_cost:
            delivery_currency = order.delivery_cost_currency if order.delivery_cost_currency else Currency.CUP
            delivery_cost_formatted = CurrencyService.format_price(Decimal(str(order.delivery_cost)), delivery_currency)
        
        return {
            'order_id': order.id,
            'items_count': items_count,
            'subtotal': subtotal,
            'delivery_cost': order.delivery_cost or 0,
            'delivery_cost_formatted': delivery_cost_formatted,
            'total': order.total_amount,
            'total_formatted': total_formatted,
            'total_currency': total_currency.value if total_currency else 'USD',
            'exchange_rate_snapshot': float(order.exchange_rate_snapshot) if order.exchange_rate_snapshot else None,
            'status': order.status,
            'requires_delivery': order.requires_delivery,
            'delivery_zone': order.delivery_zone.zone_name if order.delivery_zone else None,
            'created_at': order.created_at.isoformat() if order.created_at else None
        }
