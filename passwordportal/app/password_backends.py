import base64
import hashlib
import logging
import os
import subprocess
import tempfile

import requests
import pymysql
from ldap3 import (
    ALL_ATTRIBUTES,
    Connection,
    MODIFY_REPLACE,
    Server
)
from ldap3.utils.conv import escape_filter_chars
from ldap3.utils.dn import escape_rdn

import config


def ldap_login_zentyal(correo, password):
    uid = correo.split("@")[0]

    dn = (
        f"uid={uid},"
        f"ou=Users,"
        f"dc=example,dc=org"
    )

    r = subprocess.run(
        [
            "ldapwhoami",
            "-x",
            "-H",
            f"ldap://{config.LDAP_HOST}:{config.LDAP_PORT}",
            "-D",
            dn,
            "-w",
            password
        ],
        capture_output=True,
        text=True,
        timeout=15
    )

    return r.returncode == 0


def cambiar_password_zentyal(correo, actual, nueva, enabled=None):
    if enabled is None:
        enabled = config.CHANGE_ZENTYAL_PASSWORD

    if not enabled:
        return True, ""

    uid = correo.split("@")[0]

    dn = (
        f"uid={uid},"
        f"ou=Users,"
        f"dc=example,dc=org"
    )

    r = subprocess.run(
        [
            "ldappasswd",
            "-x",
            "-H",
            f"ldap://{config.LDAP_HOST}:{config.LDAP_PORT}",
            "-D",
            dn,
            "-w",
            actual,
            "-s",
            nueva
        ],
        capture_output=True,
        text=True,
        timeout=20
    )

    return (
        r.returncode == 0,
        r.stderr
    )


def generar_ssha(password):
    salt = os.urandom(4)

    digest = hashlib.sha1(
        password.encode() + salt
    ).digest()

    return (
        "{SSHA}" +
        base64.b64encode(
            digest + salt
        ).decode()
    )


def cambiar_password_iredmail(correo, nueva, enabled=None):
    if enabled is None:
        enabled = config.CHANGE_IREDMAIL_PASSWORD

    if not enabled:
        return True, ""

    ssha = generar_ssha(nueva)

    dn = (
        f"mail={correo},"
        f"ou=Users,"
        f"domainName={config.DOMINIO},"
        f"o=domains,"
        f"dc=example,dc=org"
    )

    ldif = f"""dn: {dn}
changetype: modify
replace: userPassword
userPassword: {ssha}
"""

    with tempfile.NamedTemporaryFile(
        mode="w",
        delete=False
    ) as f:
        f.write(ldif)
        ldif_file = f.name

    try:
        r = subprocess.run(
            [
                "ldapmodify",
                "-x",
                "-H",
                config.IREDMAIL_URI,
                "-D",
                config.IREDMAIL_MANAGER_DN,
                "-w",
                config.IREDMAIL_MANAGER_PASSWORD,
                "-f",
                ldif_file
            ],
            capture_output=True,
            text=True,
            timeout=20
        )

        return (
            r.returncode == 0,
            r.stderr
        )

    finally:
        try:
            os.remove(ldif_file)
        except OSError:
            pass


def cambiar_password_mailcow_api(correo, nueva, enabled=None):
    if enabled is None:
        enabled = config.CHANGE_MAILCOW_API_PASSWORD

    if not enabled:
        return True, ""

    url = (
        f"{config.MAILCOW_URL}"
        "/api/v1/edit/mailbox"
    )

    payload = {
        "items": [correo],
        "attr": {
            "password": nueva,
            "password2": nueva
        }
    }

    headers = {
        "X-API-Key": config.MAILCOW_API_KEY,
        "Content-Type": "application/json"
    }

    try:
        r = requests.post(
            url,
            headers=headers,
            json=payload,
            verify=False,
            timeout=20
        )

        return (
            r.status_code == 200,
            r.text
        )

    except Exception as e:
        return (
            False,
            str(e)
        )


