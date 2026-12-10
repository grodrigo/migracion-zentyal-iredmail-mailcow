# Migración a iRedMail

> Documento específico para la migración desde Zentyal/Roundcube hacia iRedMail.
>
> Este procedimiento supone que el servidor destino cuenta con una instalación funcional de iRedMail, preparada según el procedimiento descrito en [`anexos/instalacion_iredmail.md`](anexos/instalacion_iredmail.md).
>
> La ejecución de este documento debe realizarse una vez completadas y verificadas las condiciones establecidas en [`1_migracion_prod_general.md`](1_migracion_prod_general.md), incluyendo la auditoría, depuración y normalización de LDAP y Roundcube.

---

# 1. Transformación al formato requerido por iRedMail

iRedMail proporciona una herramienta para crear usuarios de forma masiva a partir de un archivo CSV con un formato específico.

Para adaptar la información exportada desde Zentyal se desarrolló el script:

```text
07_transformar_usuarios.py
```

Definir el password temporal que tendrán los usuarios al inicializarse en el nuevo Roundcube:

```python
PASSWORD_POR_DEFECTO = 'YOUR_DEFAULT_PASSWORD'
```

Esta contraseña se utiliza como contraseña inicial mientras se completa la migración Just-In-Time (JIT). No se comunica como contraseña definitiva a los usuarios y debe ser suficientemente robusta para evitar accesos no autorizados durante el período de transición.

Este script toma como entrada:

```text
./work/usuarios.csv
```

y genera en `./work/`:

```text
usuarios_iredmail.csv
```

con el formato requerido por la herramienta oficial de iRedMail:

```text
dominio,usuario,password,cn,quota,grupos
```

Durante esta transformación se definieron:

- contraseña temporal para todos los usuarios;
- cuota inicial de buzón;
- dominio por defecto;
- grupos vacíos, ya que posteriormente serían migrados desde Roundcube.

---

# 2. Creación de usuarios LDAP

## 2.1 Generación del LDIF para iRedMail

El script `08_preparar_usuarios_ldap.py` no realiza directamente la creación de usuarios. Se utiliza como recordatorio dentro del procedimiento para preparar y adaptar la herramienta de iRedMail que realiza esta tarea.

La herramienta utilizada para generar el LDIF es una copia local de la herramienta oficial de iRedMail:

```text
create_mail_user_OpenLDAP.py
```

Recibe como entrada un archivo CSV con el formato:

```text
domain name, username, password, [common name], [quota_in_bytes], [groups]
```

La herramienta solicita un archivo CSV como parámetro:

```text
Usage: $ python3 create_mail_user_OpenLDAP.py users.csv
```

Para adaptar la herramienta al esquema LDAP utilizado en el nuevo servidor se realizó una copia local del script oficial:

```bash
cp ~/iRedMail-1.8.4/tools/create_mail_user_OpenLDAP.py \
  ./create_mail_user_OpenLDAP_local.py
```

y se modificaron los parámetros correspondientes a la estructura LDAP del entorno actual:

```python
# LDAP base DN
BASEDN = "o=domains,dc=example,dc=org"
```
Revisar si es necesario los parámetros LDAP_URI,STORAGE_BASE_DIRECTORY, HASHED_MAILDIR.

A partir del archivo:

```text
./work/usuarios_iredmail.csv
```

la herramienta genera:

```text
./work/usuarios_iredmail.csv.ldif
```

Uso:

```bash
python3 create_mail_user_OpenLDAP_local.py ./work/usuarios_iredmail.csv
```

El archivo contiene los atributos mínimos necesarios para crear las cuentas en el directorio LDAP de iRedMail. Los atributos adicionales preservados desde el directorio LDAP original pueden ser incorporados posteriormente mediante un LDIF de modificaciones, como se describe en la sección 2.3.

## 2.2 Importación de los usuarios

Una vez generado el LDIF, los usuarios se incorporan al directorio LDAP del nuevo servidor mediante el `ldapadd` que se menciona en la salida del script anterior:

```bash
ldapadd -x \
  -D "cn=Manager,dc=example,dc=org" \
  -W \
  -f ./work/usuarios_iredmail.csv.ldif
```

La opción `-W` solicita la contraseña del usuario de administración LDAP de forma interactiva, evitando incluirla en la línea de comandos.

