#!/usr/bin/env python3
"""
🔐 Gestor de Contraseñas para Telegram
Bot privado con PIN por usuario, categorías, generador, exportación CSV y más.

Ejecutar: python src/main.py
"""
import sys
import os

# Asegurar que el directorio raíz esté en el path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import DATA_FILE, BOT_TOKEN
from src.logger import logger
from src.utils import start_backup_thread
from src.handlers import bot, start_backup_thread as _unused


def main():
    """Punto de entrada principal del bot."""
    logger.info("=" * 60)
    logger.info("🤖 Bot iniciado - Gestor de Contraseñas")
    logger.info(f"📁 Archivo de datos: {DATA_FILE}")
    logger.info("=" * 60)

    # Iniciar backup automático en segundo plano
    start_backup_thread(DATA_FILE)

    print("🤖 Bot iniciado correctamente.")
    print("   Presiona Ctrl+C para detener.")
    print(f"   Datos: {DATA_FILE}")

    try:
        bot.polling(none_stop=True, interval=2, timeout=30)
    except KeyboardInterrupt:
        logger.info("Bot detenido por el usuario.")
        print("👋 Bot detenido.")
    except Exception as e:
        logger.error(f"Error en polling: {e}")
        raise


if __name__ == "__main__":
    main()
