#!/usr/bin/env python3

import csv
import os

BASE_DN = "dc=example,dc=org"
USERS_OU = f"ou=Users,{BASE_DN}"

# Contraseña inicial/provisoria utilizada durante la PoC.
# Debe cambiarse por el valor realmente utilizado si se conserva
# el script para reproducir la prueba.
INITIAL_PASSWORD = os.environ.get("INITIAL_PASSWORD", "CHANGE_ME")

CSV_FILE = "./work/usuarios.csv"


def ldif_value(value: str) -> str:
    """
    Convierte valores básicos a una representación segura para LDIF.
    Para los datos utilizados en la PoC alcanza con escapar
    barra inversa, saltos de línea y caracteres iniciales especiales.
    """
    value = str(value).replace("\\", "\\5c")
    value = value.replace("\n", "\\0a")
    value = value.replace("\r", "\\0d")

    if value.startswith(" "):
        value = "\\20" + value[1:]
    elif value.startswith(":"):
        value = "\\3a" + value[1:]
    elif value.startswith("<"):
        value = "\\3c" + value[1:]

    return value


with open(CSV_FILE, newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    for user in reader:
        uid = user["uid"].strip()
        cn = user["cn"].strip()
        sn = user["sn"].strip()
        given_name = user["givenName"].strip()
        mail = user["mail"].strip()

        employee_number = user.get("employeeNumber", "").strip()
        description = user.get("description", "").strip()

        print(f"dn: uid={ldif_value(uid)},{USERS_OU}")
        print("objectClass: top")
        print("objectClass: person")
        print("objectClass: organizationalPerson")
        print("objectClass: inetOrgPerson")

        print(f"uid: {ldif_value(uid)}")
        print(f"cn: {ldif_value(cn)}")
        print(f"sn: {ldif_value(sn)}")
        print(f"givenName: {ldif_value(given_name)}")
        print(f"mail: {ldif_value(mail)}")

        if employee_number:
            print(f"employeeNumber: {ldif_value(employee_number)}")

        if description:
            print(f"description: {ldif_value(description)}")

        print("employeeType: default")
        print(f"userPassword: {ldif_value(INITIAL_PASSWORD)}")

        print()