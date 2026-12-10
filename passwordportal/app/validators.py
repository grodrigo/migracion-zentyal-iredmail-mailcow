import re

import config


PASSWORDS_PROHIBIDAS = {
    "12345678",
    "123456789",
    "password",
    "qwerty",
    "admin",
    "administrador"
}


def validar_correo(correo):
    return correo.lower().endswith(
        "@" + config.DOMINIO
    )


def validar_password(correo, password):
    if not config.VALIDATE_PASSWORD_RESTRICTIONS:
        return None

    if len(password) < config.MIN_PASSWORD_LENGTH:
        return (
            f"La contraseña debe tener al menos "
            f"{config.MIN_PASSWORD_LENGTH} caracteres"
        )

    if not re.search(r"[A-Z]", password):
        return "Debe contener una mayúscula"

    if not re.search(r"[a-z]", password):
        return "Debe contener una minúscula"

    if not re.search(r"[0-9]", password):
        return "Debe contener un número"

    if not re.search(r"[^A-Za-z0-9]", password):
        return "Debe contener un símbolo"

    usuario = correo.split("@")[0].lower()

    if usuario in password.lower():
        return (
            "La contraseña no debe contener "
            "el nombre de usuario"
        )

    if password.lower() in PASSWORDS_PROHIBIDAS:
        return "Contraseña demasiado débil"

    return None
