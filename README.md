# 🔐 Gestor de Contraseñas para Telegram

Bot privado de gestión de contraseñas con autenticación por PIN, categorías, generador de contraseñas, exportación CSV, códigos QR y más.

## 🚀 Características

- 🔒 **PIN por usuario** - Cada usuario tiene su propio PIN de acceso
- 📂 **Categorías** - Trabajo, Juegos, Bancos, Redes Sociales, Compras, Streaming, Email, Otros
- 🔍 **Búsqueda** - Por nombre, email, categoría o notas
- 🎲 **Generador** - Contraseñas seguras con opciones personalizables
- 📤📥 **Exportar/Importar** - Formato CSV compatible
- 📱 **Códigos QR** - Escanea datos en otro dispositivo
- ⚠️ **Alertas** - Detecta contraseñas viejas (>90 días) o débiles
- 📊 **Estadísticas** - Por categoría, fortaleza y uso
- ⏱️ **Auto-borrado** - Mensajes sensibles se eliminan en 60 segundos
- 🔄 **Backup automático** - Cada 24 horas

## 📦 Instalación Local

```bash
# 1. Clonar o descargar el proyecto
cd password_bot

# 2. Crear entorno virtual
python -m venv venv

# Linux/Mac:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar variables de entorno
cp .env.example .env
# Edita .env con tus datos

# 5. Ejecutar
python src/main.py
```

## 🌐 Despliegue en Render (Gratuito)

1. Crea cuenta en [render.com](https://render.com)
2. Crea un **Web Service** nuevo
3. Conecta tu repositorio de GitHub/GitLab
4. Configura:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python src/main.py`
5. Añade las variables de entorno en el panel de Render
6. ¡Listo! El bot se ejecuta 24/7

## 🛤️ Despliegue en Railway (Gratuito)

1. Crea cuenta en [railway.app](https://railway.app)
2. Crea un proyecto nuevo desde GitHub
3. Railway detecta automáticamente `requirements.txt`
4. Añade las variables de entorno en **Variables**
5. ¡Despliega!

## ⚙️ Configuración

Edita el archivo `.env` con tus datos:

| Variable | Descripción | Ejemplo |
|----------|-------------|---------|
| `BOT_TOKEN` | Token de @BotFather | `123456:ABC...` |
| `ADMIN_ID` | Tu ID de Telegram | `123456789` |
| `WHITELIST` | IDs autorizados | `123456789,987654321` |
| `MASTER_PIN` | PIN inicial | `123456` |
| `BACKUP_INTERVAL_HOURS` | Horas entre backups | `24` |
| `AUTO_DELETE_SECONDS` | Segundos auto-borrado | `60` |
| `SESSION_TIMEOUT_HOURS` | Horas de sesión activa | `8` |

## 📝 Primer uso

1. Inicia el bot con `/start`
2. Crea tu PIN (4-6 dígitos)
3. Confirma el PIN
4. ¡Listo! Usa el menú para gestionar tus contraseñas

## 🔒 Seguridad

- Lista blanca de usuarios autorizados
- PIN individual por usuario (hash SHA-256 con salt)
- Sesiones con timeout de 8 horas
- Bloqueo automático en grupos (sale inmediatamente)
- Contraseñas almacenadas en JSON local (bot privado)
- Mensajes sensibles se autodestruyen

## 📄 Licencia

Uso personal. No almacenes datos sensibles en servidores públicos sin cifrado adicional.