En caso de ser necesario eliminar una cuenta específica durante las pruebas o tareas de mantenimiento, puede utilizarse `ldapdelete`:

```bash
ldapdelete -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=Manager,dc=example,dc=org" \
  -W \
  "mail=usuario@example.org,ou=Users,domainName=example.org,o=domains,dc=example,dc=org"
```

> **Precaución:** `ldapdelete` elimina directamente la entrada del directorio LDAP. Utilizar únicamente durante pruebas o tareas de mantenimiento controladas. Antes de eliminar una cuenta se debe verificar cuidadosamente el DN y disponer de un respaldo que permita recuperar la información en caso de error.

## 2.3 Enriquecimiento de atributos

Este punto es opcional y corresponde a una posibilidad utilizada durante la prueba de concepto. No constituye un requisito para la migración de producción.

Una vez creadas las cuentas con los atributos mínimos requeridos, pueden incorporarse atributos adicionales preservados desde el directorio LDAP original.

El script:

```text
09_enriquecer_usuarios.py
```

toma como entrada el archivo CSV que contiene la información original de los usuarios y genera un LDIF de modificaciones utilizando operaciones `changetype: modify`.

Entre los atributos que pueden incorporarse se encuentran:

- `employeeNumber`;
- `description`;
- `givenName`;
- `sn`.

Durante la PoC también se utilizó el atributo `shadowAddress` para permitir la coexistencia temporal entre el servidor Zentyal y el nuevo servidor iRedMail. Se conserva documentada comentada como ejemplo en el mismo script.

El LDIF generado se aplica mediante:

```bash
ldapmodify -x \
  -D "cn=Manager,dc=example,dc=org" \
  -W \
  -f /somepath/migration/scripts/enriquecer_usuarios.ldif
```

De esta forma, la creación de los usuarios y la incorporación de los atributos adicionales se mantienen como dos operaciones independientes: primero se crean las cuentas con la estructura mínima requerida por iRedMail y posteriormente se completa, cuando corresponde, la información proveniente del directorio original.

### Flujo de transformación y creación de usuarios

```text
LDAP de Zentyal
 │
 ├── slapcat
 ▼
zentyal-ldap.ldif
 │
 ├── 04_convertir_usuarios_ldif_a_csv.py
 ▼
./work/usuarios.csv
 │
 ├── 07_transformar_usuarios.py
 ▼
usuarios_iredmail.csv
 │
 ├── create_mail_user_OpenLDAP_local.py
 │   (copia adaptada de la herramienta oficial de iRedMail)
 ▼
./work/usuarios_iredmail.csv.ldif
 │
 ├── ldapadd
 ▼
LDAP de iRedMail
 │
 ├── 09_enriquecer_usuarios.py
 ▼
./work/enriquecer_usuarios.ldif
 │
 ├── ldapmodify
 ▼
LDAP de iRedMail
```

---

# 3. Creación de la estructura de buzones

Los usuarios creados en LDAP todavía no poseen un buzón físico en el sistema de archivos. iRedMail crea el directorio Maildir la primera vez que el usuario inicia sesión, lo cual no resulta conveniente durante una migración masiva.

Para crear anticipadamente la estructura de buzones se desarrolló el script:

```text
10_create_mailboxes.py
```

Este script toma como entrada:

```text
./work/usuarios_iredmail.csv
```

y para cada usuario ejecuta:

```bash
doveadm mailbox create -u usuario@example.org INBOX
```

Con ello se crea la estructura Maildir correspondiente para todos los usuarios (si un usuario falla, imprime el error y continúa).

---

# 4. Inicialización de usuarios en Roundcube

Aunque los usuarios ya existen en LDAP, Roundcube crea sus registros internos únicamente cuando un usuario inicia sesión por primera vez.

Para evitar que esto ocurra durante la migración se desarrolló el script:

```text
11_bootstrap_roundcube.py
```

El script:

- lee `./work/usuarios.csv`;
- crea el registro correspondiente en la tabla `users`;
- crea la identidad principal en la tabla `identities`;
- evita insertar usuarios ya existentes, permitiendo múltiples ejecuciones.

Como resultado, todos los usuarios quedan preparados para utilizar Roundcube inmediatamente después de la migración.

