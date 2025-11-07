"""
Test de parseo de fechas desde webapp
"""

from datetime import datetime
from pydantic import BaseModel, validator

class TestDatetime(BaseModel):
    appointment_datetime: datetime
    
    @validator('appointment_datetime')
    def validate_future_datetime(cls, v):
        from datetime import timezone
        
        # Si el datetime no tiene timezone, asumimos que es hora local del servidor
        if v.tzinfo is None:
            now = datetime.now()
        else:
            now = datetime.now(timezone.utc)
        
        print(f"Datetime recibido: {v}")
        print(f"Timezone: {v.tzinfo}")
        print(f"Hora: {v.time()}")
        
        if v < now:
            raise ValueError('La fecha y hora de la cita debe ser futura')
        return v

# Simular lo que envía la webapp
test_cases = [
    "2025-11-10T09:00",           # Sin segundos (formato datetime-local)
    "2025-11-10T09:00:00",        # Con segundos
    "2025-11-10T14:00:00.000Z",   # UTC (formato antiguo - INCORRECTO)
]

print("="*60)
print("TEST: Parseo de Fechas desde WebApp")
print("="*60)

for test_input in test_cases:
    print(f"\nInput: {test_input}")
    try:
        result = TestDatetime(appointment_datetime=test_input)
        print(f"✅ Parseado correctamente")
        print(f"   Datetime: {result.appointment_datetime}")
        print(f"   Hora extraída: {result.appointment_datetime.hour}:{result.appointment_datetime.minute:02d}")
    except Exception as e:
        print(f"❌ Error: {e}")

print("\n" + "="*60)
print("CONCLUSIÓN:")
print("- Formato correcto: '2025-11-10T09:00' (hora local)")
print("- Evitar: formatos con 'Z' al final (UTC)")
print("="*60)
