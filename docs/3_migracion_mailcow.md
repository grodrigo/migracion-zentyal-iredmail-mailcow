# Migración de un servidor de correo a Mailcow

> Procedimiento de referencia para migrar una plataforma de correo basada en LDAP, Roundcube y buzones Maildir hacia Mailcow.
>
> El escenario de referencia utilizado para validar el procedimiento es **Zentyal + OpenLDAP + Roundcube → Mailcow + SOGo + OpenLDAP**. Los mecanismos descritos son trasladables, con las adaptaciones correspondientes, a otros servidores de correo que utilicen LDAP, Roundcube y Maildir.

---

# 1. Alcance

El procedimiento cubre:

- preparación y normalización de usuarios;
- creación de buzones en Mailcow;
- migración de contactos de Roundcube a SOGo;
- migración de mensajes Maildir;
- integración opcional con un directorio LDAP;
- actualización de contraseñas;
- migración opcional de contraseñas mediante JIT;
- validación y corte de la migración;
- consideraciones básicas de backup y rollback.

# 2. Preparación
El procedimiento parte de un archivo normalizado:

```text
usuarios.csv
```

con la estructura:

```text
uid,mail,cn,givenName,sn,quota,employeeNumber,description
```

La preparación y normalización de los datos de origen se documenta en:

```text
1_migracion_prod_general.md
```

La instalación y preparación de Mailcow se documenta en:

```text
anexos/instalacion_mailcow.md
```
Para continuar debe existir previamente:
- usuarios.csv normalizado;
- Mailcow operativo;
- acceso al origen;
- acceso a Roundcube/LDAP/Maildir según corresponda.

---

# 3. Creación de buzones mediante la API de Mailcow

Mailcow permite crear buzones mediante su API.

Crear una API key de tipo Read/Write desde:

```text
System
→ Access
→ API
```
El endpoint utilizado es:

```text
POST /api/v1/add/mailbox
```

## 3.1. Creación individual

Ejemplo:

```bash
curl -k -X POST \
  "https://mailcow.example/api/v1/add/mailbox" \
  -H "X-API-Key: TU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "local_part": "usuario",
    "domain": "example.org",
    "name": "Nombre Apellido",
    "password": "<PASSWORD_TEMPORAL>",
    "password2": "<PASSWORD_TEMPORAL>",
    "quota": 500,
    "active": "1"
  }'
```

La API genera internamente el hash de la contraseña cuando se utiliza autenticación local de Mailcow.

No es necesario manipular directamente la base de datos ni generar hashes manualmente.

## 3.2. Creación masiva

Para la migración se utiliza:

```text
mailcow_create_mailboxes_from_csv.py
```

El script:

1. lee `usuarios.csv`;
2. obtiene la dirección de correo y los datos del usuario;
3. solicita la creación del buzón mediante la API;
4. registra los buzones creados;
5. registra los errores.

Los resultados se almacenan en:

```text
creados.csv
errores.csv
```

La cuota utilizada debe definirse antes de la migración, incluso una cuota aparentemente pequeña multiplicada por la totalidad de usuarios peude repreentar un volumen de almacenamiento considerable.

# 4. Migración de contactos de Roundcube a SOGo

La estrategia es:

```text
Roundcube → VCF → SOGo
```

| Script | Función |
|---|---|
| `export_one_user.sh` | Exporta contactos de un usuario a VCF |
| `export_contacts_all.sh` | Ejecuta la exportación masiva |
| `import_contacts.sh` | Importa un VCF en SOGo |
| `import_all_contacts.sh` | Ejecuta la importación masiva |



## 4.1. Exportación

**Para un usuario:**

```text
export_one_user.sh
```

Ejemplo:

```bash
bash export_one_user.sh usuario@example.org
```

El script obtiene los contactos activos asociados al usuario en la base de datos de Roundcube y genera:

```text
output/contacts/usuario@example.org.vcf
```

También cuenta las tarjetas VCARD asociadas y registra el resultado en output/contacts/contactos_exportados.csv

**Para todos los usuarios:**

```text
export_contacts_all.sh
```

Este script utiliza `usuarios.csv` y ejecuta `export_one_user.sh` para cada dirección.

Como resultado se genera un archivo VCF por usuario:

```text
output/
├── contacts/
    ├── usuario1@example.org.vcf
    ├── usuario2@example.org.vcf
    └── ...
```

## 4.2. Importación en SOGo

