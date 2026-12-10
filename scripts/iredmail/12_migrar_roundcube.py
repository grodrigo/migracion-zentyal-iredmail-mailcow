#!/usr/bin/env python3
# 12_migrar_roundcube.py

from pathlib import Path
import subprocess
import sys

from common.migration_utils import check_step, mark_step
check_step("11_bootstrap_roundcube")

BASE = Path(__file__).resolve().parent
SCRIPTS = BASE / "12_scripts_migrar_roundcube"

PASOS = [
    "12_1_migrar_contactos.py",
    "12_2_migrar_grupos.py",
    "12_3_migrar_membresias.py",
    "12_4_migrar_identidades.py",
]

for paso in PASOS:

    script = SCRIPTS / paso

    print()
    print("=" * 70)
    print(f"Ejecutando {script.name}")
    print("=" * 70)

    subprocess.run(
        [sys.executable, str(script)],
        check=True
    )

print()
print("[+] Roundcube migrado.")

mark_step("12_migrar_roundcube")
