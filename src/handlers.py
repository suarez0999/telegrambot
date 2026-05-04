"""
Manejadores de mensajes y comandos del bot.
"""
import re
import os
import time
from datetime import datetime

import telebot
from telebot.types import ReplyKeyboardRemove

from src.config import (
    BOT_TOKEN, ADMIN_ID, WHITELIST, CATEGORIES,
    SESSION_TIMEOUT_HOURS, AUTO_DELETE_SECONDS, DATA_FILE
)
from src.logger import logger
from src.vault import vault
from src.utils import generate_password, schedule_delete, start_backup_thread
from src.keyboards import (
    get_main_keyboard, get_cancel_keyboard, get_category_keyboard,
    get_password_list_inline, get_password_detail_inline,
    get_delete_inline, get_category_inline, get_generator_options_inline
)

# ============================================
# SESIONES Y ESTADOS
# ============================================

user_sessions = {}   # {user_id: {"authenticated": True, "last_activity": timestamp}}
user_states = {}     # Estados para flujos de conversación
gen_options = {}     # Opciones del generador por usuario


def is_authenticated(user_id: int) -> bool:
    """Verifica si el usuario tiene sesión activa."""
    if user_id not in user_sessions:
        return False
    session = user_sessions[user_id]
    if not session.get("authenticated"):
        return False
    last = session.get("last_activity", 0)
    if time.time() - last > SESSION_TIMEOUT_HOURS * 3600:
        session["authenticated"] = False
        return False
    return True


def update_activity(user_id: int) -> None:
    """Actualiza timestamp de actividad del usuario."""
    if user_id in user_sessions:
        user_sessions[user_id]["last_activity"] = time.time()


def require_auth(func):
    """Decorador que requiere autenticación."""
    def wrapper(message, *args, **kwargs):
        user_id = message.from_user.id
        chat_type = message.chat.type

        # Bloquear grupos
        if chat_type in ("group", "supergroup", "channel"):
            return

        # Verificar whitelist
        if user_id not in WHITELIST:
            bot.send_message(message.chat.id, "⛔ *Acceso Denegado*")
            return

        # Verificar autenticación
        if not is_authenticated(user_id):
            current_state = user_states.get(user_id, {}).get("step", "")
            if current_state not in ("setup_pin", "confirm_pin", "enter_pin"):
                bot.send_message(
                    message.chat.id,
                    "🔒 *Sesión cerrada*\n\nUsa /start para iniciar sesión."
                )
                return

        update_activity(user_id)
        return func(message, *args, **kwargs)
    return wrapper


def require_admin(func):
    """Decorador que requiere ser admin."""
    def wrapper(message, *args, **kwargs):
        if message.from_user.id != ADMIN_ID:
            bot.send_message(message.chat.id, "⛔ Solo administrador.")
            return
        return func(message, *args, **kwargs)
    return wrapper


# ============================================
# INICIALIZAR BOT
# ============================================

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")


# ============================================
# AUTENTICACIÓN
# ============================================

@bot.message_handler(commands=["start"])
def cmd_start(message):
    """Inicia sesión o muestra menú si ya está autenticado."""
    user_id = message.from_user.id

    if user_id not in WHITELIST:
        bot.send_message(message.chat.id, "⛔ *Acceso Denegado*")
        return

    # Ya autenticado
    if is_authenticated(user_id):
        bot.send_message(
            message.chat.id,
            "👋 *¡Bienvenido de vuelta!*\n\nTu sesión está activa.",
            reply_markup=get_main_keyboard()
        )
        return

    # Primera vez - crear PIN
    if not vault.has_pin(user_id):
        user_states[user_id] = {"step": "setup_pin"}
        bot.send_message(
            message.chat.id,
            "🔐 *Configuración de seguridad*\n\n"
            "Es tu primera vez. Crea un PIN de 4-6 dígitos:",
            reply_markup=ReplyKeyboardRemove()
        )
        return

    # Pedir PIN
    user_states[user_id] = {"step": "enter_pin"}
    bot.send_message(
        message.chat.id,
        "🔒 *Iniciar Sesión*\n\nIngresa tu PIN:",
        reply_markup=ReplyKeyboardRemove()
    )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "setup_pin")
