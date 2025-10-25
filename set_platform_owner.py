#!/usr/bin/env python3
"""
Script para asignar rol de PLATFORM_OWNER al dueño de Lab406

Uso:
python set_platform_owner.py <email>

Ejemplo:
python set_platform_owner.py tu-email@gmail.com
"""

import sys
import os

# Agregar el directorio de la app al path
sys.path.insert(0, '/app')

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.user import User, PlatformRole
from app.config import settings

def set_platform_owner(email: str):
    """Asigna rol PLATFORM_OWNER al usuario con el email dado"""
    
    # Crear conexión a la base de datos
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    try:
        # Buscar usuario por email
        user = db.query(User).filter(User.email == email).first()
        
        if not user:
            print(f"❌ Usuario con email '{email}' no encontrado")
            return False
        
        # Actualizar rol de plataforma
        user.platform_role = PlatformRole.PLATFORM_OWNER
        db.commit()
        
        print(f"✅ Usuario '{user.name}' ({user.email}) ahora es PLATFORM_OWNER")
        print(f"   - ID: {user.id}")
        print(f"   - Rol anterior: BUSINESS_USER")
        print(f"   - Rol actual: {user.platform_role.value}")
        print(f"   - Acceso: Todos los negocios")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        return False
    finally:
        db.close()

def list_users():
    """Lista todos los usuarios OAuth para referencia"""
    
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    try:
        users = db.query(User).filter(User.is_oauth_user == True).all()
        
        print("\n📋 Usuarios OAuth registrados:")
        print("=" * 60)
        
        for user in users:
            print(f"👤 {user.name}")
            print(f"   Email: {user.email}")
            print(f"   ID: {user.id}")
            print(f"   Rol Plataforma: {user.platform_role.value}")
            print(f"   Creado: {user.created_at}")
            print("-" * 40)
            
    except Exception as e:
        print(f"❌ Error listando usuarios: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("🔍 Listando usuarios disponibles...")
        list_users()
        print("\nUso: python set_platform_owner.py <email>")
        
    elif len(sys.argv) == 2:
        email = sys.argv[1]
        print(f"🚀 Asignando rol PLATFORM_OWNER a: {email}")
        success = set_platform_owner(email)
        
        if success:
            print("\n🎉 ¡Configuración completada!")
            print("Ahora tienes acceso completo a todos los negocios en Lab406")
        else:
            print("\n💡 Asegúrate de que el email sea exactamente el mismo que usaste para hacer login")
            
    else:
        print("Uso: python set_platform_owner.py <email>")
        sys.exit(1)