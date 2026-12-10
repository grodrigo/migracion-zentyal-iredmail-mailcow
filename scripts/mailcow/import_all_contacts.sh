#!/bin/bash
set -euo pipefail
# import_all_contacts.py

CONTACTOS_DIR="${1:-output/contacts}"

if [ ! -d "$CONTACTOS_DIR" ]; then
    echo "ERROR: no existe el directorio: $CONTACTOS_DIR"
    exit 1
fi

if [ ! -f contactos_importados.csv ]; then
    echo "usuario,total,importados,error" > contactos_importados.csv
fi

if [ ! -f contactos_errores.csv ]; then
    echo "usuario,archivo,http_code" > contactos_errores.csv
fi

shopt -s nullglob

files=("$CONTACTOS_DIR"/*.vcf)

if [ ${#files[@]} -eq 0 ]; then
    echo "No se encontraron archivos VCF en $CONTACTOS_DIR"
    exit 0
fi

for file in "${files[@]}"; do
    user="$(basename "$file" .vcf)"

    echo
    echo "========================================"
    echo "Importando $user"
    echo "========================================"

    ./import_contacts.sh "$user" "$file"
done

echo
echo "[+] Importación masiva finalizada."
