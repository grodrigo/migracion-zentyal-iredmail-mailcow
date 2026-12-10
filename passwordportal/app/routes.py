from flask import render_template, request

import config
from audit import registrar
from captcha import validar_recaptcha
from password_service import (
    actualizar_authsource_mailcow,
    cambiar_password,
    crear_usuario_mailcow_ldap,
    _targets_from_config
)


def _render_index(mensaje=None, mensaje_tipo=None):
    return render_template(
        "index.html",
        mensaje=mensaje,
        mensaje_tipo=mensaje_tipo,
        recaptcha_enabled=config.RECAPTCHA_ENABLED,
        recaptcha_site_key=config.RECAPTCHA_SITE_KEY,
        target_defaults=_targets_from_config()
    )


def _validar_recaptcha_form(correo=""):
    if not config.RECAPTCHA_ENABLED:
        return True, ""

    token = request.form.get(
        "g-recaptcha-response",
        ""
    )

    return validar_recaptcha(
        token
    )


def _password_targets_from_form():
    return {
        "zentyal": "target_zentyal" in request.form,
        "iredmail": "target_iredmail" in request.form,
        "mailcow_api": "target_mailcow_api" in request.form,
        "mailcow_idp_openldap": (
            "target_mailcow_idp_openldap" in request.form
        )
    }


def register_routes(app, limiter):
    @app.route("/", methods=["GET", "POST"])
    @limiter.limit("5 per minute")
    def index():
        mensaje = None
        mensaje_tipo = None

        if request.method == "POST":
            ip = request.remote_addr
            action = request.form.get("action", "change_password")
            correo = (
                request.form.get("correo", "")
                .strip()
                .lower()
            )

            ok, motivo = _validar_recaptcha_form(correo)

            if not ok:
                mensaje = (
                    "No fue posible validar "
                    "la solicitud."
                )

                mensaje_tipo = "error"

                registrar(
                    ip,
                    correo,
                    motivo
                )

                return _render_index(
                    mensaje,
                    mensaje_tipo
                )

            if action == "change_password":
                mensaje, mensaje_tipo, resultado = cambiar_password(
                    correo,
                    request.form["actual"],
                    request.form["nueva"],
                    request.form["nueva2"],
                    targets=_password_targets_from_form()
                )

            elif action == "mailcow_authsource":
                mensaje, mensaje_tipo, resultado = (
                    actualizar_authsource_mailcow(
                        request.form.get("authsource", ""),
                        correos_texto=request.form.get("correos", ""),
                        dominio=request.form.get("dominio", ""),
                        confirmar_todos=(
                            "confirmar_todos" in request.form
                        )
                    )
                )

            elif action == "create_mailcow_ldap_user":
                correo = (
                    request.form.get("ldap_correo", "")
                    .strip()
                    .lower()
                )

                mensaje, mensaje_tipo, resultado = (
                    crear_usuario_mailcow_ldap(
                        correo,
                        request.form.get("ldap_password", ""),
                        request.form.get("ldap_password2", ""),
                        nombre=request.form.get("ldap_nombre", "")
                    )
                )

            else:
                mensaje = "Acción inválida"
                mensaje_tipo = "error"
                resultado = "INVALID_ACTION"

            registrar(
                ip,
                correo,
                resultado
            )

        return _render_index(
            mensaje,
            mensaje_tipo
        )
