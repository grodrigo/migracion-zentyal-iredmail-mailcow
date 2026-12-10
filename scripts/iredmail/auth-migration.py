#!/usr/bin/env python3
"""
Authentication flow

1. Authenticate against local iRedMail LDAP.
2. If successful:
   login.
3. Otherwise authenticate against Zentyal LDAP.
4. If successful:
   update local LDAP password.
5. Authenticate again against local LDAP.
6. Return success.

This implements Just-In-Time password migration.


Installation

1. Install this script as:

   /usr/local/bin/auth-migration.py

2. Create the configuration file:

   /etc/auth-migration.conf

   using config/auth-migration.conf.example as a template.

3. Configure Dovecot to use this script as the passdb:

   passdb {
       driver = checkpassword
       args = /usr/local/bin/auth-migration.py
   }

   The existing LDAP passdb for normal users must be removed or
   commented out. The LDAP userdb must remain enabled.

4. Ensure the script is executable:

   chown root:root /usr/local/bin/auth-migration.py
   chmod 755 /usr/local/bin/auth-migration.py

5. Protect the configuration file because it contains credentials:

   chown root:root /etc/auth-migration.conf
   chmod 600 /etc/auth-migration.conf

6. Verify the Dovecot configuration:

   doveconf -n

7. Restart Dovecot after the configuration has been validated:

   systemctl restart dovecot

The script requires Dovecot's checkpassword interface and receives the
checkpassword-reply program as its first argument.

The script also returns the mailbox UID/GID through checkpassword-reply.
The values configured in the script must match the UID/GID used by the
local iRedMail virtual mailboxes.
"""

import os
import sys
import ldap
import base64
import hashlib
import secrets
import configparser

from datetime import datetime
from ldap.filter import escape_filter_chars


# ------------------------------------------------------------
# Exit codes
# ------------------------------------------------------------

# Authentication failed
AUTH_FAILED = 1

# Temporary/internal error
# Used when an LDAP server is unavailable or a migration
# operation cannot be completed.
TEMPORARY_FAILURE = 111


# ------------------------------------------------------------
# Configuration
# ------------------------------------------------------------

CONFIG_FILE = "/etc/auth-migration.conf"

config = configparser.ConfigParser()

if not config.read(CONFIG_FILE):
    print(
        f"Unable to read configuration file: {CONFIG_FILE}",
        file=sys.stderr
    )
    sys.exit(TEMPORARY_FAILURE)


# ------------------------------------------------------------
# General
# ------------------------------------------------------------

DEBUG = config.getboolean("general", "debug")
LOG_FILE = config.get("general", "log_file")
VERIFY_AFTER_UPDATE = config.getboolean(
    "general",
    "verify_after_update"
)
# PASSWORD_SCHEME = config.get("general", "password_scheme")
LOGIN_ATTRIBUTE = config.get("general", "login_attribute")


# ------------------------------------------------------------
# Local LDAP
# ------------------------------------------------------------

LOCAL_URI = config.get("local", "uri")
LOCAL_BIND_DN = config.get("local", "bind_dn")
LOCAL_BIND_PASSWORD = config.get("local", "bind_password")
LOCAL_BASE_DN = config.get("local", "base_dn")
LOCAL_PASSWORD_ATTRIBUTE = config.get(
    "local",
    "password_attribute"
)


# ------------------------------------------------------------
# Zentyal LDAP
# ------------------------------------------------------------

ZENTYAL_URI = config.get("zentyal", "uri")
# ZENTYAL_BIND_DN = config.get("zentyal", "bind_dn")
# ZENTYAL_BIND_PASSWORD = config.get(
#     "zentyal",
#     "bind_password"
# )
ZENTYAL_BASE_DN = config.get("zentyal", "base_dn")


# ------------------------------------------------------------
# LDAP filter
# ------------------------------------------------------------

def build_user_filter(user):
    """
    Build a safe LDAP filter using an escaped username.
    """

    return f"({LOGIN_ATTRIBUTE}={escape_filter_chars(user)})"