---

# 5. Migración de datos de Roundcube

Una vez inicializados los usuarios en Roundcube se migran sus datos personales.

Debido a que Roundcube almacena internamente referencias entre contactos, grupos y membresías, se optó por realizar la migración mediante scripts independientes.

Al llamar al script:

```text
12_migrar_roundcube.py
```

se ejecutan los scripts dentro del directorio:

```text
12_migrar_roundcube/
```

## 5.1 Migración de contactos

Script:

```text
12_1_migrar_contactos.py
```

El script:

- copia los contactos;
- preserva el vCard original;
- evita duplicados;
- genera una tabla de correspondencia entre identificadores antiguos y nuevos (`migration_contact_map`).

## 5.2 Migración de grupos

Script:

```text
12_2_migrar_grupos.py
```

El script:

- crea los grupos de contactos;
- evita duplicados;
- genera la tabla `migration_group_map`.

## 5.3 Migración de membresías

Script:

```text
12_3_migrar_membresias.py
```

Utilizando las tablas de correspondencia generadas en los pasos anteriores, el script reconstruye las relaciones entre contactos y grupos.

Al finalizar esta etapa se preservan:

- contactos;
- grupos;
- pertenencia de cada contacto a sus grupos originales.

## 5.4 Migración de identidades

Durante el relevamiento se detectó que las identidades de envío requerían un proceso previo de depuración y consolidación antes de su migración.

Si bien el esquema de la tabla `identities` resultó prácticamente idéntico entre la versión de Roundcube incluida en Zentyal (0.9.3) y la utilizada por iRedMail, el análisis de los datos evidenció la existencia de registros duplicados, identidades eliminadas y configuraciones anómalas que hacían inconveniente una copia directa.

Para la migración se definieron las siguientes reglas:

- excluir las identidades marcadas como eliminadas (`del = 1`);
- consolidar las identidades pertenecientes a registros duplicados de un mismo usuario, considerando diferencias únicamente en el uso de mayúsculas y minúsculas en la dirección de correo;
- establecer como identidad principal aquella correspondiente a la dirección institucional normalizada del usuario (`standard = 1`);
- preservar las identidades adicionales que resulten válidas y justificadas;
- preservar las firmas de correo, tanto en texto plano como en HTML, almacenadas en la misma tabla `identities`;
- excluir o revisar manualmente las identidades consideradas sospechosas o inconsistentes, documentadas en el informe correspondiente.

Para automatizar este procedimiento se desarrolló el script:

```text
12_4_migrar_identidades.py
```

encargado de migrar las identidades válidas, previamente depuradas y consolidadas, a la base de datos de Roundcube del nuevo servidor.

## 5.5 Preferencias del cliente web

Las preferencias personales almacenadas en la tabla `users.preferences` no fueron migradas.

Dichas preferencias se encuentran serializadas mediante estructuras propias de PHP y su compatibilidad entre distintas versiones de Roundcube no puede garantizarse. Además, el relevamiento mostró que menos de la mitad de los usuarios poseían configuraciones personalizadas, por lo que se consideró aceptable inicializar dichas preferencias con los valores predeterminados del nuevo sistema.

---

# 6. Migración de buzones (Maildir)

## 6.1 Preparación del entorno

Antes de ejecutar la migración deben configurarse y verificarse los parámetros del script y el acceso al servidor de origen.

En `13_migrar_maildirs.py`:

```python
CSV_FILE = "./work/usuarios.csv"

ORIGEN_HOST = "zentyal"
ORIGEN_BASE = "/var/vmail/example.org"
```

- `CSV_FILE` apunta al archivo CSV con la lista de direcciones de correo a migrar.
- `ORIGEN_HOST` debe resolver al servidor Zentyal desde iRedMail.
- `ORIGEN_BASE` debe coincidir con la ubicación real de los buzones en Zentyal.

La ruta de origen se construye a partir de la parte local de la dirección de correo. Por ejemplo:

```text
usuario@example.org
        ↓
/var/vmail/example.org/usuario/
```

### Resolución del servidor de origen

El nombre definido en `ORIGEN_HOST` debe resolverse correctamente desde el servidor iRedMail.

Por ejemplo:

```bash
getent hosts zentyal
```

