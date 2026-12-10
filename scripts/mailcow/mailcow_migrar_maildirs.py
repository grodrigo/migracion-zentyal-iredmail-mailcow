#!/usr/bin/env python3

import csv
import subprocess

CSV_FILE = "./work/usuarios.csv"

ORIGEN_HOST = "zentyal"
ORIGEN_BASE = "/var/vmail/example.org"

MAILCOW_BASE = "/var/lib/docker/volumes/mailcowdockerized_vmail-vol-1/_data/example.org"

DOVECOT_CONTAINER = "mailcowdockerized-dovecot-mailcow-1"


def run(cmd):
    print("[CMD]", " ".join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        raise RuntimeError(f"Falló: {' '.join(cmd)}")


with open(CSV_FILE, encoding="utf-8") as f:

    reader = csv.DictReader(f)

    for row in reader:

        uid = row["uid"].strip()
        mail = row["mail"].strip()

        print()
        print("=" * 70)
        print(f"Migrando {mail}")
        print("=" * 70)

        destino_maildir = f"{MAILCOW_BASE}/{uid}/Maildir"

        subprocess.run([
            "find",
            destino_maildir,
            "-mindepth",
            "1",
            "-delete"
        ])

        #
        # Verificación mínima
        #
        result = subprocess.run(
            ["test", "-d", destino_maildir]
        )

        if result.returncode != 0:
            print(f"[ERROR] No existe {destino_maildir}")
            print("¿Fue creado el mailbox en Mailcow?")
            continue

        #
        # Copiar Maildir desde Zentyal
        #
        run([
            "rsync",
            "-a",
            "--exclude=dovecot*",
            "--exclude=maildirsize",
            "--exclude=subscriptions",
            f"root@{ORIGEN_HOST}:{ORIGEN_BASE}/{uid}/",
            f"{destino_maildir}/"
        ])

        #
        # Permisos
        #
        run([
            "chown",
            "-R",
            "5000:5000",
            f"{MAILCOW_BASE}/{uid}"
        ])

        #
        # Reindexar
        #
        run([
            "docker",
            "exec",
            DOVECOT_CONTAINER,
            "doveadm",
            "force-resync",
            "-u",
            mail,
            "*"
        ])

print()
print("[+] Migración finalizada")
