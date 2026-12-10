#!/bin/bash
# export_one_user.py
set -euo pipefail
source .env
USER_EMAIL="$1"
if [ -z "$USER_EMAIL" ]; then
  echo "Uso: $0 usuario@dominio"
  exit 1
fi
log() {
  echo "$(date '+%Y-%m-%d %H:%M:%S') - $1"
}
mysql_exec() {
  mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" "$DB_NAME" -N -B -e "$1"
}
log "Exportando usuario: $USER_EMAIL"
# =========================
# Obtener user_ids
# =========================
ids=$(mysql_exec "
  SELECT user_id
  FROM users
  WHERE LOWER(username) = LOWER('$USER_EMAIL');
")
if [ -z "$ids" ]; then
  log "No se encontraron user_id"
  exit 1
fi
# convertir a lista separada por coma
ids_csv=$(echo "$ids" | paste -sd "," -)
log "user_ids encontrados: $ids_csv"
# =========================
# Obtener vcards
# =========================
vcards=$(mysql_exec "
  SELECT vcard
  FROM contacts
  WHERE user_id IN ($ids_csv)
    AND del <> 1;
")
outfile="./output/contacts/${USER_EMAIL}.vcf"
mkdir -p ./output/contacts
echo "$vcards" | sed 's/\\r//g; s/\\n/\n/g' > "$outfile"
# =========================
# Validación
# =========================
total=$(grep -c "BEGIN:VCARD" "$outfile" || true)
log "Contactos exportados: $total"
log "Archivo: $outfile"
echo "$USER_EMAIL,$total" >> output/contacts/contactos_exportados.csv
