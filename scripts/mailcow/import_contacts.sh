#!/bin/bash
# import_contacts.py
set -euo pipefail

USER="$1"
INPUT_VCF="$2"

# Contraseña temporal del buzón. Para uso real, definirla mediante variable de entorno:
# export SOGO_PASSWORD='...'
PASS="${SOGO_PASSWORD:-}"

if [ -z "$USER" ] || [ -z "$INPUT_VCF" ]; then
    echo "Uso: $0 usuario@dominio archivo.vcf"
    exit 1
fi

if [ -z "$PASS" ]; then
    echo "ERROR: definir SOGO_PASSWORD con la contraseña del buzón."
    exit 1
fi

if [ ! -f "$INPUT_VCF" ]; then
    echo "ERROR: no existe el archivo VCF: $INPUT_VCF"
    exit 1
fi

BASE_DIR="$(pwd)"
TMP_DIR="$(mktemp -d)"

cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT

SOGO_URL="http://127.0.0.1:20000/SOGo/dav/$USER/Contacts/personal"

cd "$TMP_DIR"

echo "[*] Dividiendo contactos..."

csplit -s -z "$OLDPWD/$INPUT_VCF" '/BEGIN\:VCARD/' '{*}' || true

count=1
ok=0
error=0

for file in xx*; do
    [ -f "$file" ] || continue

    sed -i '1{/^$/d}' "$file"

    echo "[*] Importando contacto $count..."

    http_code="$(
        curl -s \
            -o /tmp/import_contact.out \
            -w "%{http_code}" \
            -u "$USER:$PASS" \
            -X PUT \
            -H "Content-Type: text/vcard" \
            --data-binary @"$file" \
            "$SOGO_URL/contact_$count.vcf"
    )"

    if [[ "$http_code" =~ ^2 ]]; then
        ((ok+=1))
    else
        ((error+=1))
        echo "$USER,contact_$count.vcf,$http_code" \
            >> "$BASE_DIR/contactos_errores.csv"
        echo "ERROR contacto $count HTTP $http_code"
    fi

    ((count+=1))
done

total=$((count - 1))

echo "[+] Importación completa: $total contactos"
echo "$USER,$total,$ok,$error" \
    >> "$BASE_DIR/contactos_importados.csv"
