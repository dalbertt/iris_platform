"""
Appointment UI Builder - Construcción de botones inline para agendamiento
Responsabilidades:
- Construcción pura de botones inline de Telegram
- Separación de lógica de UI de lógica de negocio
- Reutilizable tanto por LLM como por callbacks
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta, timezone

_logger = logging.getLogger(__name__)


class AppointmentUIBuilder:
    """Constructor de interfaces de botones para agendamiento"""
    
    @staticmethod
    def build_service_selection_buttons(
        services: List,
        business_id: int,
        max_services: int = 10
    ) -> Dict:
        """
        Construye botones de selección de servicios
        
        Args:
            services: Lista de modelos Service
            business_id: ID del negocio
            max_services: Máximo de servicios a mostrar
        
        Returns:
            Dict con inline_keyboard para Telegram
        """
        keyboard = []
        
        for service in services[:max_services]:
            duration_text = f" ({service.duration_minutes}min)" if service.duration_minutes else ""
            price_text = f" - ${service.price}" if service.price else ""
            button_text = f"{service.name}{duration_text}{price_text}"
            
            # Limitar longitud del texto del botón
            if len(button_text) > 40:
                button_text = button_text[:37] + "..."
            
            keyboard.append([{
                "text": button_text,
                "callback_data": f"apt_service_{service.id}"
            }])
        
        # Botón para cancelar
        keyboard.append([{
            "text": "❌ Cancelar",
            "callback_data": "apt_cancel"
        }])
        
        return {"inline_keyboard": keyboard}
    
    @staticmethod
    def build_employee_selection_buttons(
        employee_services: List,
        service_id: int,
        include_any_option: bool = True
    ) -> Dict:
        """
        Construye botones de selección de empleados
        
        Args:
            employee_services: Lista de EmployeeService con employee joinedload
            service_id: ID del servicio
            include_any_option: Si incluir opción "Cualquier profesional"
        
        Returns:
            Dict con inline_keyboard para Telegram
        """
        keyboard = []
        
        # Botón para "Cualquier profesional disponible" (auto-asignación)
        if include_any_option and len(employee_services) > 1:
            keyboard.append([{
                "text": "✨ El primero disponible (más rápido)",
                "callback_data": f"apt_employee_any_{service_id}"
            }])
        
        # Botones para cada empleado
        for emp_service in employee_services:
            employee = emp_service.employee
            
            # Construir texto del botón con expertise level
            expertise_emoji = {
                "JUNIOR": "🌱",
                "INTERMEDIATE": "⭐",
                "ADVANCED": "⭐⭐",
                "EXPERT": "⭐⭐⭐",
                "MASTER": "👑"
            }
            
            expertise = expertise_emoji.get(emp_service.expertise_level, "⭐")
            button_text = f"{expertise} {employee.full_name}"
            
            # Añadir especialización si existe
            if employee.specialization:
                spec_preview = employee.specialization[:20]
                button_text += f" - {spec_preview}"
            
            keyboard.append([{
                "text": button_text,
                "callback_data": f"apt_employee_{employee.id}_{service_id}"
            }])
        
        # Botón para volver
        keyboard.append([{
            "text": "⬅️ Volver a servicios",
            "callback_data": "apt_back_services"
        }])
        
        return {"inline_keyboard": keyboard}
    
    @staticmethod
    def build_date_selection_buttons(
        service_id: int,
        employee_id: Optional[int],
        days_ahead: int = 7,
        start_offset: int = 1
    ) -> Dict:
        """
        Construye botones de selección de fecha
        
        Args:
            service_id: ID del servicio
            employee_id: ID del empleado (None = "any")
            days_ahead: Cantidad de días a mostrar
            start_offset: Días desde hoy (1 = empezar mañana)
        
        Returns:
            Dict con inline_keyboard para Telegram
        """
        keyboard = []
        today = datetime.now(timezone.utc)
        
        day_names_es = {
            'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
            'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
        }
        
        # Generar próximos N días
        for i in range(days_ahead):
            date = today + timedelta(days=i + start_offset)
            date_str = date.strftime('%Y-%m-%d')
            day_name = date.strftime('%A')
            day_name_es = day_names_es.get(day_name, day_name)
            
            button_text = f"{day_name_es} {date.strftime('%d/%m')}"
            
            # Callback data incluye employee_id (o "any")
            emp_param = str(employee_id) if employee_id else "any"
            callback_data = f"apt_date_{date_str}_{service_id}_{emp_param}"
            
            keyboard.append([{
                "text": button_text,
                "callback_data": callback_data
            }])
        
        # Botón para volver a selección de empleado
        keyboard.append([{
            "text": "⬅️ Cambiar profesional",
            "callback_data": f"apt_service_{service_id}"
        }])
        
        return {"inline_keyboard": keyboard}
    
    @staticmethod
    def build_time_selection_buttons(
        slots: List[Dict],
        date_str: str,
        service_id: int,
        employee_id: Optional[int],
        group_by_shift: bool = True
    ) -> Dict:
        """
        Construye botones de selección de horario
        
        Args:
            slots: Lista de dicts con estructura:
                   [{"employee_id": int, "employee_name": str, "slot_id": int, 
                     "time": str, "duration_minutes": int}]
            date_str: Fecha en formato YYYY-MM-DD
            service_id: ID del servicio
            employee_id: ID del empleado seleccionado (None si múltiples)
            group_by_shift: Si agrupar por turno (mañana/tarde/noche)
        
        Returns:
            Dict con inline_keyboard para Telegram
        """
        keyboard = []
        
        if not slots:
            return {"inline_keyboard": []}
        
        if group_by_shift:
            # Agrupar slots por turno
            def get_shift(time_str):
                hour = int(time_str.split(':')[0])
                if hour < 12:
                    return "mañana", 1
                elif hour < 18:
                    return "tarde", 2
                else:
                    return "noche", 3
            
            slots_by_shift = {}
            for slot in slots:
                shift_name, shift_order = get_shift(slot["time"])
                if shift_name not in slots_by_shift:
                    slots_by_shift[shift_name] = {"order": shift_order, "slots": []}
                slots_by_shift[shift_name]["slots"].append(slot)
            
            # Ordenar slots dentro de cada turno
            for shift_data in slots_by_shift.values():
                shift_data["slots"].sort(key=lambda x: x["time"])
            
            # Añadir slots agrupados por turno
            shift_emoji = {"mañana": "🌅", "tarde": "☀️", "noche": "🌙"}
            
            for shift_name in sorted(slots_by_shift.keys(), key=lambda x: slots_by_shift[x]["order"]):
                shift_data = slots_by_shift[shift_name]
                
                # Header del turno (solo si hay múltiples turnos)
                if len(slots_by_shift) > 1:
                    keyboard.append([{
                        "text": f"{shift_emoji.get(shift_name, '')} {shift_name.upper()}",
                        "callback_data": "noop"
                    }])
                
                # Botones de horarios (máximo 3 por fila)
                row = []
                for i, slot in enumerate(shift_data["slots"][:12]):
                    emp_param = str(slot["employee_id"])
                    slot_param = str(slot["slot_id"])
                    
                    button_text = f"🕒 {slot['time']}"
                    
                    # Si hay múltiples empleados, mostrar nombre
                    if not employee_id and len(set(s["employee_id"] for s in slots)) > 1:
                        button_text += f" ({slot['employee_name'].split()[0]})"
                    
                    callback_data = f"apt_time_{date_str}_{service_id}_{emp_param}_{slot_param}"
                    
                    row.append({
                        "text": button_text,
                        "callback_data": callback_data
                    })
                    
                    # Añadir fila cada 3 botones
                    if len(row) == 3 or i == len(shift_data["slots"]) - 1:
                        keyboard.append(row)
                        row = []
        else:
            # Sin agrupación, solo lista lineal (3 por fila)
            row = []
            for i, slot in enumerate(slots[:20]):  # Max 20 slots
                emp_param = str(slot["employee_id"])
                slot_param = str(slot["slot_id"])
                
                button_text = f"🕒 {slot['time']}"
                callback_data = f"apt_time_{date_str}_{service_id}_{emp_param}_{slot_param}"
                
                row.append({
                    "text": button_text,
                    "callback_data": callback_data
                })
                
                if len(row) == 3 or i == len(slots) - 1:
                    keyboard.append(row)
                    row = []
        
        # Botón para volver
        emp_param = str(employee_id) if employee_id else "any"
        keyboard.append([{
            "text": "⬅️ Cambiar fecha",
            "callback_data": f"apt_employee_{emp_param}_{service_id}"
        }])
        
        return {"inline_keyboard": keyboard}
    
    @staticmethod
    def build_confirmation_buttons(
        service_id: int,
        employee_id: int,
        slot_id: int,
        date_str: str
    ) -> Dict:
        """
        Construye botones de confirmación final
        
        Args:
            service_id: ID del servicio
            employee_id: ID del empleado
            slot_id: ID del slot
            date_str: Fecha en formato YYYY-MM-DD
        
        Returns:
            Dict con inline_keyboard para Telegram
        """
        keyboard = [
            [{
                "text": "✅ Sí, confirmar cita",
                "callback_data": f"apt_confirm_{service_id}_{employee_id}_{slot_id}_{date_str}"
            }],
            [{
                "text": "⬅️ Cambiar horario",
                "callback_data": f"apt_date_{date_str}_{service_id}_{employee_id}"
            }],
            [{
                "text": "👥 Cambiar profesional",
                "callback_data": f"apt_service_{service_id}"
            }],
            [{
                "text": "❌ Cancelar",
                "callback_data": "apt_cancel"
            }]
        ]
        
        return {"inline_keyboard": keyboard}


# Instancia global
appointment_ui_builder = AppointmentUIBuilder()