Los VCF se importan utilizando la agenda de SOGo mediante WebDAV.

El procedimiento utilizado fue:

```text
http://127.0.0.1:20000/SOGo/dav/<usuario>/Contacts/personal
```

**Requisito:** antes de ejecutar la importación debe definirse la variable de entorno `SOGO_PASSWORD` con la contraseña del buzón utilizado para la importación.

**Para un usuario:**

```text
import_contacts.sh
```

Ejemplo:

```bash
bash import_contacts.sh \
  "usuario@example.org" \
  "output/contacts/usuario@example.org.vcf"
```

El script:

1. recibe el usuario y el archivo VCF;
2. divide el VCF en tarjetas individuales;
3. realiza una solicitud HTTP `PUT` por cada contacto;
4. registra el código HTTP obtenido;
5. genera estadísticas de importación.

**Para todos los usuarios:**

```text
import_all_contacts.sh
```

El resultado se registra en:

```text
contactos_importados.csv
contactos_errores.csv
```

```bash
bash export_contacts_all.sh
bash import_all_contacts.sh
```
---

# 5. Migración de buzones Maildir


Los buzones deben existir antes de copiar los Maildir, lo que estará garantizado al haber corrido mailcow_create_mailboxes_from_csv.py que tenía como entrada usuarios.csv.

Si el origen utiliza Maildir, los mensajes pueden copiarse directamente al Maildir de Mailcow.

Script:

```text
mailcow_migrar_maildirs.py
```

Para cada usuario definido en la variable CSV_FILE el script:

1. identifica el usuario;
2. determina el Maildir de destino;
3. verifica que el buzón haya sido creado en Mailcow;
4. limpia el contenido existente del destino;
5. copia el Maildir desde Zentyal mediante `rsync` sobre SSH;
6. excluye archivos auxiliares generados por Dovecot;
7. establece los permisos correspondientes;
8. solicita la reindexación de Dovecot mediante `doveadm force-resync`.

En la PoC se excluyeron:

```text
dovecot*
maildirsize
subscriptions
```

Estas exclusiones y la ruta de destino deben verificarse para la versión de Mailcow utilizada.

No debe asumirse el UID/GID de la PoC. En ella se utilizó:

```text
UID 5000
GID 5000
```
Validar mensajes, carpetas, IMAP y SOGo.

---

# 6. Actualización de contraseñas mediante API

Cuando el buzón utiliza:

```text
authsource=mailcow
```

Mailcow permite actualizar la contraseña mediante la API.

Endpoint:

```text
POST /api/v1/edit/mailbox
```

Ejemplo:

```bash
curl -k -X POST \
  "https://mailcow.example/api/v1/edit/mailbox" \
  -H "X-API-Key: TU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "items": ["usuario@example.org"],
    "attr": {
      "password": "NuevaPassword123!",
      "password2": "NuevaPassword123!"
    }
  }'
```

Mailcow genera internamente el hash de la nueva contraseña.

Esto permite que una aplicación externa actualice las credenciales sin manipular directamente los hashes.

Si posteriormente el buzón utiliza:

```text
authsource=ldap
```

la contraseña deja de depender de:

```text
mailbox.password
```

como fuente de autenticación.

En ese escenario, los cambios de contraseña deben realizarse mediante los mecanismos correspondientes del directorio LDAP.

---

# 7. Integración con LDAP (opcional)

Durante la PoC se desplegó un OpenLDAP independiente para reproducir el escenario de un directorio corporativo y utilizarlo posteriormente como proveedor de identidad de Mailcow.

Se utilizó:

```text
osixia/openldap:1.5.0
```

En el escenario de referencia:

```text
dc=example,dc=org
├── ou=Users
└── ou=Groups
```

Los DN, bases, atributos y credenciales deben adaptarse al directorio utilizado.


También se desplegó phpLDAPadmin para facilitar la administración del directorio durante las pruebas.

## 7.1. Creación de usuarios

Si los usuarios no existen en el LDAP destino:

```bash
python3 csv2ldif.py > usuarios.ldif
```

El script genera registros `inetOrgPerson` con atributos como:

```text
uid
mail
cn
givenName
sn
employeeNumber
description
userPassword
```

Revisar la INITIAL_PASSWORD definida en el script. En las pruebas realizadas se seleccionó una default para que JIT luego sobreescribiera con la del usuario.

Carga de ejemplo:

