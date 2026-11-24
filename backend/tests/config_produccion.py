"""Ayuda para las pruebas que crean la app con la configuración de producción sin depender de backend/.env."""
from config import ProductionConfig


def configurar_produccion_de_prueba(monkeypatch):
    """Valores ficticios sobre ProductionConfig (se leen al importar config.py, así que `setenv` no sirve)."""
    monkeypatch.setattr(ProductionConfig, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "clave-ficticia-solo-para-pruebas")
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "clave-jwt-ficticia-solo-para-pruebas")
    monkeypatch.setattr(ProductionConfig, "MAIL_BACKEND", "archivo")  # sin SMTP real en las pruebas