def process_setup_pin(message):
    """Procesa la creación del PIN inicial."""
    user_id = message.from_user.id
    pin = message.text.strip()

    if not pin.isdigit() or not 4 <= len(pin) <= 6:
        bot.send_message(
            message.chat.id,
            "⚠️ El PIN debe ser numérico y tener entre 4 y 6 dígitos. Intenta de nuevo:"
        )
        return

    user_states[user_id] = {"step": "confirm_pin", "temp_pin": pin}
    bot.send_message(message.chat.id, "🔐 Confirma tu PIN escribiéndolo de nuevo:")


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "confirm_pin")
def process_confirm_pin(message):
    """Confirma el PIN inicial."""
    user_id = message.from_user.id
    state = user_states[user_id]
    pin = message.text.strip()

    if pin != state["temp_pin"]:
        bot.send_message(
            message.chat.id,
            "❌ Los PINs no coinciden. Usa /start para intentar de nuevo."
        )
        del user_states[user_id]
        return

    vault.set_pin(user_id, pin)
    user_sessions[user_id] = {"authenticated": True, "last_activity": time.time()}
    del user_states[user_id]

    bot.send_message(
        message.chat.id,
        "✅ *PIN configurado correctamente.*\n\n¡Bienvenido!",
        reply_markup=get_main_keyboard()
    )
    logger.info(f"Usuario {user_id} configuró su PIN")


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "enter_pin")
def process_enter_pin(message):
    """Valida el PIN de inicio de sesión."""
    user_id = message.from_user.id
    pin = message.text.strip()

    if vault.verify_pin(user_id, pin):
        user_sessions[user_id] = {"authenticated": True, "last_activity": time.time()}
        del user_states[user_id]

        bot.send_message(
            message.chat.id,
            "✅ *Autenticado correctamente.*\n\nBienvenido a tu gestor de contraseñas.",
            reply_markup=get_main_keyboard()
        )
        logger.info(f"Usuario {user_id} autenticado")
    else:
        bot.send_message(message.chat.id, "❌ *PIN incorrecto.* Intenta de nuevo o usa /start.")


@bot.message_handler(func=lambda m: m.text == "🔒 Cerrar Sesión")
@require_auth
def cmd_logout(message):
    """Cierra la sesión del usuario."""
    user_id = message.from_user.id

    if user_id in user_sessions:
        user_sessions[user_id]["authenticated"] = False
    if user_id in user_states:
        del user_states[user_id]

    bot.send_message(
        message.chat.id,
        "🔒 *Sesión cerrada.*\n\nUsa /start para volver a entrar.",
        reply_markup=ReplyKeyboardRemove()
    )
    logger.info(f"Usuario {user_id} cerró sesión")


# ============================================
# AYUDA
# ============================================

@bot.message_handler(commands=["help"])
@bot.message_handler(func=lambda m: m.text == "❓ Ayuda")
@require_auth
def cmd_help(message):
    """Muestra la ayuda del bot."""
    help_text = """
📖 *Comandos y Funciones*

*Añadir Contraseña:* 🔐 → Servicio → Categoría → Email → Contraseña → Notas

*Ver/Copiar:* 📋 → Lista con botones 👁️ Ver / 📋 Copiar
Los mensajes sensibles se autodestruyen en 60 segundos.

*Buscar:* 🔍 → Escribe término (nombre, email, categoría, notas)

*Categorías:* 📂 → Filtra por categoría

*Generar Contraseña:* 🎲 → Elige longitud y opciones

*Exportar/Importar:* 📤📥 → CSV compatible

*Alertas:* ⚠️ → Contraseñas viejas o débiles

*Estadísticas:* 📊 → Por categoría y uso

*Cerrar Sesión:* 🔒 → Requiere PIN nuevamente
    """
    bot.send_message(message.chat.id, help_text)