Si el nombre no se encuentra mediante DNS, puede incorporarse en `/etc/hosts` del servidor iRedMail:

```text
<IP_DEL_ZENTYAL> zentyal
```

Verificar posteriormente el acceso:

```bash
ssh root@zentyal
```

### Acceso SSH

La migración utiliza `rsync` sobre SSH para copiar los buzones desde Zentyal. Por lo tanto, el servidor iRedMail debe poder conectarse al servidor de origen como `root` mediante una clave SSH sin solicitar contraseña.

Se recomienda utilizar una clave específica para la migración, en lugar de reutilizar una clave personal o una clave utilizada para otros fines.

Por ejemplo:

```bash
ssh-keygen -t ed25519 -f /root/.ssh/id_ed25519_migracion_maildir
```

La clave pública debe instalarse en el servidor Zentyal y configurarse el acceso correspondiente.

Para verificar el acceso:

```bash
ssh root@zentyal
```

Si se utiliza una clave con un nombre específico, puede configurarse en `/root/.ssh/config`:

```text
Host zentyal
    HostName zentyal
    User root
    IdentityFile /root/.ssh/id_ed25519_migracion_maildir
    IdentitiesOnly yes
```

### Verificación de la identidad del servidor

Antes de ejecutar la migración, debe verificarse la clave del servidor Zentyal y registrarla en:

```text
/root/.ssh/known_hosts
```

La primera conexión debe realizarse de forma interactiva para poder verificar la identidad del servidor.

### Verificación del origen

Antes de ejecutar la migración completa debe comprobar la existencia de los buzones en Zentyal:

```bash
ls -la /var/vmail/example.org/<usuario>/
```

Realizar una prueba de `rsync` con un usuario antes de ejecutar la migración masiva:

```bash
rsync -a \
  --exclude=tmp/ \
  --exclude=dovecot* \
  --exclude=maildirsize \
  root@zentyal:/var/vmail/example.org/<usuario>/ \
  /tmp/test-maildir/
```

Verificados el acceso SSH, la ruta de origen y la copia de prueba, puede ejecutarse el script de migración.

## 6.2 Ejecución

Los mensajes de correo se encuentran almacenados en formato Maildir tanto en Zentyal como en iRedMail, por lo que no es necesario realizar una conversión de formato durante la migración.

Para automatizar la migración de los buzones se desarrolló el script:

```text
13_migrar_maildirs.py
```

El script utiliza como entrada el archivo CSV configurado mediante `CSV_FILE`, que contiene las direcciones de correo de los usuarios a migrar.

Para cada usuario, el procedimiento:

1. determina automáticamente la ubicación del buzón de destino mediante `doveadm user`;
2. determina la ubicación correspondiente del buzón de origen;
3. crea el directorio de destino si no existe;
4. copia mediante `rsync` la totalidad de la estructura Maildir del usuario;
5. preserva las carpetas creadas por el usuario y el archivo `subscriptions`;
6. excluye los archivos temporales (`tmp/`), los índices y archivos auxiliares generados por Dovecot (`dovecot*`) y `maildirsize`, ya que estos elementos pueden ser regenerados en el servidor de destino;
7. establece los propietarios y permisos correspondientes (`vmail:vmail`);
8. recalcula la información de cuota cuando el mecanismo correspondiente se encuentra disponible;
9. ejecuta `doveadm force-resync` para que Dovecot reconstruya los índices necesarios.

El procedimiento evita depender de nombres de carpetas IMAP o de rutas de buzón codificadas en el script. La ubicación física del buzón de destino se obtiene dinámicamente a partir de la configuración de Dovecot, permitiendo que el procedimiento se adapte a la estructura de almacenamiento definida durante la instalación de iRedMail.

La entrada del proceso necesita únicamente del CSV la columna que contiene la dirección de correo electrónico, pudiendo haber más columnas en el header:

```text
mail
unemail@example.org
```

El procedimiento permite ejecutar la migración de forma repetible y evita asumir una estructura determinada de carpetas IMAP, preservando tanto la bandeja de entrada como las carpetas personales creadas por cada usuario.

---
# 7. Migración de contraseñas (JIT)

Para implementar la migración Just-In-Time (JIT) de contraseñas, el administrador debe realizar las siguientes tareas.

