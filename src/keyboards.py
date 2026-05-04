"""
Definición de todos los teclados del bot.
"""
from telebot.types import (
    KeyboardButton, ReplyKeyboardMarkup,
    InlineKeyboardMarkup, InlineKeyboardButton
)

from src.config import CATEGORIES


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Teclado principal del bot."""
    markup = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add(
        KeyboardButton("🔐 Añadir"),
        KeyboardButton("📋 Mis Contraseñas"),
        KeyboardButton("🔍 Buscar"),
        KeyboardButton("📂 Categorías"),
        KeyboardButton("⚠️ Alertas"),
        KeyboardButton("📊 Estadísticas"),
        KeyboardButton("🎲 Generar"),
        KeyboardButton("📤 Exportar"),
        KeyboardButton("📥 Importar"),
        KeyboardButton("🗑️ Eliminar"),
        KeyboardButton("❓ Ayuda"),
        KeyboardButton("🔒 Cerrar Sesión")
    )
    return markup


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Teclado con solo botón cancelar."""
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(KeyboardButton("❌ Cancelar"))
    return markup


def get_category_keyboard() -> ReplyKeyboardMarkup:
    """Teclado para seleccionar categoría."""
    markup = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    buttons = [KeyboardButton(v) for v in CATEGORIES.values()]
    buttons.append(KeyboardButton("❌ Cancelar"))
    markup.add(*buttons)
    return markup


def get_password_list_inline(passwords: list) -> InlineKeyboardMarkup:
    """Genera botones inline para lista de contraseñas."""
    markup = InlineKeyboardMarkup(row_width=2)
    for pwd in passwords:
        cat_emoji = CATEGORIES.get(pwd["category"], "📂").split()[0]
        markup.add(
            InlineKeyboardButton(
                f"👁️ {cat_emoji} {pwd['service'][:15]}",
                callback_data=f"view_{pwd['id']}"
            ),
            InlineKeyboardButton(
                "📋 Copiar",
                callback_data=f"copy_{pwd['id']}"
            )
        )
    return markup


def get_password_detail_inline(entry: dict) -> InlineKeyboardMarkup:
    """Botones para ver detalle de una contraseña."""
    entry_id = entry["id"]
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("📋 Copiar Correo", callback_data=f"copyemail_{entry_id}"),
        InlineKeyboardButton("📋 Copiar Pass", callback_data=f"copy_{entry_id}")
    )
    if entry.get("notes"):
        markup.add(
            InlineKeyboardButton("📋 Copiar Notas", callback_data=f"copynotes_{entry_id}")
        )
    markup.add(
        InlineKeyboardButton("📱 Generar QR", callback_data=f"qr_{entry_id}"),
        InlineKeyboardButton("🔙 Volver", callback_data="back_list")
    )
    return markup


def get_delete_inline(passwords: list) -> InlineKeyboardMarkup:
    """Botones para eliminar contraseñas."""
    markup = InlineKeyboardMarkup()
    for pwd in passwords:
        cat_emoji = CATEGORIES.get(pwd["category"], "📂").split()[0]
        markup.add(InlineKeyboardButton(
            f"🗑️ {cat_emoji} {pwd['service']}",
            callback_data=f"del_{pwd['id']}"
        ))
    markup.add(InlineKeyboardButton("❌ Cancelar", callback_data="del_cancel"))
    return markup


def get_category_inline(user_id: int, vault) -> InlineKeyboardMarkup:
    """Botones de categorías con conteo."""
    markup = InlineKeyboardMarkup(row_width=2)
    for key, val in CATEGORIES.items():
        count = len(vault.get_passwords(user_id, category=key))
        markup.add(InlineKeyboardButton(f"{val} ({count})", callback_data=f"cat_{key}"))
    markup.add(InlineKeyboardButton("📋 Ver Todas", callback_data="cat_todas"))
    return markup


def get_generator_options_inline(options: dict, user_id: int) -> InlineKeyboardMarkup:
    """Botones para opciones del generador de contraseñas."""
    markup = InlineKeyboardMarkup(row_width=2)
    states = {True: "✅", False: "❌"}

    markup.add(
        InlineKeyboardButton(
            f"{states[options['upper']]} Mayúsculas",
            callback_data="opt_upper"
        ),
        InlineKeyboardButton(
            f"{states[options['lower']]} Minúsculas",
            callback_data="opt_lower"
        ),
        InlineKeyboardButton(
            f"{states[options['digits']]} Números",
            callback_data="opt_digits"
        ),
        InlineKeyboardButton(
            f"{states[options['symbols']]} Símbolos",
            callback_data="opt_symbols"
        )
    )
    markup.add(InlineKeyboardButton("🎲 Generar", callback_data="gen_do"))
    return markup