def cambiar_password_mailcow_idp_openldap(correo, nueva, enabled=None):
    if enabled is None:
        enabled = config.CHANGE_MAILCOW_IDP_OPENLDAP_PASSWORD

    if not enabled:
        return True, ""

    try:
        logging.info(
            f"MAILCOW_IDP_OPENLDAP_CHANGE connect uri={config.OPENLDAP_URI} "
            f"base={config.OPENLDAP_USERS_BASE}"
        )

        server = Server(
            config.OPENLDAP_URI
        )

        conn = Connection(
            server,
            config.OPENLDAP_BIND_DN,
            config.OPENLDAP_BIND_PASSWORD,
            auto_bind=True
        )

        conn.search(
            config.OPENLDAP_USERS_BASE,
            f"(mail={escape_filter_chars(correo)})",
            attributes=ALL_ATTRIBUTES
        )

        if not conn.entries:
            return (
                False,
                "Usuario LDAP no encontrado"
            )

        dn = conn.entries[0].entry_dn
        logging.info(f"MAILCOW_IDP_OPENLDAP_CHANGE dn={dn}")

        ok = conn.modify(
            dn,
            {
                "userPassword": [
                    (
                        MODIFY_REPLACE,
                        [nueva]
                    )
                ]
            }
        )

        logging.info(
            f"MAILCOW_IDP_OPENLDAP_CHANGE modify_ok={ok} "
            f"result={conn.result}"
        )

        if not ok:
            return (
                False,
                str(conn.result)
            )

        verify_conn = Connection(
            server,
            dn,
            nueva,
            auto_bind=True
        )
        verify_conn.unbind()

        return (
            True,
            ""
        )

    except Exception as e:
        return (
            False,
            str(e)
        )


def cambiar_password_mailcow(correo, nueva):
    return cambiar_password_mailcow_api(correo, nueva)


def cambiar_password_openldap(correo, nueva):
    return cambiar_password_mailcow_idp_openldap(correo, nueva)


def _mailcow_db_conn():
    return pymysql.connect(
        host=config.MAILCOW_DB_HOST,
        port=config.MAILCOW_DB_PORT,
        user=config.MAILCOW_DB_USER,
        password=config.MAILCOW_DB_PASSWORD,
        database=config.MAILCOW_DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=10,
        read_timeout=20,
        write_timeout=20
    )


def cambiar_mailcow_authsource(authsource, correos=None, dominio=None):
    if authsource not in {"ldap", "mailcow"}:
        return False, "Authsource inválido", 0

    condiciones = []
    parametros = [authsource]

    if correos:
        placeholders = ", ".join(["%s"] * len(correos))
        condiciones.append(f"username IN ({placeholders})")
        parametros.extend(correos)

    if dominio:
        condiciones.append("domain = %s")
        parametros.append(dominio)

    where = ""
    if condiciones:
        where = " WHERE " + " AND ".join(condiciones)

    sql = f"UPDATE mailbox SET authsource = %s{where}"

    try:
        with _mailcow_db_conn() as conn:
            with conn.cursor() as cursor:
                filas = cursor.execute(sql, parametros)
            conn.commit()

        return True, "", filas

    except Exception as e:
        return False, str(e), 0


def crear_usuario_mailcow_idp_openldap(correo, password, nombre=""):
    uid = correo.split("@")[0]
    cn = uid
    sn = nombre or uid
    display_name = nombre or uid

    dn = (
        f"cn={escape_rdn(cn)},"
        f"{config.OPENLDAP_USERS_BASE}"
    )

    atributos = {
        "cn": cn,
        "sn": sn,
        "uid": uid,
        "mail": correo,
        "displayName": display_name,
        "userPassword": password
    }

    try:
        server = Server(
            config.OPENLDAP_URI
        )

        conn = Connection(
            server,
            config.OPENLDAP_BIND_DN,
            config.OPENLDAP_BIND_PASSWORD,
            auto_bind=True
        )

        conn.search(
            config.OPENLDAP_USERS_BASE,
            f"(mail={escape_filter_chars(correo)})"
        )

        if conn.entries:
            return False, "El usuario ya existe en OpenLDAP"

        ok = conn.add(
            dn,
            [
                "top",
                "person",
                "organizationalPerson",
                "inetOrgPerson"
            ],
            atributos
        )

        logging.info(
            f"MAILCOW_IDP_OPENLDAP_CREATE user={correo} "
            f"dn={dn} ok={ok} result={conn.result}"
        )

        if not ok:
            return False, str(conn.result)

        verify_conn = Connection(
            server,
            dn,
            password,
            auto_bind=True
        )
        verify_conn.unbind()

        return True, ""

    except Exception as e:
        return False, str(e)