## 7.1 Instalar y adaptar el programa de migración

En la carpeta de scripts/iredmail/ se encuentra el programa que se usará y un archivo de ejemplo de configuración.

```text
scripts/
└── iredmail/
    └── auth-migration.conf.example
    └── auth-migration.py
```text

Copiar el programa Python en:

```text
/usr/local/bin/auth-migration.py
```

Asignar propietario y permisos:

```bash
chown root:root /usr/local/bin/auth-migration.py
chmod 755 /usr/local/bin/auth-migration.py
```

El programa debe utilizar la interfaz `checkpassword` de Dovecot. En los casos de autenticación exitosa debe ejecutar `checkpassword-reply` y proporcionar los datos de `userdb` necesarios para que Dovecot utilice correctamente la identidad del buzón.

En esta instalación, antes de ejecutar `checkpassword-reply`, el programa establece:

```python
os.environ["userdb_uid"] = "2000"
os.environ["userdb_gid"] = "2000"
os.environ["EXTRA"] = "userdb_uid userdb_gid"
```

Los valores `2000` corresponden al UID y GID utilizados por los buzones virtuales de iRedMail. **Antes de instalar el mecanismo JIT, verificar manualmente los valores reales utilizados por la instalación de destino y adaptar el programa si fueran diferentes.**

Para comprobar los valores del `userdb`:

```bash
doveadm user usuario@dominio
```

y verificar:

```text
uid 2000
gid 2000
```

También verificar la configuración general de Dovecot:

```bash
doveconf -n | grep -E '^(mail_uid|mail_gid|first_valid_uid|last_valid_uid)'
```

El programa debe ser validado sintácticamente antes de continuar:

```bash
python3 -m py_compile /usr/local/bin/auth-migration.py
```

## 7.2 Crear la configuración de la migración

Crear:

```text
/etc/auth-migration.conf
```

con los parámetros necesarios para:

- LDAP local de iRedMail;
- LDAP de Zentyal;
- cuentas de servicio utilizadas para consultar y modificar LDAP local;
- bases DN y atributos utilizados para localizar los usuarios;
- atributo de contraseña del LDAP local;
- contraseña inicial utilizada para autenticar al usuario contra el LDAP local durante la actualización de su contraseña (initial_password);
- parámetros necesarios para verificar la contraseña después de actualizarla.
- archivo de log;
- El programa genera actualmente las nuevas contraseñas utilizando el esquema {SSHA} compatible con OpenLDAP. El parámetro password_scheme se conserva en la configuración, pero actualmente no modifica el algoritmo utilizado.

El archivo contiene credenciales y otros parámetros sensibles, por lo que debe tener:

```bash
chown root:root /etc/auth-migration.conf
chmod 600 /etc/auth-migration.conf
```

#### Logrotate
El programa registra los eventos de autenticación en el archivo indicado por log_file. Para esta instalación se recomienda utilizar /var/log/auth-migration.log.

Crear el archivo y asignar permisos restrictivos:

```text
touch /var/log/auth-migration.log
chown root:root /var/log/auth-migration.log
chmod 600 /var/log/auth-migration.log
```

Se recomienda configurar logrotate para evitar que el archivo crezca indefinidamente. Crear /etc/logrotate.d/auth-migration con la siguiente configuración:

```text
/var/log/auth-migration.log {
    monthly
    rotate 12
    compress
    delaycompress
    missingok
    notifempty
    create 0600 root root
}
```

## 7.3 Configurar Dovecot

Antes de modificar la configuración de Dovecot, realizar una copia de seguridad del archivo o archivos que serán modificados. Esto permitirá restaurar rápidamente la configuración anterior ante cualquier inconveniente durante las pruebas.

En:

```text
/etc/dovecot/dovecot.conf
```

Se encontrará el bloque:
```text
passdb {
    args = /etc/dovecot/dovecot-ldap.conf
    driver = ldap
}
```

reemplazar ese `passdb` LDAP utilizado para la autenticación de usuarios por:

```text
passdb {
  driver = checkpassword
  args = /usr/local/bin/auth-migration.py
}
```

El `userdb` LDAP debe mantenerse para obtener la información del buzón:

```text
userdb {
  driver = ldap
  args = /etc/dovecot/dovecot-ldap.conf
}
```