```bash
ldapadd \
  -x \
  -D "cn=admin,dc=example,dc=org" \
  -w "<LDAP_ADMIN_PASSWORD>" \
  -f usuarios.ldif
```

## 7.2 Configuración de LDAP como IdP de Mailcow

Una vez disponible el directorio, se configuró Mailcow para utilizarlo como fuente de autenticación mediante su mecanismo de Identity Provider.
Configurar servidor, puerto, base, atributo/filtro de usuario, bind, mapeos y conectividad.

Los buzones que deban autenticarse contra LDAP deben utilizar:

```text
authsource=ldap
```

Durante la validación se comprobó mediante:

```sql
UPDATE mailbox
SET authsource='ldap'
WHERE username='usuario@example.org';
```

---

# 8. Migración de contraseñas mediante JIT (opcional)

La migración Just-In-Time (JIT) es una etapa **opcional** de la migración. Se utiliza cuando se desea migrar las contraseñas progresivamente, a medida que los usuarios realizan su primer inicio de sesión, cuando tal vez no sea posible una migración completa previa de todas las contraseñas.

La implementación validada corresponde al escenario authsource=ldap

Primer login:

```text
OpenLDAP → FAIL → Zentyal → OK
                         ↓
                  actualizar OpenLDAP
                         ↓
                      verificar
                         ↓
                       LOGIN
```

Siguientes accesos:

```text
Mailcow → OpenLDAP → LOGIN
```

Zentyal permanece como fuente temporal durante la transición.

## 8.1. Punto de integración

Dovecot dispone de mecanismos de autenticación externa mediante `passdb checkpassword`, por lo que esta alternativa era técnicamente razonable.

Sin embargo, al analizar el flujo real de autenticación de Mailcow se comprobó que la autenticación de los usuarios se dirige desde la capa PHP de Mailcow según el valor de `authsource` del buzón.

El JIT validado para Mailcow + LDAP se implementa en:

```text
data/web/inc/functions.auth.inc.php
```

modificando:

```php
ldap_mbox_login()
```

> (No fue necesario modificar Dovecot mediante `passdb`, `checkpassword` o `passwd-verify.lua`: el flujo de autenticación LDAP de Mailcow ya pasa por `ldap_mbox_login()`.)

## 8.2. Implementación

La implementación se entrega separadamente:

```text
mailcow-jit/
```
El paquete contiene el patch y las instrucciones de aplicación.

Funciones:

| Función | Responsabilidad |
|---|---|
| `zentyal_fallback_enabled()` | habilitar/deshabilitar fallback |
| `zentyal_fallback_login()` | validar contra Zentyal |
| `migrate_password_from_zentyal()` | coordinar migración |
| `openldap_update_password()` | actualizar OpenLDAP |
| `verify_openldap_password()` | verificar mediante bind |

El cambio de contraseña utiliza:

```php
ldap_exop_passwd()
```

No se genera manualmente el hash de `userPassword`.

## 8.3. Configuración

```ini
ZENTYAL_FALLBACK_ENABLED=true
ZENTYAL_FALLBACK_HOST=<ZENTYAL_HOST>
ZENTYAL_FALLBACK_PORT=<ZENTYAL_LDAP_PORT>
ZENTYAL_FALLBACK_BASE=<ZENTYAL_USER_BASE>

OPENLDAP_HOST=<OPENLDAP_HOST>
OPENLDAP_PORT=389
OPENLDAP_BIND_DN=<OPENLDAP_BIND_DN>
OPENLDAP_BIND_PASSWORD=<OPENLDAP_BIND_PASSWORD>
```

## 8.4. Aplicación

El patch fue generado contra:

```text
commit d1feebf
```

del archivo:

```text
data/web/inc/functions.auth.inc.php
```

Aplicarlo siguiendo:

```text
mailcow-jit/README.md
```

El procedimiento realiza backup y `patch --dry-run`.

Si el patch no aplica por cambios de versión, no debe forzarse. Debe revisarse `ldap_mbox_login()` y reproducir las modificaciones lógicas documentadas en el paquete JIT.

## 8.5. Verificación

```bash
docker compose exec php-fpm-mailcow \
  php -m | grep -i ldap

docker compose exec php-fpm-mailcow \
  php -r 'var_dump(function_exists("ldap_exop_passwd"));'
```

Esperado:

```text
bool(true)
```

Logs:

```bash
docker compose logs -f php-fpm-mailcow
```