# ============================================
# AÑADIR CONTRASEÑA
# ============================================

@bot.message_handler(commands=["add"])
@bot.message_handler(func=lambda m: m.text == "🔐 Añadir")
@require_auth
def start_add_password(message):
    """Inicia el flujo para añadir contraseña."""
    user_states[message.from_user.id] = {"step": "add_service"}
    bot.send_message(
        message.chat.id,
        "📝 *Nueva Contraseña*\n\nPaso 1/5: ¿Para qué servicio?",
        reply_markup=get_cancel_keyboard()
    )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "add_service")
@require_auth
def process_add_service(message):
    """Procesa el nombre del servicio."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    user_states[message.from_user.id]["service"] = message.text.strip()
    user_states[message.from_user.id]["step"] = "add_category"

    bot.send_message(
        message.chat.id,
        "📂 Paso 2/5: Selecciona la categoría:",
        reply_markup=get_category_keyboard()
    )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "add_category")
@require_auth
def process_add_category(message):
    """Procesa la categoría seleccionada."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    cat_key = "otros"
    for key, val in CATEGORIES.items():
        if val == message.text:
            cat_key = key
            break

    user_states[message.from_user.id]["category"] = cat_key
    user_states[message.from_user.id]["step"] = "add_email"

    bot.send_message(message.chat.id, "📧 Paso 3/5: ¿Cuál es el correo?", reply_markup=get_cancel_keyboard())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "add_email")
@require_auth
def process_add_email(message):
    """Procesa y valida el email."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    email = message.text.strip()
    if not re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):
        bot.send_message(message.chat.id, "⚠️ Email inválido. Intenta de nuevo:")
        return

    user_states[message.from_user.id]["email"] = email
    user_states[message.from_user.id]["step"] = "add_password"

    from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🎲 Generar contraseña segura", callback_data="gen_pwd_for_add"))
    markup.add(InlineKeyboardButton("✏️ Escribir mi propia contraseña", callback_data="manual_pwd"))

    bot.send_message(message.chat.id, "🔑 Paso 4/5: ¿Cómo ingresar la contraseña?", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data in ("gen_pwd_for_add", "manual_pwd"))
def handle_password_choice(call):
    """Maneja la elección de generar o escribir contraseña."""
    user_id = call.from_user.id

    if call.data == "gen_pwd_for_add":
        pwd = generate_password(16)
        user_states[user_id]["password"] = pwd
        user_states[user_id]["step"] = "add_notes"

        strength = vault._check_strength(pwd)
        bot.edit_message_text(
            f"🎲 *Contraseña generada:*\n`{pwd}`\n💪 Fortaleza: {strength.upper()}\n\n"
            f"📝 Paso 5/5: ¿Notas adicionales? (códigos 2FA, etc.)\nEscribe 'no' para omitir.",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        user_states[user_id]["step"] = "add_password_manual"
        bot.edit_message_text(
            "✏️ Escribe la contraseña:",
            call.message.chat.id,
            call.message.message_id
        )

    bot.answer_callback_query(call.id)


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "add_password_manual")
@require_auth
def process_add_password_manual(message):
    """Procesa contraseña escrita manualmente."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    password = message.text.strip()
    strength = vault._check_strength(password)

    user_states[message.from_user.id]["password"] = password
    user_states[message.from_user.id]["step"] = "add_notes"

    bot.send_message(
        message.chat.id,
        f"💪 Fortaleza: *{strength.upper()}*\n\n"
        f"📝 Paso 5/5: ¿Notas adicionales?\nEscribe 'no' para omitir.",
        reply_markup=get_cancel_keyboard()
    )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "add_notes")
