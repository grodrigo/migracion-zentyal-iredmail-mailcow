#!/usr/bin/env python3

import csv
import os
import requests
import urllib3

#csv format:
# uid,mail,cn,givenName,sn,quota,employeeNumber,description

# deshabilitamos warnings por no verificar certificado TLS
urllib3.disable_warnings()

# Definir antes de ejecutar: export MAILCOW_API_KEY=...
API_KEY = os.environ.get("MAILCOW_API_KEY", "CHANGE_ME")
URL = "https://mailcow.example.org/api/v1/add/mailbox"

# Definir antes de ejecutar: export MAILCOW_INITIAL_PASSWORD=...
PASSWORD_TEMPORAL = os.environ.get("MAILCOW_INITIAL_PASSWORD", "CHANGE_ME")

with open("usuarios.csv", newline='', encoding="utf-8") as csvfile, \
     open("creados.csv", "w", newline='', encoding="utf-8") as okfile, \
     open("errores.csv", "w", newline='', encoding="utf-8") as errfile:

    reader = csv.DictReader(csvfile)

    ok_writer = csv.writer(okfile)
    err_writer = csv.writer(errfile)

    ok_writer.writerow(["mail"])
    err_writer.writerow(["mail", "motivo"])

    for row in reader:

        email = row["mail"].strip()

        # Saltar cuentas técnicas
        if row["uid"] in ["Administrator", "Guest"]:
            continue

        try:
            local_part, domain = email.split("@", 1)

            payload = {
                "local_part": local_part,
                "domain": domain,
                "name": row["cn"],
                "password": PASSWORD_TEMPORAL,
                "password2": PASSWORD_TEMPORAL,
                "quota": 100,
                "active": "1"
            }

            r = requests.post(
                URL,
                headers={"X-API-Key": API_KEY},
                json=payload,
                verify=False
            )

            respuesta = r.json()

            if respuesta and respuesta[0]["type"] == "success":

                print(f"OK     {email}")
                ok_writer.writerow([email])

            else:

                motivo = str(respuesta)

                print(f"ERROR  {email}")
                err_writer.writerow([email, motivo])

        except Exception as e:

            print(f"ERROR  {email} -> {e}")
            err_writer.writerow([email, str(e)])
