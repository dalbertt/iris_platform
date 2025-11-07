"""
Servicio centralizado para metadatos de ENUMs
Única fuente de verdad para labels y valores de todos los ENUMs del sistema

Este servicio permite:
- Mantener sincronizados los valores del backend con el frontend
- Centralizar labels en español para todos los ENUMs
- Facilitar i18n futura (múltiples idiomas)
- Evitar duplicación de código
"""

from typing import List, Dict, Any
from app.models.employee import EmployeeRole, EmployeeStatus
from app.models.service import ServiceCategory, ServiceType
from app.models.appointment import AppointmentStatus
from app.models.business_schedule import DayOfWeek


class MetadataService:
    """
    Servicio centralizado para obtener metadatos de ENUMs
    con labels en español para uso en frontend
    """
    
    # ============================================================================
    # EMPLOYEE ROLE LABELS
    # ============================================================================
    ROLE_LABELS = {
        EmployeeRole.LASHIST: "Lashista",
        EmployeeRole.FACIALIST: "Facialista",
        EmployeeRole.HAIRSTYLIST: "Estilista",
        EmployeeRole.MANICURIST: "Manicurista",
        EmployeeRole.MASSAGE_THERAPIST: "Masajista",
        EmployeeRole.MAKEUP_ARTIST: "Maquillador(a)",
        EmployeeRole.COSMETOLOGIST: "Cosmetólogo(a)",
        EmployeeRole.PHYSIOTHERAPIST: "Fisioterapeuta",
        EmployeeRole.NUTRITIONIST: "Nutricionista",
        EmployeeRole.PSYCHOLOGIST: "Psicólogo(a)",
        EmployeeRole.OTHER: "Otro"
    }
    
    # ============================================================================
    # EMPLOYEE STATUS LABELS
    # ============================================================================
    STATUS_LABELS = {
        EmployeeStatus.ACTIVE: "Activo",
        EmployeeStatus.INACTIVE: "Inactivo",
        EmployeeStatus.ON_LEAVE: "De Licencia",
        EmployeeStatus.SUSPENDED: "Suspendido"
    }
    
    # ============================================================================
    # SERVICE CATEGORY LABELS
    # ============================================================================
    SERVICE_CATEGORY_LABELS = {
        ServiceCategory.BEAUTY: "Belleza",
        ServiceCategory.HAIR: "Cabello",
        ServiceCategory.CONSULTING: "Consultoría",
        ServiceCategory.THERAPY: "Terapia",
        ServiceCategory.EDUCATION: "Educación",
        ServiceCategory.HEALTH: "Salud",
        ServiceCategory.MAINTENANCE: "Mantenimiento",
        ServiceCategory.DESIGN: "Diseño",
        ServiceCategory.TECHNOLOGY: "Tecnología",
        ServiceCategory.OTHER: "Otro"
    }
    
    # ============================================================================
    # SERVICE TYPE LABELS
    # ============================================================================
    SERVICE_TYPE_LABELS = {
        ServiceType.INDIVIDUAL: "Individual",
        ServiceType.GROUP: "Grupal",
        ServiceType.PACKAGE: "Paquete",
        ServiceType.SUBSCRIPTION: "Suscripción"
    }
    
    # ============================================================================
    # APPOINTMENT STATUS LABELS
    # ============================================================================
    APPOINTMENT_STATUS_LABELS = {
        AppointmentStatus.PENDING: "Pendiente",
        AppointmentStatus.CONFIRMED: "Confirmada",
        AppointmentStatus.CANCELLED: "Cancelada",
        AppointmentStatus.COMPLETED: "Completada",
        AppointmentStatus.NO_SHOW: "No Asistió",
        AppointmentStatus.RESCHEDULED: "Reprogramada"
    }
    
    # ============================================================================
    # DAY OF WEEK LABELS
    # ============================================================================
    DAY_OF_WEEK_LABELS = {
        DayOfWeek.MONDAY: "Lunes",
        DayOfWeek.TUESDAY: "Martes",
        DayOfWeek.WEDNESDAY: "Miércoles",
        DayOfWeek.THURSDAY: "Jueves",
        DayOfWeek.FRIDAY: "Viernes",
        DayOfWeek.SATURDAY: "Sábado",
        DayOfWeek.SUNDAY: "Domingo"
    }
    
    # ============================================================================
    # MÉTODOS GENÉRICOS
    # ============================================================================
    
    @staticmethod
    def _get_enum_options(enum_class, label_map: Dict) -> List[Dict[str, str]]:
        """
        Método genérico para convertir ENUM a opciones de select
        
        Args:
            enum_class: Clase del ENUM (ej: EmployeeRole)
            label_map: Diccionario con labels en español
            
        Returns:
            Lista de diccionarios con value y label para uso en frontend
        """
        return [
            {
                "value": item.value,
                "label": label_map.get(item, item.value),
                "name": item.name  # Para debugging si es necesario
            }
            for item in enum_class
        ]
    
    # ============================================================================
    # MÉTODOS PÚBLICOS POR ENUM
    # ============================================================================
    
    @classmethod
    def get_employee_roles(cls) -> List[Dict[str, str]]:
        """
        Obtener roles de empleados con labels en español
        
        Returns:
            Lista de opciones para select de roles
            
        Example:
            [
                {"value": "lashist", "label": "Lashista", "name": "LASHIST"},
                {"value": "facialist", "label": "Facialista", "name": "FACIALIST"},
                ...
            ]
        """
        return cls._get_enum_options(EmployeeRole, cls.ROLE_LABELS)
    
    @classmethod
    def get_employee_statuses(cls) -> List[Dict[str, str]]:
        """Obtener estados de empleados con labels en español"""
        return cls._get_enum_options(EmployeeStatus, cls.STATUS_LABELS)
    
    @classmethod
    def get_service_categories(cls) -> List[Dict[str, str]]:
        """Obtener categorías de servicios con labels en español"""
        return cls._get_enum_options(ServiceCategory, cls.SERVICE_CATEGORY_LABELS)
    
    @classmethod
    def get_service_types(cls) -> List[Dict[str, str]]:
        """Obtener tipos de servicios con labels en español"""
        return cls._get_enum_options(ServiceType, cls.SERVICE_TYPE_LABELS)
    
    @classmethod
    def get_appointment_statuses(cls) -> List[Dict[str, str]]:
        """Obtener estados de citas con labels en español"""
        return cls._get_enum_options(AppointmentStatus, cls.APPOINTMENT_STATUS_LABELS)
    
    @classmethod
    def get_days_of_week(cls) -> List[Dict[str, str]]:
        """Obtener días de la semana con labels en español"""
        return cls._get_enum_options(DayOfWeek, cls.DAY_OF_WEEK_LABELS)
    
    # ============================================================================
    # MÉTODO CONSOLIDADO PARA OBTENER TODOS LOS METADATOS
    # ============================================================================
    
    @classmethod
    def get_all_metadata(cls) -> Dict[str, Any]:
        """
        Obtener todos los metadatos de ENUMs en una sola llamada
        Útil para cargar todos los catálogos en una sola request desde frontend
        
        Returns:
            Diccionario con todos los metadatos organizados por categoría
        """
        return {
            "employee": {
                "roles": cls.get_employee_roles(),
                "statuses": cls.get_employee_statuses()
            },
            "service": {
                "categories": cls.get_service_categories(),
                "types": cls.get_service_types()
            },
            "appointment": {
                "statuses": cls.get_appointment_statuses()
            },
            "schedule": {
                "days_of_week": cls.get_days_of_week()
            }
        }
    
    # ============================================================================
    # MÉTODOS HELPER PARA OBTENER LABEL DE UN VALOR ESPECÍFICO
    # ============================================================================
    
    @classmethod
    def get_role_label(cls, role: EmployeeRole) -> str:
        """Obtener label en español de un rol específico"""
        return cls.ROLE_LABELS.get(role, role.value)
    
    @classmethod
    def get_status_label(cls, status: EmployeeStatus) -> str:
        """Obtener label en español de un estado de empleado"""
        return cls.STATUS_LABELS.get(status, status.value)
    
    @classmethod
    def get_service_category_label(cls, category: ServiceCategory) -> str:
        """Obtener label en español de una categoría de servicio"""
        return cls.SERVICE_CATEGORY_LABELS.get(category, category.value)
    
    @classmethod
    def get_appointment_status_label(cls, status: AppointmentStatus) -> str:
        """Obtener label en español de un estado de cita"""
        return cls.APPOINTMENT_STATUS_LABELS.get(status, status.value)
    
    @classmethod
    def get_day_label(cls, day: DayOfWeek) -> str:
        """Obtener label en español de un día de la semana"""
        return cls.DAY_OF_WEEK_LABELS.get(day, day.value)
