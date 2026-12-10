import logging

import config
from password_backends import (
    cambiar_mailcow_authsource,
    cambiar_password_iredmail,
    cambiar_password_mailcow_api,
    cambiar_password_mailcow_idp_openldap,
    cambiar_password_zentyal,
    crear_usuario_mailcow_idp_openldap,
    ldap_login_zentyal
)
from validators import validar_correo, validar_password


DEFAULT_TARGETS = {
    "zentyal": "Zentyal",
    "iredmail": "iRedMail",
    "mailcow_api": "Mailcow API",
    "mailcow_idp_openldap": "Mailcow IdP OpenLDAP"
}


def _targets_from_config():
    return {
        "zentyal": config.CHANGE_ZENTYAL_PASSWORD,
        "iredmail": config.CHANGE_IREDMAIL_PASSWORD,
        "mailcow_api": config.CHANGE_MAILCOW_API_PASSWORD,
        "mailcow_idp_openldap": config.CHANGE_MAILCOW_IDP_OPENLDAP_PASSWORD
    }


def cambiar_password(correo, actual, nueva, nueva2, targets=None):
    if targets is None:
        targets = _targets_from_config()

    if not validar_correo(correo):
        return "Correo inválido", "error", "INVALID_MAIL"

    if nueva != nueva2:
        return (
            "Las contraseñas no coinciden",
            "error",
            "MISMATCH"
        )

    error = validar_password(correo, nueva)

    if error:
        return error, "error", "WEAK_PASSWORD"

    if not any(targets.values()):
        return (
            "Seleccioná al menos un destino para cambiar la contraseña",
            "error",
            "NO_TARGETS"
        )

    if not ldap_login_zentyal(correo, actual):
        return (
            "La contraseña actual es incorrecta",
            "error",
            "BAD_PASSWORD"
        )

    ok, err = cambiar_password_zentyal(
        correo,
        actual,
        nueva,
        enabled=targets.get("zentyal", False)
    )

    if not ok:
        logging.error(
            f"ZENTYAL LDAP ERROR user={correo} error={err}"
        )

        return (
            "Error al actualizar la contraseña en Zentyal",
            "error",
            "ZENTYAL_ERROR"
        )

    ok2, err2 = cambiar_password_iredmail(
        correo,
        nueva,
        enabled=targets.get("iredmail", False)
    )

    if not ok2:
        logging.error(
            f"IREDMAIL LDAP ERROR user={correo} error={err2}"
        )

        return (
            "La contraseña fue actualizada en Zentyal pero falló iRedMail",
            "error",
            "IREDMAIL_ERROR"
        )

    logging.info(f"MAILCOW_API_CHANGE start user={correo}")

    ok3, err3 = cambiar_password_mailcow_api(
        correo,
        nueva,
        enabled=targets.get("mailcow_api", False)
    )

    logging.info(
        f"MAILCOW_API_CHANGE result={ok3} error={err3}"
    )

    if not ok3:
        logging.error(
            f"MAILCOW API ERROR user={correo} error={err3}"
        )

        return (
            "Contraseña actualizada en Zentyal e iRedMail pero falló Mailcow API",
            "danger",
            "MAILCOW_API_ERROR"
        )

    logging.info(
        f"MAILCOW_IDP_OPENLDAP_CHANGE start user={correo}"
    )

    ok4, err4 = cambiar_password_mailcow_idp_openldap(
        correo,
        nueva,
        enabled=targets.get("mailcow_idp_openldap", False)
    )

    logging.info(
        f"MAILCOW_IDP_OPENLDAP_CHANGE result={ok4} error={err4}"
    )

    if not ok4:
        logging.error(
            f"MAILCOW IDP OPENLDAP ERROR user={correo} error={err4}"
        )

        return (
            "Contraseña actualizada en Zentyal e iRedMail pero falló el IdP OpenLDAP de Mailcow",
            "danger",
            "MAILCOW_IDP_OPENLDAP_ERROR"
        )

    destinos = [
        label
        for key, label in DEFAULT_TARGETS.items()
        if targets.get(key, False)
    ]

    return (
        "Contraseña modificada correctamente en " + ", ".join(destinos),
        "success",
        "SUCCESS"
    )


def actualizar_authsource_mailcow(
    authsource,
    correos_texto="",
    dominio="",
    confirmar_todos=False
):
    correos = [
        correo.strip().lower()
        for correo in correos_texto.replace(",", "\n").splitlines()
        if correo.strip()
    ]
    dominio = dominio.strip().lower()

    if not correos and not dominio and not confirmar_todos:
        return (
            "Para actualizar todos los mailboxes tenés que marcar la confirmación",
            "error",
            "MAILCOW_AUTHSOURCE_CONFIRM_REQUIRED"
        )

    for correo in correos:
        if not validar_correo(correo):
            return (
                f"Correo inválido en lista: {correo}",
                "error",
                "INVALID_MAILCOW_AUTH_SOURCE_MAIL"
            )

    ok, err, filas = cambiar_mailcow_authsource(
        authsource,
        correos=correos,
        dominio=dominio or None
    )

    if not ok:
        logging.error(
            f"MAILCOW_AUTHSOURCE_ERROR authsource={authsource} error={err}"
        )

        return (
            f"Error al actualizar authsource: {err}",
            "error",
            "MAILCOW_AUTHSOURCE_ERROR"
        )

    return (
        f"Authsource actualizado a {authsource} en {filas} mailbox(es)",
        "success",
        "MAILCOW_AUTHSOURCE_SUCCESS"
    )


def crear_usuario_mailcow_ldap(correo, password, password2, nombre=""):
    correo = correo.strip().lower()

    if not validar_correo(correo):
        return "Correo inválido", "error", "INVALID_MAIL"

    if password != password2:
        return (
            "Las contraseñas no coinciden",
            "error",
            "MISMATCH"
        )

    error = validar_password(correo, password)

    if error:
        return error, "error", "WEAK_PASSWORD"

    ok, err = crear_usuario_mailcow_idp_openldap(
        correo,
        password,
        nombre=nombre.strip()
    )

    if not ok:
        logging.error(
            f"MAILCOW_IDP_OPENLDAP_CREATE_ERROR user={correo} error={err}"
        )

        return (
            f"Error al crear usuario LDAP: {err}",
            "error",
            "MAILCOW_IDP_OPENLDAP_CREATE_ERROR"
        )

    return (
        "Usuario creado en el IdP OpenLDAP de Mailcow",
        "success",
        "MAILCOW_IDP_OPENLDAP_CREATE_SUCCESS"
    )
