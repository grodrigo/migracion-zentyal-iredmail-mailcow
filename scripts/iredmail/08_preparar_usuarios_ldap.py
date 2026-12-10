from common.migration_utils import check_step, mark_step
check_step("07_transformar_usuarios")

print("""
Preparación de la herramienta de creación de usuarios LDAP de iRedMail

1. Copiar la herramienta original de iRedMail:

   cp ~/iRedMail-1.8.4/tools/create_mail_user_OpenLDAP.py \
      ./create_mail_user_OpenLDAP_local.py

2. Editar la copia:

   nano ./create_mail_user_OpenLDAP_local.py

3. Configurar los parámetros del LDAP de destino:

   BASEDN = "o=domains,dc=example,dc=org"
   BINDDN = "cn=Manager,dc=example,dc=org"
   BINDPW = "<CONTRASEÑA_DEL_LDAP>"

4. Generar el LDIF:

   python3 ./create_mail_user_OpenLDAP_local.py ./work/usuarios_iredmail.csv

Resultado esperado:

   ./work/usuarios_iredmail.csv.ldif
""")