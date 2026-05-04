"""
Configuración de logging para auditoría de seguridad.
"""
import logging
import os
from src.config import LOGS_DIR


def setup_logger(name: str = "bot") -> logging.Logger:
    """Configura y retorna un logger con archivo y consola."""

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # Evitar duplicar handlers si ya existen
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Handler de archivo
    log_file = os.path.join(LOGS_DIR, "bot_security.log")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    # Handler de consola
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


logger = setup_logger()