# ------------------------------------------------------------
# Utility functions
# ------------------------------------------------------------

def debug(message):
    if DEBUG:
        log(message)


def log(message):
    """
    Write a timestamped message to stderr and to the log file.
    """

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}"

    # Always send to stderr so Dovecot can log it.
    print(line, file=sys.stderr)

    # Also try to write to the configured log file.
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def read_credentials():
    """
    Read username and password sent by Dovecot checkpassword.
    """

    try:
        data = os.read(3, 4096)
    except Exception as e:
        log(f"Unable to read credentials: {e}")
        return None, None

    if not data:
        return None, None

    parts = data.split(b"\0")

    if len(parts) < 2:
        return None, None

    try:
        user = parts[0].decode("utf-8")
        password = parts[1].decode("utf-8")
    except UnicodeDecodeError:
        log("Invalid UTF-8 credentials received")
        return None, None

    return user, password


# ------------------------------------------------------------
# LDAP connection
# ------------------------------------------------------------

def ldap_connect(uri, bind_dn=None, bind_password=None):
    """
    Connect to an LDAP server and optionally perform the bind.
    """

    conn = ldap.initialize(uri)

    conn.protocol_version = ldap.VERSION3
    conn.set_option(ldap.OPT_REFERRALS, 0)

    # Keep authentication attempts short.
    conn.set_option(ldap.OPT_NETWORK_TIMEOUT, 2)
    conn.set_option(ldap.OPT_TIMEOUT, 2)

    if bind_dn:
        debug(f"LDAP bind to {uri} as {bind_dn}")
        conn.simple_bind_s(bind_dn, bind_password)

    return conn


# ------------------------------------------------------------
# Local LDAP
# ------------------------------------------------------------

def get_local_dn(user):
    """
    Search a user in the local LDAP.

    Returns:
        DN if found
        None if user does not exist

    Raises:
        LDAP exception if the local LDAP cannot be reached.
    """

    conn = ldap_connect(
        LOCAL_URI,
        LOCAL_BIND_DN,
        LOCAL_BIND_PASSWORD
    )

    try:
        result = conn.search_s(
            LOCAL_BASE_DN,
            ldap.SCOPE_SUBTREE,
            build_user_filter(user)
        )

        if not result:
            debug(f"User '{user}' not found in local LDAP")
            return None

        dn, attrs = result[0]

        debug(f"LOCAL DN={dn}")

        return dn

    finally:
        conn.unbind_s()


def auth_local(dn, password):
    """
    Authenticate against the local LDAP.

    Returns:
        True  = authentication successful
        False = password rejected

    Raises:
        LDAP exception for infrastructure errors.
    """

    if dn is None:
        return False

    try:
        conn = ldap_connect(
            LOCAL_URI,
            dn,
            password
        )

        conn.unbind_s()

        debug("LOCAL AUTH OK")

        return True

    except ldap.INVALID_CREDENTIALS:

        debug("LOCAL AUTH FAILED")

        return False

    except Exception as e:

        log(f"LOCAL LDAP ERROR: {e}")

        raise


# ------------------------------------------------------------
# Zentyal LDAP
# ------------------------------------------------------------

def auth_zentyal(user, password):
    """
    Authenticate a user against the Zentyal LDAP.

    Returns:
        True  = authentication successful
        False = password rejected

    Raises:
        LDAP exception for infrastructure errors.
    """

    uid = user.split("@", 1)[0]

    dn = f"uid={uid},ou=Users,{ZENTYAL_BASE_DN}"

    debug(f"Connecting to {ZENTYAL_URI}")

    try:

        conn = ldap_connect(
            ZENTYAL_URI,
            dn,
            password
        )

        conn.unbind_s()

        debug("ZENTYAL AUTH OK")

        return True

    except ldap.INVALID_CREDENTIALS:

        debug("ZENTYAL AUTH FAILED")

        return False

    except Exception as e:

        log(f"ZENTYAL LDAP ERROR: {e}")

        # Do not treat an LDAP/server/network error as
        # an incorrect password.
        raise