No debe mantenerse simultáneamente el `passdb` LDAP de usuarios normales, ya que la lógica de autenticación local → Zentyal → actualización local está implementada dentro del programa JIT.

El `passdb` correspondiente a usuarios maestros, si existe, debe mantenerse sin modificaciones.

En esta implementación, el `passdb` `checkpassword` se configura directamente en `dovecot.conf`, por lo que no es necesario utilizar un archivo independiente `auth-checkpassword.conf.ext`.

## 7.4 Verificar el userdb LDAP

Verificar `/etc/dovecot/dovecot-ldap.conf` y comprobar que el `userdb` devuelva correctamente, como mínimo:

- `uid`;
- `gid`;
- `home`;
- ubicación del Maildir.

No debe asignarse el atributo `mail` a `master_user` para los usuarios normales. La definición debe utilizar:

```text
mail=user
```

y no:

```text
mail=master_user
```

`master_user` debe reservarse para autenticaciones mediante usuarios maestros.

## 7.5 Verificar la configuración de Dovecot

Antes de reiniciar el servicio, verificar la configuración efectiva:

```bash
doveconf -n
```

El `passdb` de usuarios normales debe mostrar:

```text
passdb {
  args = /usr/local/bin/auth-migration.py
  driver = checkpassword
}
```

y el `userdb` debe continuar utilizando LDAP:

```text
userdb {
  args = /etc/dovecot/dovecot-ldap.conf
  driver = ldap
}
```

También comprobar que el usuario obtenga los valores esperados:

```bash
doveadm user usuario@dominio
```

## 7.6 Reiniciar Dovecot

Una vez validada la configuración:

```bash
systemctl restart dovecot
```

Comprobar que el servicio quede activo:

```bash
systemctl status dovecot --no-pager
```

## 7.7 Probar la autenticación

Realizar las siguientes pruebas:

1. **Usuario ya migrado:** utilizar una contraseña válida en iRedMail. La autenticación debe realizarse directamente contra el LDAP local, sin necesidad de consultar Zentyal.

2. **Usuario no migrado:** utilizar la contraseña vigente en Zentyal. La autenticación contra iRedMail debe fallar inicialmente; luego debe validarse contra Zentyal y actualizarse la contraseña en el LDAP local. Si `verify_after_update` está habilitado, el programa debe verificar nuevamente la contraseña contra el LDAP local antes de aceptar la autenticación.

3. **Contraseña incorrecta:** utilizar una contraseña que no sea válida ni en iRedMail ni en Zentyal. La autenticación debe ser rechazada.

4. **Zentyal no disponible:** utilizar un usuario que todavía no haya sido migrado y una contraseña que sería válida en Zentyal, pero con el servicio LDAP de Zentyal temporalmente inaccesible. La autenticación debe finalizar con un fallo temporal y no debe interpretarse como una contraseña incorrecta.

5. **Usuario ya migrado con Zentyal no disponible:** utilizar un usuario que ya haya sido migrado y una contraseña válida en iRedMail, mientras Zentyal se encuentra temporalmente inaccesible. La autenticación debe realizarse correctamente contra el LDAP local sin depender de Zentyal.

Puede verificarse el resultado de la autenticación mediante:

```bash
doveadm auth test usuario@dominio 'contraseña'
```

Para comprobar el flujo completo de autenticación y consulta del `userdb`, puede utilizarse:

```bash
doveadm auth login usuario@dominio 'contraseña'
```

La prueba exitosa debe mostrar tanto la autenticación del `passdb` como los datos del `userdb`, incluyendo el UID, GID y `home` esperados.

Durante las pruebas también debe verificarse el registro generado por el programa para confirmar el resultado de cada etapa. En particular, un error de comunicación con LDAP debe diferenciarse de una autenticación rechazada por credenciales incorrectas.


### Funcionamiento

El mecanismo implementa el siguiente flujo:

```text
Usuario intenta iniciar sesión
        │
        ▼
Buscar usuario en LDAP local
        │
        ▼
¿Contraseña válida en iRedMail?
      │         │
     Sí         No
      │         │
      ▼         ▼
   Aceptar   Autenticar contra Zentyal
                   │
              ┌────┴────┐
             Falla    Correcta
               │          │
               ▼          ▼
            Rechazar   Actualizar contraseña
                       en iRedMail
                            │
                            ▼
                    Verificar autenticación
                       contra iRedMail
                            │
                            ▼
                          Aceptar
```

