"""
Configuración centralizada del bot.
Lee variables de entorno o usa valores por defecto.
"""
import os
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

# ============================================
# BOT
# ============================================
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN no configurado. Revisa el archivo .env")

# ============================================
# USUARIOS
# ============================================
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Parsear lista blanca desde string separado por comas
_whitelist_str = os.getenv("WHITELIST", "")
WHITELIST = set()
if _whitelist_str:
    WHITELIST = {int(x.strip()) for x in _whitelist_str.split(",") if x.strip().isdigit()}

if ADMIN_ID and ADMIN_ID not in WHITELIST:
    WHITELIST.add(ADMIN_ID)

# ============================================
# SEGURIDAD
# ============================================
MASTER_PIN = os.getenv("MASTER_PIN", "123456")
SESSION_TIMEOUT_HOURS = int(os.getenv("SESSION_TIMEOUT_HOURS", "8"))
AUTO_DELETE_SECONDS = int(os.getenv("AUTO_DELETE_SECONDS", "60"))

# ============================================
# BACKUP
# ============================================
BACKUP_INTERVAL_HOURS = int(os.getenv("BACKUP_INTERVAL_HOURS", "24"))

# ============================================
# RUTAS
# ============================================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(BASE_DIR, "data", "password_vault.json")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
EXPORT_DIR = os.path.join(BASE_DIR, "exports")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

# Crear directorios si no existen
for directory in [os.path.dirname(DATA_FILE), BACKUP_DIR, EXPORT_DIR, LOGS_DIR]:
    os.makedirs(directory, exist_ok=True)

# ============================================
# CATEGORÍAS
# ============================================
CATEGORIES = {
    "trabajo": "💼 Trabajo",
    "juegos": "🎮 Juegos",
    "bancos": "🏦 Bancos",
    "redes": "📱 Redes Sociales",
    "compras": "🛒 Compras",
    "streaming": "🎬 Streaming",
    "email": "📧 Email",
    "otros": "📂 Otros"
}
