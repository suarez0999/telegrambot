#!/usr/bin/env python3
"""
🔐 Gestor de Contraseñas para Telegram
"""
import sys
import os
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import DATA_FILE
from src.logger import logger
from src.utils import start_backup_thread
from src.handlers import bot

# ============================================
# SERVIDOR WEB PARA RENDER (health check)
# ============================================
def start_web_server():
    """Inicia un servidor web mínimo para que Render detecte el puerto."""
    from flask import Flask
    app = Flask(__name__)

    @app.route('/')
    def health():
        return "🤖 Bot activo", 200

    @app.route('/health')
    def health_check():
        return {"status": "ok", "bot": "running"}, 200

    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)


def main():
    """Punto de entrada principal."""
    logger.info("=" * 60)
    logger.info("🤖 Bot iniciado - Gestor de Contraseñas")
    logger.info(f"📁 Archivo de datos: {DATA_FILE}")
    logger.info("=" * 60)

    # Iniciar backup automático
    start_backup_thread(DATA_FILE)

    # Iniciar servidor web en un hilo separado (para Render)
    web_thread = threading.Thread(target=start_web_server, daemon=True)
    web_thread.start()

    print("🤖 Bot iniciado correctamente.")
    print("   Presiona Ctrl+C para detener.")

    try:
        bot.polling(none_stop=True, interval=2, timeout=30)
    except KeyboardInterrupt:
        logger.info("Bot detenido por el usuario.")
        print("\n👋 Bot detenido.")
    except Exception as e:
        logger.error(f"Error en polling: {e}")
        raise


if __name__ == "__main__":
    main()