@require_auth
def process_add_notes(message):
    """Guarda la contraseña completa."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    user_id = message.from_user.id
    state = user_states[user_id]
    notes = "" if message.text.lower() == "no" else message.text.strip()

    entry = vault.add_password(
        user_id=user_id,
        service=state["service"],
        email=state["email"],
        password=state["password"],
        category=state.get("category", "otros"),
        notes=notes
    )

    if entry:
        notes_display = f"\n📝 *Notas:* {notes}" if notes else ""
        cat_display = CATEGORIES.get(entry["category"], entry["category"])
        success_msg = (
            f"✅ *Guardado*\n\n"
            f"📱 *Servicio:* {entry['service']}\n"
            f"📂 *Categoría:* {cat_display}\n"
            f"📧 *Email:* `{entry['email']}`\n"
            f"🔑 *Contraseña:* `{'*' * len(entry['password'])}`\n"
            f"💪 *Fortaleza:* {entry['strength'].upper()}{notes_display}"
        )
        msg = bot.send_message(message.chat.id, success_msg, reply_markup=get_main_keyboard())
        schedule_delete(bot, message.chat.id, msg.message_id)
    else:
        bot.send_message(message.chat.id, "❌ Error al guardar.", reply_markup=get_main_keyboard())

    del user_states[user_id]


def cancel_operation(message):
    """Cancela la operación actual."""
    user_id = message.from_user.id
    if user_id in user_states:
        del user_states[user_id]
    bot.send_message(message.chat.id, "❌ Cancelado.", reply_markup=get_main_keyboard())


# ============================================
# LISTAR / VER / COPIAR
# ============================================

@bot.message_handler(commands=["list"])
@bot.message_handler(func=lambda m: m.text == "📋 Mis Contraseñas")
@require_auth
def list_passwords(message, category=None, search_term=None):
    """Muestra lista de contraseñas con botones de acción."""
    passwords = vault.get_passwords(message.from_user.id, category, search_term)

    if not passwords:
        bot.send_message(message.chat.id, "📭 No hay contraseñas.")
        return

    title = "🔐 *Tus Contraseñas*"
    if category:
        title += f"\n📂 {CATEGORIES.get(category, category)}"
    if search_term:
        title += f"\n🔍 Búsqueda: `{search_term}`"

    text = f"{title}\n\n"
    for i, pwd in enumerate(passwords, 1):
        created = pwd["created_at"][:10]
        cat_emoji = CATEGORIES.get(pwd["category"], "📂").split()[0]
        text += (
            f"{i}. {cat_emoji} *{pwd['service']}* | "
            f"`{pwd['email']}` | 👁️{pwd['view_count']} 📋{pwd['copy_count']}\n"
        )

    markup = get_password_list_inline(passwords)
    bot.send_message(message.chat.id, text, reply_markup=markup)


# ============================================
# CALLBACKS: VER, COPIAR, QR
# ============================================

@bot.callback_query_handler(func=lambda call: call.data.startswith("view_"))
def handle_view(call):
    """Muestra detalles completos de una contraseña."""
    user_id = call.from_user.id
    entry_id = call.data.replace("view_", "")
    entry = vault.get_password_by_id(user_id, entry_id)

    if not entry:
        bot.answer_callback_query(call.id, "❌ No encontrado")
        return

    vault.update_stats(user_id, entry_id, "view")

    notes_section = f"\n\n📝 *Notas:*\n```{entry['notes']}```" if entry.get("notes") else ""
    cat_display = CATEGORIES.get(entry["category"], entry["category"])

    text = (
        f"🔐 *{entry['service']}*\n"
        f"📂 {cat_display}\n\n"
        f"📧 *Correo:*\n`{entry['email']}`\n\n"
        f"🔑 *Contraseña:*\n`{entry['password']}`{notes_section}\n\n"
        f"📊 Usos: 👁️ {entry['view_count']} | 📋 {entry['copy_count']}\n"
        f"📅 Creado: {entry['created_at'][:10]}\n"
        f"💪 {entry['strength'].upper()}"
    )

    markup = get_password_detail_inline(entry)
    msg = bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
    bot.answer_callback_query(call.id, "👁️ Datos revelados (60s)")
    schedule_delete(bot, call.message.chat.id, msg.message_id)


@bot.callback_query_handler(
    func=lambda call: call.data.startswith("copy_")
    and not call.data.startswith("copyemail_")
    and not call.data.startswith("copynotes_")
)
def handle_copy(call):
    """Copia la contraseña al chat."""
    user_id = call.from_user.id
    entry_id = call.data.replace("copy_", "")
    entry = vault.get_password_by_id(user_id, entry_id)

    if not entry:
        bot.answer_callback_query(call.id, "❌ No encontrado")
        return

    vault.update_stats(user_id, entry_id, "copy")

    msg = bot.send_message(
        call.message.chat.id,
        f"📋 *{entry['service']}*\n`{entry['password']}`\n\n_Toca para copiar_"
    )
    bot.answer_callback_query(call.id, "📋 Contraseña enviada")
    schedule_delete(bot, call.message.chat.id, msg.message_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("copyemail_"))
def handle_copy_email(call):
    """Copia el email al chat."""
    entry_id = call.data.replace("copyemail_", "")
    entry = vault.get_password_by_id(call.from_user.id, entry_id)
    if entry:
        msg = bot.send_message(call.message.chat.id, f"📧 `{entry['email']}`")
        schedule_delete(bot, call.message.chat.id, msg.message_id)
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("copynotes_"))
def handle_copy_notes(call):
    """Copia las notas al chat."""
    entry_id = call.data.replace("copynotes_", "")
    entry = vault.get_password_by_id(call.from_user.id, entry_id)
    if entry and entry.get("notes"):
        msg = bot.send_message(call.message.chat.id, f"📝 ```{entry['notes']}```")
        schedule_delete(bot, call.message.chat.id, msg.message_id)
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("qr_"))
def handle_qr(call):
    """Genera código QR con los datos."""
    user_id = call.from_user.id
    entry_id = call.data.replace("qr_", "")
    entry = vault.get_password_by_id(user_id, entry_id)

    if not entry:
        bot.answer_callback_query(call.id, "❌ No encontrado")
        return

    try:
        import qrcode
        from io import BytesIO

        qr_data = f"Servicio: {entry['service']}\nEmail: {entry['email']}\nPass: {entry['password']}"
        if entry.get("notes"):
            qr_data += f"\nNotas: {entry['notes']}"

        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        bio = BytesIO()
        img.save(bio, "PNG")
        bio.seek(0)

        bot.send_photo(
            call.message.chat.id,
            bio,
            caption=f"📱 *QR de {entry['service']}*"
        )
        bot.answer_callback_query(call.id, "📱 QR generado")
    except ImportError:
        bot.answer_callback_query(call.id, "❌ Instala: pip install qrcode[pil]")
        bot.send_message(call.message.chat.id, "⚠️ Instala `qrcode[pil]`")


@bot.callback_query_handler(func=lambda call: call.data == "back_list")
def handle_back(call):
    """Vuelve a la lista de contraseñas."""
    class FakeMsg:
        def __init__(self, chat_id, from_user):
            self.chat = type("obj", (object,), {"id": chat_id, "type": "private"})
            self.from_user = from_user

    fake = FakeMsg(call.message.chat.id, call.from_user)
    list_passwords(fake)
    bot.answer_callback_query(call.id)


# ============================================
# BÚSQUEDA
# ============================================

@bot.message_handler(commands=["search"])
@bot.message_handler(func=lambda m: m.text == "🔍 Buscar")
@require_auth
def start_search(message):
    """Inicia búsqueda."""
    user_states[message.from_user.id] = {"step": "search"}
    bot.send_message(
        message.chat.id,
        "🔍 *Buscar*\n\nEscribe un término:",
        reply_markup=get_cancel_keyboard()
    )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "search")
@require_auth
def process_search(message):
    """Procesa término de búsqueda."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    search_term = message.text.strip()
    list_passwords(message, search_term=search_term)
    del user_states[message.from_user.id]


