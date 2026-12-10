import logging

import config


def configure_logging():
    logging.basicConfig(
        filename=config.LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s %(message)s"
    )


def registrar(ip, correo, resultado):
    logging.info(
        f"IP={ip} USER={correo} RESULT={resultado}"
    )
