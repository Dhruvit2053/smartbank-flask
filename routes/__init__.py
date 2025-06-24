# smartbank/routes/__init__.py

from .user_routes import user_bp
from .admin_routes import admin_bp

__all__ = ['user_bp', 'admin_bp']