# ============================================
# CATEGORÍAS
# ============================================

@bot.message_handler(commands=["categories"])
@bot.message_handler(func=lambda m: m.text == "📂 Categorías")
@require_auth
def show_categories(message):
    """Muestra categorías disponibles."""
    markup = get_category_inline(message.from_user.id, vault)
    bot.send_message(message.chat.id, "📂 *Selecciona una categoría:*", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("cat_"))
def handle_category_filter(call):
    """Filtra contraseñas por categoría."""
    category = call.data.replace("cat_", "")

    class FakeMsg:
        def __init__(self, chat_id, from_user):
            self.chat = type("obj", (object,), {"id": chat_id, "type": "private"})
            self.from_user = from_user

    fake = FakeMsg(call.message.chat.id, call.from_user)
    list_passwords(fake, category=category if category != "todas" else None)
    bot.answer_callback_query(call.id)


# ============================================
# GENERADOR DE CONTRASEÑAS
# ============================================

@bot.message_handler(commands=["generate"])
@bot.message_handler(func=lambda m: m.text == "🎲 Generar")
@require_auth
def start_generate(message):
    """Inicia generador de contraseñas."""
    user_states[message.from_user.id] = {"step": "gen_length"}
    bot.send_message(
        message.chat.id,
        "🎲 *Generador*\n\n¿Longitud? (8-64, recomendado 16-20)",
        reply_markup=get_cancel_keyboard()
    )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "gen_length")