# ------------------------------------------------------------
# Password migration
# ------------------------------------------------------------

def update_local_password(dn, old_password, new_password):
    """
    Replace the local LDAP password with the password
    authenticated against Zentyal.
    """

    conn = ldap_connect(
        LOCAL_URI,
        dn,
        old_password
    )

    try:

        hashed = generate_ssha(new_password).encode()

        conn.modify_s(
            dn,
            [
                (
                    ldap.MOD_REPLACE,
                    LOCAL_PASSWORD_ATTRIBUTE,
                    [hashed]
                )
            ]
        )

        return True

    finally:
        conn.unbind_s()


def generate_ssha(password):
    """
    Generate an OpenLDAP compatible SSHA password hash.
    """

    salt = secrets.token_bytes(4)

    digest = hashlib.sha1(
        password.encode("utf-8") + salt
    ).digest()

    return "{SSHA}" + base64.b64encode(
        digest + salt
    ).decode("ascii")


# ------------------------------------------------------------
# Main authentication flow
# ------------------------------------------------------------

def main():

    if len(sys.argv) < 2:
        log("Missing checkpassword-reply argument")
        sys.exit(TEMPORARY_FAILURE)

    checkpassword_reply = sys.argv[1]

    user, password = read_credentials()

    if not user:
        log("No credentials received")
        sys.exit(AUTH_FAILED)

    log(f"LOGIN={user}")

    #
    # Buscar usuario en LDAP local
    #

    try:

        local_dn = get_local_dn(user)

    except Exception:

        log("LOCAL LDAP unavailable")

        sys.exit(TEMPORARY_FAILURE)

    if local_dn is None:

        log("User not found in local LDAP")

        sys.exit(AUTH_FAILED)

    #
    # ¿La contraseña local ya es correcta?
    #

    try:

        local_auth = auth_local(local_dn, password)

    except Exception:

        log("LOCAL LDAP unavailable during authentication")

        sys.exit(TEMPORARY_FAILURE)

    if local_auth:

        log("LOCAL LOGIN")

        os.environ["userdb_uid"] = "2000"
        os.environ["userdb_gid"] = "2000"
        os.environ["EXTRA"] = "userdb_uid userdb_gid"

        os.execv(
            checkpassword_reply,
            [checkpassword_reply]
        )

    #
    # La contraseña local no coincide.
    #
    # Intentar autenticar contra Zentyal.
    #

    try:

        zentyal_auth = auth_zentyal(user, password)

    except Exception:

        log("ZENTYAL LDAP unavailable")

        # Important:
        # Do NOT treat an unavailable Zentyal server
        # as an incorrect password.
        sys.exit(TEMPORARY_FAILURE)

    if not zentyal_auth:

        log(
            "Authentication failed in local LDAP and Zentyal"
        )

        sys.exit(AUTH_FAILED)

    log("ZENTYAL LOGIN")

    #
    # Actualizar contraseña en iRedMail
    #

    LOCAL_INITIAL_PASSWORD = config.get(
        "local",
        "initial_password"
    )

    try:

        update_local_password(
            local_dn,
            LOCAL_INITIAL_PASSWORD,
            password
        )

    except Exception as e:

        log(f"PASSWORD UPDATE FAILED: {e}")

        sys.exit(TEMPORARY_FAILURE)

    #
    # Verificar que quedó correctamente sincronizada
    #

    if VERIFY_AFTER_UPDATE:

        try:

            if not auth_local(local_dn, password):

                log("LOCAL RECHECK FAILED")

                sys.exit(TEMPORARY_FAILURE)

        except Exception as e:

            log(
                f"LOCAL RECHECK LDAP ERROR: {e}"
            )

            sys.exit(TEMPORARY_FAILURE)

    log("PASSWORD MIGRATED")

    os.environ["userdb_uid"] = "2000"
    os.environ["userdb_gid"] = "2000"
    os.environ["EXTRA"] = "userdb_uid userdb_gid"

    os.execv(
        checkpassword_reply,
        [checkpassword_reply]
    )


if __name__ == "__main__":
    main()