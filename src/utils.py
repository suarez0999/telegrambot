"""
Utilidades compartidas: generador de contraseñas, auto-borrado, backup.
"""
import secrets
import random
import string
import threading
import time
import os
import shutil
from datetime import datetime
from typing import Optional

from src.config import BACKUP_DIR, BACKUP_INTERVAL_HOURS, AUTO_DELETE_SECONDS
from src.logger import logger


def generate_password(length: int = 16, use_upper: bool = True,
                        use_lower: bool = True, use_digits: bool = True,
                        use_symbols: bool = True) -> str:
    """Genera una contraseña segura aleatoria."""
    chars = ""
    if use_lower: chars += string.ascii_lowercase
    if use_upper: chars += string.ascii_uppercase
    if use_digits: chars += string.digits
    if use_symbols: chars += "!@#$%^&*()_+-=[]{}|;:,.<>?"

    if not chars:
        chars = string.ascii_letters + string.digits

    password = []
    if use_lower: password.append(secrets.choice(string.ascii_lowercase))
    if use_upper: password.append(secrets.choice(string.ascii_uppercase))
    if use_digits: password.append(secrets.choice(string.digits))
    if use_symbols: password.append(secrets.choice("!@#$%^&*()_+-=[]{}|;:,.<>?"))

    for _ in range(length - len(password)):
        password.append(secrets.choice(chars))

    random.shuffle(password)
    return "".join(password)


def schedule_delete(bot, chat_id: int, message_id: int,
                    delay: int = AUTO_DELETE_SECONDS) -> None:
    """Programa el borrado de un mensaje después de X segundos."""
    def delete_later():
        time.sleep(delay)
        try:
            bot.delete_message(chat_id, message_id)
        except Exception:
            pass

    threading.Thread(target=delete_later, daemon=True).start()


def backup_task(data_file: str) -> None:
    """Tarea de backup automático que corre en segundo plano."""
    while True:
        time.sleep(BACKUP_INTERVAL_HOURS * 3600)
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = os.path.join(BACKUP_DIR, f"backup_{timestamp}.json")
            shutil.copy2(data_file, backup_file)
            logger.info(f"Backup automático: {backup_file}")

            # Mantener solo últimos 10 backups
            backups = sorted([
                f for f in os.listdir(BACKUP_DIR)
                if f.startswith("backup_")
            ])
            for old in backups[:-10]:
                os.remove(os.path.join(BACKUP_DIR, old))
        except Exception as e:
            logger.error(f"Error en backup automático: {e}")


def start_backup_thread(data_file: str) -> threading.Thread:
    """Inicia el hilo de backup automático."""
    thread = threading.Thread(target=backup_task, args=(data_file,), daemon=True)
    thread.start()
    return thread