@require_auth
def process_gen_length(message):
    """Procesa longitud deseada."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    try:
        length = int(message.text)
        if not 8 <= length <= 64:
            raise ValueError
    except ValueError:
        bot.send_message(message.chat.id, "⚠️ Número entre 8 y 64.")
        return

    user_states[message.from_user.id]["gen_length"] = length
    user_states[message.from_user.id]["step"] = "gen_options"

    gen_options[message.from_user.id] = {
        "upper": True, "lower": True, "digits": True, "symbols": True
    }

    markup = get_generator_options_inline(gen_options[message.from_user.id], message.from_user.id)
    bot.send_message(message.chat.id, "⚙️ *Opciones:*", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("opt_"))
def toggle_gen_option(call):
    """Activa/desactiva opciones del generador."""
    user_id = call.from_user.id
    opt = call.data.replace("opt_", "")

    if user_id not in gen_options:
        gen_options[user_id] = {"upper": True, "lower": True, "digits": True, "symbols": True}

    gen_options[user_id][opt] = not gen_options[user_id][opt]

    markup = get_generator_options_inline(gen_options[user_id], user_id)
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "gen_do")
def do_generate(call):
    """Genera la contraseña final."""
    user_id = call.from_user.id
    length = user_states[user_id].get("gen_length", 16)
    opts = gen_options.get(user_id, {"upper": True, "lower": True, "digits": True, "symbols": True})

    pwd = generate_password(
        length=length,
        use_upper=opts["upper"],
        use_lower=opts["lower"],
        use_digits=opts["digits"],
        use_symbols=opts["symbols"]
    )

    strength = vault._check_strength(pwd)

    msg = bot.send_message(
        call.message.chat.id,
        f"🎲 *Generada*\n\n`{pwd}`\n\n📏 {length} | 💪 {strength.upper()}\n\n_Se borrará en 60s_"
    )

    # Limpiar estados
    if user_id in user_states:
        del user_states[user_id]
    if user_id in gen_options:
        del gen_options[user_id]

    schedule_delete(bot, call.message.chat.id, msg.message_id)
    bot.answer_callback_query(call.id, "🎲 Generada")


# ============================================
# EXPORTAR / IMPORTAR
# ============================================

@bot.message_handler(commands=["export"])
@bot.message_handler(func=lambda m: m.text == "📤 Exportar")
@require_auth
def cmd_export(message):
    """Exporta contraseñas a CSV."""
    user_id = message.from_user.id
    filename = f"export_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    filepath = vault.export_to_csv(user_id, filename)

    if filepath:
        with open(filepath, "rb") as f:
            bot.send_document(message.chat.id, f, caption="📤 *Exportado*")
        os.remove(filepath)
    else:
        bot.send_message(message.chat.id, "📭 No hay datos.")


@bot.message_handler(commands=["import"])
@bot.message_handler(func=lambda m: m.text == "📥 Importar")
@require_auth
def cmd_import(message):
    """Inicia flujo de importación."""
    user_states[message.from_user.id] = {"step": "import_wait"}
    bot.send_message(
        message.chat.id,
        "📥 *Importar CSV*\n\nEnvía el archivo CSV.",
        reply_markup=get_cancel_keyboard()
    )


@bot.message_handler(
    content_types=["document"],
    func=lambda m: user_states.get(m.from_user.id, {}).get("step") == "import_wait"
)
@require_auth
def process_import_file(message):
    """Procesa archivo CSV de importación."""
    if message.text == "❌ Cancelar":
        cancel_operation(message)
        return

    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded = bot.download_file(file_info.file_path)

        temp_path = os.path.join("exports", f"temp_import_{message.from_user.id}.csv")
        with open(temp_path, "wb") as f:
            f.write(downloaded)

        imported = vault.import_from_csv(message.from_user.id, temp_path)
        os.remove(temp_path)

        bot.send_message(
            message.chat.id,
            f"✅ *Importado:* {imported} contraseñas.",
            reply_markup=get_main_keyboard()
        )
    except Exception as e:
        logger.error(f"Error importando: {e}")
        bot.send_message(message.chat.id, f"❌ Error: {e}", reply_markup=get_main_keyboard())

    if message.from_user.id in user_states:
        del user_states[message.from_user.id]


# ============================================
# ALERTAS
# ============================================

@bot.message_handler(commands=["alerts"])
@bot.message_handler(func=lambda m: m.text == "⚠️ Alertas")
@require_auth
def show_alerts(message):
    """Muestra alertas de seguridad."""
    alerts = vault.get_security_alerts(message.from_user.id)

    if not alerts:
        bot.send_message(message.chat.id, "🎉 *¡Todo en orden!*")
        return

    text = "⚠️ *Alertas*\n\n"
    critical = [a for a in alerts if a["type"] == "old_password"]
    warnings = [a for a in alerts if a["type"] in ("weak_password", "duplicate")]

    if critical:
        text += "🔴 *CRÍTICO:*\n"
        for alert in critical:
            text += f"• {alert['message']}\n"
        text += "\n"

    if warnings:
        text += "🟡 *ADVERTENCIAS:*\n"
        for alert in warnings:
            text += f"• {alert['message']}\n"

    bot.send_message(message.chat.id, text)


# ============================================
# ESTADÍSTICAS
# ============================================

@bot.message_handler(commands=["stats"])
@bot.message_handler(func=lambda m: m.text == "📊 Estadísticas")
@require_auth
def show_stats(message):
    """Muestra estadísticas del vault."""
    user_id = message.from_user.id
    stats = vault.get_user_data(user_id).get("stats", {})
    passwords = vault.get_passwords(user_id)

    if not passwords:
        bot.send_message(message.chat.id, "📭 No hay datos.")
        return

    strength_counts = {"muy fuerte": 0, "fuerte": 0, "media": 0, "débil": 0}
    for p in passwords:
        strength_counts[p["strength"]] = strength_counts.get(p["strength"], 0) + 1

    cat_stats = vault.get_category_stats(user_id)
    cat_text = "\n".join([
        f"{CATEGORIES.get(k, k)}: {v}"
        for k, v in cat_stats.items() if v > 0
    ])

    text = (
        f"📊 *Estadísticas*\n\n"
        f"📁 *Total:* {len(passwords)}\n"
        f"📈 *Añadidas:* {stats.get('total_added', 0)}\n"
        f"👁️ *Vistas:* {stats.get('total_views', 0)}\n"
        f"📋 *Copiadas:* {stats.get('total_copies', 0)}\n\n"
        f"💪 *Fortaleza:*\n"
        f"🟢 Muy Fuerte: {strength_counts['muy fuerte']}\n"
        f"🟢 Fuerte: {strength_counts['fuerte']}\n"
        f"🟡 Media: {strength_counts['media']}\n"
        f"🔴 Débil: {strength_counts['débil']}\n\n"
        f"📂 *Categorías:*\n{cat_text}\n\n"
        f"⚠️ *Alertas:* {len(vault.get_security_alerts(user_id))}"
    )
    bot.send_message(message.chat.id, text)


# ============================================
# ELIMINAR
# ============================================

@bot.message_handler(commands=["delete"])
@bot.message_handler(func=lambda m: m.text == "🗑️ Eliminar")
@require_auth
def start_delete(message):
    """Inicia eliminación de contraseña."""
    passwords = vault.get_passwords(message.from_user.id)

    if not passwords:
        bot.send_message(message.chat.id, "📭 No hay contraseñas.")
        return

    markup = get_delete_inline(passwords)
    bot.send_message(message.chat.id, "🗑️ *Eliminar:*", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("del_"))
def handle_delete(call):
    """Procesa eliminación de contraseña."""
    user_id = call.from_user.id
    entry_id = call.data.replace("del_", "")

    if entry_id == "cancel":
        bot.edit_message_text("❌ Cancelado.", call.message.chat.id, call.message.message_id)
        return

    if vault.delete_password(user_id, entry_id):
        bot.edit_message_text("✅ *Eliminada.*", call.message.chat.id, call.message.message_id)
        logger.info(f"Usuario {user_id} eliminó contraseña")
    else:
        bot.answer_callback_query(call.id, "❌ Error")


# ============================================
# COMANDOS ADMIN
# ============================================

@bot.message_handler(commands=["users"])
@require_admin
def admin_users(message):
    """Lista usuarios autorizados."""
    text = "👥 *Autorizados:*\n\n"
    for uid in WHITELIST:
        auth = "✅" if is_authenticated(uid) else "❌"
        text += f"{auth} `{uid}`\n"
    bot.send_message(message.chat.id, text)


@bot.message_handler(commands=["logs"])
@require_admin
def admin_logs(message):
    """Muestra últimos logs."""
    try:
        with open(os.path.join("logs", "bot_security.log"), "r") as f:
            logs = f.readlines()[-10:]
        text = "📋 *Logs:*\n```\n" + "".join(logs) + "\n```"
        bot.send_message(message.chat.id, text)
    except FileNotFoundError:
        bot.send_message(message.chat.id, "Sin logs.")


# ============================================
# MANEJADORES GLOBALES
# ============================================

@bot.message_handler(content_types=["text"])
@require_auth
def handle_text(message):
    """Manejador de fallback para texto no reconocido."""
    if message.text.lower() in ("hola", "hello", "hi"):
        bot.send_message(
            message.chat.id,
            f"👋 Hola, ¿en qué te puedo ayudar?",
            reply_markup=get_main_keyboard()
        )
    else:
        bot.send_message(
            message.chat.id,
            "❓ Usa los botones del menú o /help.",
            reply_markup=get_main_keyboard()
        )


@bot.message_handler(content_types=["new_chat_members"])
def handle_new_member(message):
    """Sale automáticamente si lo agregan a un grupo."""
    for member in message.new_chat_members:
        if member.id == bot.get_me().id:
            logger.warning(f"Bot agregado a grupo {message.chat.id}. Saliendo...")
            bot.leave_chat(message.chat.id)
