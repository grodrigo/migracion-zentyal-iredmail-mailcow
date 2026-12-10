import logging

import requests

import config


def validar_recaptcha(token):
    if not config.RECAPTCHA_ENABLED:
        return True, ""

    try:
        r = requests.post(
            "https://www.google.com/recaptcha/api/siteverify",
            data={
                "secret": config.RECAPTCHA_SECRET_KEY,
                "response": token
            },
            timeout=10
        )

        resultado = r.json()

        if not resultado.get("success"):
            return False, "RECAPTCHA_FAILED"

        if resultado.get("action") != "change_password":
            return False, "RECAPTCHA_ACTION"

        score = resultado.get("score", 0)

        if score < config.RECAPTCHA_MIN_SCORE:
            return (
                False,
                f"RECAPTCHA_SCORE_{score}"
            )

        return True, ""

    except Exception as e:
        logging.error(
            f"RECAPTCHA ERROR {str(e)}"
        )

        return False, "RECAPTCHA_EXCEPTION"