Si la autenticación contra Zentyal es correcta, la contraseña proporcionada por el usuario se establece en el LDAP de iRedMail utilizando el esquema de hash implementado en el programa. No es necesario conocer ni almacenar las contraseñas actuales de los usuarios.

Una vez migrada, las siguientes autenticaciones se realizan directamente contra iRedMail y ya no requieren consultar Zentyal.

### Registro de las pruebas

El programa registra los eventos relevantes del proceso de autenticación tanto en el archivo definido mediante el parámetro `log_file` de `/etc/auth-migration.conf` como en `stderr`, permitiendo que también puedan ser recogidos por el sistema de registro utilizado por Dovecot.

Durante las pruebas puede seguirse el archivo de log en tiempo real. Por ejemplo, si se configuró:

```ini
log_file = /tmp/auth-migration.log
```

puede utilizarse:

```bash
tail -f /tmp/auth-migration.log
```

También puede consultarse el registro de Dovecot mediante:

```bash
journalctl -u dovecot -f
```

El log permite distinguir, entre otros casos, una autenticación local exitosa, una autenticación contra Zentyal, una migración de contraseña, credenciales incorrectas y errores temporales de comunicación con los servidores LDAP.

Para una instalación definitiva se recomienda ubicar el archivo de log fuera de `/tmp`, por ejemplo en `/var/log/auth-migration.log`, y configurar su rotación periódica.

---

# 8. Archivos

El código de la implementación se mantiene en el repositorio:

```text
scripts/
└── iredmail/
    └── auth-migration.py
    └── auth-migration.conf.example
```

En el servidor:

```text
/usr/local/bin/auth-migration.py
/etc/auth-migration.conf
```

El archivo `/etc/auth-migration.conf` contiene credenciales y otros parámetros sensibles, por lo que no debe versionarse. El repositorio debe contener únicamente una configuración de ejemplo sin credenciales reales.

| Archivo | Propietario | Permisos |
|---|---|---:|
| `/usr/local/bin/auth-migration.py` | `root:root` | `755` |
| `/etc/auth-migration.conf` | `root:root` | `600` |

---

# 9. Cierre de la migración y saneamiento

El mecanismo JIT se utilizará durante un período de transición para permitir que los usuarios que todavía no hayan autenticado en el nuevo servidor migren su contraseña al realizar su primer inicio de sesión.

Una vez transcurrido el período de transición definido para la migración, se deberá verificar qué usuarios aún dependen del mecanismo JIT.

Los usuarios que no hayan utilizado el servicio y, por lo tanto, no hayan migrado su contraseña deberán ser identificados y, según la política definida para la migración:

- deshabilitados o eliminados si ya no corresponden al servicio;
- mantenidos inactivos hasta que se determine su situación;
- o tratados mediante un procedimiento específico antes de retirar JIT.

Una vez resuelta la situación de estos usuarios y cuando ya no sea necesario mantener la compatibilidad con el servidor de origen, se deberá retirar completamente la configuración utilizada para la migración JIT.

Deshabilitar el mecanismo de migración JIT, eliminando de Dovecot el `passdb`:

```text
passdb {
  driver = checkpassword
  args = /usr/local/bin/auth-migration.py
}
```

y restaurando el mecanismo de autenticación normal de iRedMail con:
```text
passdb {
    args = /etc/dovecot/dovecot-ldap.conf
    driver = ldap
}
```

La configuración original de Dovecot deberá restaurarse desde la copia de seguridad realizada antes de incorporar JIT, verificando posteriormente la configuración efectiva con:

```bash
doveconf -n
```

Eliminar del servidor los archivos utilizados exclusivamente para la migración, incluyendo:

- `/usr/local/bin/auth-migration.py`;
- `/etc/auth-migration.conf`;
- archivos temporales;
- scripts auxiliares;
- archivos de pruebas;
- logs específicos de la migración.

Revisar los directorios utilizados durante la migración para comprobar que no permanezcan:

- contraseñas;
- credenciales LDAP;
- archivos de configuración con secretos;
- datos temporales que ya no sean necesarios.
