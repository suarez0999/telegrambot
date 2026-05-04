"""
Gestor del vault de contraseñas con persistencia en JSON.
Cada usuario tiene su propio PIN hash y datos aislados.
"""
import json
import os
import secrets
import re
import csv
from datetime import datetime
from typing import List, Dict, Optional, Any

from src.config import DATA_FILE, EXPORT_DIR, CATEGORIES
from src.logger import logger


class PasswordVault:
    """Gestiona el almacenamiento y recuperación de contraseñas."""

    def __init__(self, filename: str = DATA_FILE):
        self.filename = filename
        self.data = self._load_data()
        self._ensure_structure()

    def _load_data(self) -> Dict:
        """Carga datos desde el archivo JSON."""
        if not os.path.exists(self.filename):
            return {}
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Error cargando datos: {e}")
            return {}

    def _save_data(self) -> None:
        """Guarda datos en el archivo JSON."""
        try:
            with open(self.filename, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except IOError as e:
            logger.error(f"Error guardando datos: {e}")

    def _ensure_structure(self) -> None:
        """Asegura la estructura de datos para usuarios existentes."""
        from src.config import WHITELIST
        for user_id in WHITELIST:
            user_key = str(user_id)
            if user_key not in self.data:
                self.data[user_key] = self._create_user_structure()
        self._save_data()

    @staticmethod
    def _create_user_structure() -> Dict:
        """Crea la estructura inicial para un nuevo usuario."""
        return {
            "passwords": [],
            "pin_hash": None,
            "settings": {
                "alert_days": 90,
                "created_at": datetime.now().isoformat()
            },
            "stats": {
                "total_added": 0,
                "total_views": 0,
                "total_copies": 0,
                "last_access": None
            }
        }

    # ============================================================
    # GESTIÓN DE PIN
    # ============================================================

    def has_pin(self, user_id: int) -> bool:
        """Verifica si el usuario ya tiene PIN configurado."""
        user_data = self.get_user_data(user_id)
        return user_data.get("pin_hash") is not None

    def set_pin(self, user_id: int, pin: str) -> None:
        """Guarda el hash del PIN del usuario con salt."""
        user_key = str(user_id)
        if user_key not in self.data:
            self.data[user_key] = self._create_user_structure()

        salt = secrets.token_hex(16)
        pin_hash = self._hash_pin(pin, salt)
        self.data[user_key]["pin_hash"] = f"{salt}${pin_hash}"
        self._save_data()
        logger.info(f"PIN configurado para usuario {user_id}")

    def verify_pin(self, user_id: int, pin: str) -> bool:
        """Verifica si el PIN ingresado es correcto."""
        user_data = self.get_user_data(user_id)
        stored = user_data.get("pin_hash")
        if not stored:
            return False
        salt, hash_val = stored.split("$")
        return self._hash_pin(pin, salt) == hash_val

    @staticmethod
    def _hash_pin(pin: str, salt: str) -> str:
        """Genera hash SHA-256 del PIN con salt."""
        import hashlib
        return hashlib.pbkdf2_hmac(
            "sha256", pin.encode(), salt.encode(), 100000
        ).hex()

    # ============================================================
    # CRUD DE CONTRASEÑAS
    # ============================================================

    def add_password(self, user_id: int, service: str, email: str,
                     password: str, category: str = "otros",
                     notes: str = "") -> Optional[Dict]:
        """Añade una nueva contraseña al vault del usuario."""
        user_key = str(user_id)
        if user_key not in self.data:
            self.data[user_key] = self._create_user_structure()

        entry = {
            "id": secrets.token_hex(8),
            "service": service,
            "email": email,
            "password": password,
            "category": category,
            "notes": notes,
            "created_at": datetime.now().isoformat(),
            "last_modified": datetime.now().isoformat(),
            "strength": self._check_strength(password),
            "view_count": 0,
            "copy_count": 0,
            "last_used": None
        }

        self.data[user_key]["passwords"].append(entry)
        self.data[user_key]["stats"]["total_added"] += 1
        self.data[user_key]["stats"]["last_access"] = datetime.now().isoformat()
        self._save_data()
        return entry

    def get_password_by_id(self, user_id: int, entry_id: str) -> Optional[Dict]:
        """Obtiene una contraseña por su ID."""
        for pwd in self.get_passwords(user_id):
            if pwd["id"] == entry_id:
                return pwd
        return None

    def get_passwords(self, user_id: int, category: Optional[str] = None,
                      search_term: Optional[str] = None) -> List[Dict]:
        """Obtiene contraseñas con filtros opcionales."""
        passwords = self.get_user_data(user_id).get("passwords", [])

        if category and category != "todas":
            passwords = [p for p in passwords if p["category"] == category]

        if search_term:
            search_lower = search_term.lower()
            passwords = [
                p for p in passwords
                if (search_lower in p["service"].lower() or
                    search_lower in p["email"].lower() or
                    search_lower in p.get("notes", "").lower() or
                    search_lower in CATEGORIES.get(p["category"], "").lower())
            ]

        return passwords

    def delete_password(self, user_id: int, entry_id: str) -> bool:
        """Elimina una contraseña por ID."""
        user_key = str(user_id)
        passwords = self.data[user_key]["passwords"]
        original_len = len(passwords)
        self.data[user_key]["passwords"] = [
            p for p in passwords if p["id"] != entry_id
        ]
        if len(self.data[user_key]["passwords"]) < original_len:
            self._save_data()
            return True
        return False

    def update_stats(self, user_id: int, entry_id: str, action: str) -> bool:
        """Actualiza contadores de uso (view o copy)."""
        user_key = str(user_id)
        for pwd in self.data[user_key]["passwords"]:
            if pwd["id"] == entry_id:
                if action == "view":
                    pwd["view_count"] += 1
                    self.data[user_key]["stats"]["total_views"] += 1
                elif action == "copy":
                    pwd["copy_count"] += 1
                    self.data[user_key]["stats"]["total_copies"] += 1
                pwd["last_used"] = datetime.now().isoformat()
                self._save_data()
                return True
        return False

    # ============================================================
    # ESTADÍSTICAS Y ALERTAS
    # ============================================================

    def get_security_alerts(self, user_id: int) -> List[Dict]:
        """Genera alertas de seguridad para el usuario."""
        alerts = []
        passwords = self.get_passwords(user_id)
        now = datetime.now()

        for pwd in passwords:
            created = datetime.fromisoformat(pwd["created_at"])
            age_days = (now - created).days

            if age_days > 90:
                alerts.append({
                    "type": "old_password",
                    "service": pwd["service"],
                    "days": age_days,
                    "message": f"🔴 '{pwd['service']}' tiene {age_days} días. ¡Cámbiala!"
                })

            if pwd["strength"] == "débil":
                alerts.append({
                    "type": "weak_password",
                    "service": pwd["service"],
                    "message": f"🟡 '{pwd['service']}' tiene contraseña débil."
                })

        # Detectar duplicados
        services = [p["service"] for p in passwords]
        for dup in set(s for s in services if services.count(s) > 1):
            alerts.append({
                "type": "duplicate",
                "service": dup,
                "message": f"🟠 '{dup}' tiene múltiples entradas."
            })

        return alerts

    def get_category_stats(self, user_id: int) -> Dict[str, int]:
        """Retorna conteo de contraseñas por categoría."""
        passwords = self.get_passwords(user_id)
        stats = {cat: 0 for cat in CATEGORIES.keys()}
        for p in passwords:
            stats[p["category"]] = stats.get(p["category"], 0) + 1
        return stats

    def get_user_data(self, user_id: int) -> Dict:
        """Obtiene todos los datos de un usuario."""
        return self.data.get(str(user_id), {})

    # ============================================================
    # EXPORTAR / IMPORTAR
    # ============================================================

    def export_to_csv(self, user_id: int, filename: str) -> Optional[str]:
        """Exporta contraseñas a CSV. Retorna la ruta del archivo."""
        passwords = self.get_passwords(user_id)
        if not passwords:
            return None

        filepath = os.path.join(EXPORT_DIR, filename)
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Servicio", "Email", "Contraseña", "Categoría", "Notas",
                "Fortaleza", "Creado", "Vistas", "Copias"
            ])
            for p in passwords:
                writer.writerow([
                    p["service"], p["email"], p["password"],
                    CATEGORIES.get(p["category"], p["category"]),
                    p.get("notes", ""), p["strength"],
                    p["created_at"][:10], p["view_count"], p["copy_count"]
                ])
        return filepath

    def import_from_csv(self, user_id: int, filepath: str) -> int:
        """Importa contraseñas desde CSV. Retorna cantidad importada."""
        imported = 0
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    service = row.get("Servicio", "Desconocido")
                    email = row.get("Email", "")
                    password = row.get("Contraseña", "")
                    category = row.get("Categoría", "otros")
                    notes = row.get("Notas", "")

                    # Mapear categoría
                    cat_key = "otros"
                    for key, val in CATEGORIES.items():
                        if val.replace(" ", "").lower() in category.lower().replace(" ", ""):
                            cat_key = key
                            break

                    self.add_password(user_id, service, email, password, cat_key, notes)
                    imported += 1
            return imported
        except Exception as e:
            logger.error(f"Error importando CSV: {e}")
            return 0

    # ============================================================
    # UTILIDADES
    # ============================================================

    @staticmethod
    def _check_strength(password: str) -> str:
        """Evalúa la fortaleza de una contraseña."""
        score = 0
        if len(password) >= 12: score += 1
        if re.search(r"[A-Z]", password): score += 1
        if re.search(r"[a-z]", password): score += 1
        if re.search(r"\d", password): score += 1
        if re.search(r'[!@#$%^&*(),.?":{}|<>]', password): score += 1

        if score >= 5: return "muy fuerte"
        elif score >= 4: return "fuerte"
        elif score >= 3: return "media"
        else: return "débil"


# Instancia global del vault
vault = PasswordVault()