Prueba:

```text
Primer login:
OpenLDAP FAIL → Zentyal OK → migrar → verificar → LOGIN OK

Segundo login:
OpenLDAP OK → LOGIN OK
```

## 8.6. Finalización

Cuando todos los usuarios hayan migrado:

```ini
ZENTYAL_FALLBACK_ENABLED=false
```

Después retirar el fallback y las variables `ZENTYAL_FALLBACK_*` cuando ya no sean necesarias.

## 8.7. `authsource=mailcow`

El JIT validado corresponde exclusivamente a:

```text
authsource=ldap
```

Con `authsource=mailcow`, Mailcow utiliza `verify_hash()` sobre `mailbox.password`; un JIT para ese escenario requeriría otro punto de integración y el uso de `hash_password()`.

El procedimiento de implementación sería:

1. localizar el bloque `case 'mailcow'` dentro de `user_login()`;
2. conservar la validación normal mediante `verify_hash()`;
3. transformar el fallo de esa validación en un intento de fallback contra Zentyal;
4. si Zentyal acepta la contraseña, generar el hash mediante `hash_password()`;
5. actualizar `mailbox.password`;
6. volver a verificar con `verify_hash()`;
7. continuar con el flujo original de login.

Esta variante SQL/JIT es únicamente una adaptación conceptual **no fue implementada ni validada**.

---

# 9. Backup de Mailcow

Durante la PoC se comprobó el mecanismo de backup provisto por Mailcow:

```bash
./helper-scripts/backup_and_restore.sh backup all
```

La configuración productiva debe incluir además pruebas periódicas de restauración.

---

# 10. Password Portal

Durante la PoC se desarrolló un portal independiente para gestionar cambios de contraseña y otras fucionalidades.

El código y configuración específica del portal se documentan por separado en:

```text
4_app_password_portal.md
```

---

# 11. Consideraciones para una eventual migración real a Mailcow/SOGo

La PoC permitió validar los principales mecanismos de migración hacia Mailcow, incluyendo la creación de cuentas, la migración de contactos de Roundcube hacia SOGo mediante vCard, la migración de buzones Maildir, la integración con LDAP y el uso de la API de Mailcow.

Para una migración productiva desde Roundcube hacia SOGo deberán contemplarse además las **identidades de envío y preferencias asociadas**. 

SOGo utiliza el atributo `SOGoMailIdentities` para representar las identidades de correo de un usuario. Conceptualmente, existe una correspondencia con la información almacenada en `roundcube.identities`:

| Roundcube | SOGo | Estado |
|---|---|---|
| `email` | dirección de la identidad | Compatible |
| `name` | `fullName` | Compatible |
| `reply-to` | `replyTo` | Compatible |
| `signature` | `signature` | Compatible |
| `html_signature` | firma HTML | Pendiente de validar |
| múltiples identidades | `SOGoMailIdentities[]` | Compatible conceptualmente |
| identidad principal (`standard`) | `isDefault` | Compatible conceptualmente |
| `organization` | — | Pendiente |
| `bcc` | — | Pendiente |

La estrategia prevista consiste en extraer y normalizar las identidades de Roundcube, construir el conjunto `SOGoMailIdentities[]` correspondiente a cada usuario y cargarlo mediante los mecanismos propios de SOGo, utilizando `sogo-tool user-preferences` si se confirma su compatibilidad con la versión de SOGo incluida en Mailcow.

Conceptualmente:

```text
Roundcube identities
        │
        ▼
Extracción y normalización
        │
        ▼
SOGoMailIdentities[]
        │
        ▼
Preferencias de SOGo
```

Las firmas HTML deberán validarse específicamente para comprobar la conservación de formato, enlaces, saltos de línea, caracteres especiales e imágenes cuando correspondan.

Además, una identidad de SOGo que utilice una dirección alternativa de envío deberá estar acompañada por la configuración correspondiente en Mailcow/Postfix. No alcanza con cargar la identidad en SOGo: deberá comprobarse que la dirección pueda utilizarse efectivamente como `From`, que se respete el `Reply-To` y que se aplique la firma correspondiente.

También deberán definirse para una migración productiva el aprovisionamiento y baja de cuentas, la sincronización con LDAP, el mecanismo definitivo de JIT, las cuentas de servicio y aplicaciones que utilizan SMTP, la política de cambio de contraseña, el backup y recuperación y la operación posterior a la migración.
