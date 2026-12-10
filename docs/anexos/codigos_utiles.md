# Anexo — Códigos útiles

> Este documento reúne comandos, consultas SQL y scripts de apoyo utilizados durante el relevamiento, análisis y preparación de la migración.
>
> Los comandos se presentan como referencia y no necesariamente deben ejecutarse en todos los casos. Los resultados incluidos corresponden al relevamiento realizado sobre el servidor de origen y sirven como antecedente para la migración.

---

# LDAP

## Acceso administrativo

El usuario administrador utilizado para las consultas fue:

```text
DN:
cn=zentyal,dc=example,dc=org
```

La contraseña se obtiene desde:

```text
/var/lib/zentyal/conf/ldap.passwd
```

> **Nota de seguridad:** este archivo contiene información sensible. No debe incorporarse al repositorio ni distribuirse como parte de la documentación.

## Exportación completa de LDAP

La herramienta `slapcat` de OpenLDAP permite exportar el contenido completo de la base de datos LDAP al formato LDIF:

```bash
slapcat > zentyal-ldap.ldif
```

## Archivos relevantes

```text
/var/lib/zentyal/latestversion
/etc/zentyal/zentyal.conf
/etc/dovecot/dovecot-ldap.conf
```

## UID/GID utilizados por Dovecot

Para identificar los UID/GID utilizados por Dovecot:

```bash
grep uid /etc/dovecot/*
grep gid /etc/dovecot/*
```

Resultado observado, entre otros:

```text
/etc/dovecot/dovecot.conf:mail_uid=107
/etc/dovecot/dovecot.conf:first_valid_uid = 107
/etc/dovecot/dovecot.conf:mail_gid=112
/etc/dovecot/dovecot.conf:first_valid_gid = 112
```

Estos valores pueden ser necesarios posteriormente para preservar correctamente permisos y propietarios durante la migración.

## Probar acceso LDAP

```bash
ldapsearch -x -H ldap://127.0.0.1:390 \
  -D "cn=zentyal,dc=example,dc=org" \
  -W \
  -b "dc=example,dc=org"
```

## Cantidad de usuarios LDAP

```bash
grep -c "^objectClass: inetOrgPerson" zentyal-ldap.ldif
```

Resultado observado:

```text
1145
```

## Cantidad de cuentas de correo

```bash
grep "^mail:" zentyal-ldap.ldif | wc -l
```

Resultado observado:

```text
1145
```

## Usuarios con `employeeNumber`

Para procesar cada entrada completa del LDIF:

```bash
awk '
BEGIN{person=0;emp=0}
/^dn: /{
    if(person && emp) c++
    person=0
    emp=0
}
/^objectClass: inetOrgPerson$/ {person=1}
/^employeeNumber:/ {emp=1}
END{
    if(person && emp) c++
    print c
}' zentyal-ldap.ldif
```

## Usuarios sin `employeeNumber`

```bash
awk '
BEGIN{person=0;emp=0}
/^dn: /{
    if(person && !emp) c++
    person=0
    emp=0
}
/^objectClass: inetOrgPerson$/ {person=1}
/^employeeNumber:/ {emp=1}
END{
    if(person && !emp) c++
    print c
}' zentyal-ldap.ldif
```

## Verificación del total

Se verificó la consistencia de los resultados mediante:

```bash
expr 366 + 779
```

Resultado:

```text
1145
```

## Estructura de usuarios

```bash
ldapsearch -x -H ldap://127.0.0.1:390 \
  -D "cn=zentyal,dc=example,dc=org" \
  -W \
  -b "dc=example,dc=org" \
  "(uid=*)" uid mail userPassword
```

Ejemplo de resultado:

```text
userPassword:: e0s1S0VZfQ==
```

Decodificación del ejemplo:

```bash
echo 'e0s1S0VZfQ==' | base64 -d
```

Resultado:

```text
{K5KEY}
```

Interpretación realizada durante el relevamiento:

```text
La contraseña es gestionada por Kerberos; no hay un hash reutilizable en LDAP.
```

## Relay de correo

Para consultar el relay configurado en Postfix:

```bash
postconf | grep relayhost
```

Resultado observado:

```text
relayhost = relay.example.net
```

## Unidades organizativas LDAP

Para relevar la estructura del directorio:

```bash
ldapsearch -x \
  -H ldap://127.0.0.1:390 \
  -D "cn=zentyal,dc=example,dc=org" \
  -W \
  -b "dc=example,dc=org" \
  "(objectClass=organizationalUnit)" \
  ou
```

---

# Roundcube

## Versión de Roundcube

```bash
cat /home/correo/public_html/program/include/iniset.php | grep RCMAIL_VERSION
```

Resultado observado:

```text
define('RCMAIL_VERSION', '0.8.1');
```

## Base de datos

```bash
cat /home/correo/public_html/config/db.inc.php | grep db_dsnw
```

Resultado observado:

```text
use roundcubemail;
```

## 1. Relevamiento de usuarios

### 1.1 Cantidad de usuarios

```sql
SELECT COUNT(*) FROM users;
```

Resultado observado:

```text
2147
```

### 1.2 Usuarios únicos normalizados

```sql
SELECT COUNT(DISTINCT LOWER(username))
FROM users;
```

### 1.3 Detectar usuarios duplicados por diferencias de mayúsculas

```sql
SELECT
    LOWER(username),
    COUNT(*)
FROM users
GROUP BY LOWER(username)
HAVING COUNT(*) > 1;
```

También puede verificarse desde el archivo exportado:

```bash
tr '[:upper:]' '[:lower:]' < roundcube_users.txt | sort | uniq -d
```

Para contar los duplicados:

```bash
tr '[:upper:]' '[:lower:]' < roundcube_users.txt | sort | uniq -c | sort -nr | head
```

### Criterio de normalización

La estrategia definida es agrupar por dirección de correo normalizada y no por `user_id`.

### 1.4 Cantidad de usuarios con contactos

```sql
SELECT COUNT(*)
FROM (
    SELECT user_id
    FROM contacts
    GROUP BY user_id
) t;
```

Resultado observado:

```text
560
```

### 1.5 Cantidad de contactos

```sql
SELECT COUNT(*)
FROM contacts;
```

Resultado observado:

```text
11504
```

### 1.6 Contactos por usuario

```sql
SELECT
    u.username,
    COUNT(c.contact_id) contactos
FROM users u
LEFT JOIN contacts c
    ON u.user_id = c.user_id
GROUP BY u.user_id, u.username
ORDER BY contactos DESC;
```

Ejemplo de resultado:

```text
+---------------------------------------------+-----------+
| username                                    | contactos |
+---------------------------------------------+-----------+
| unEmail@example.org                     |      1100 |
| otroEmail@example.org                        |      1041 |
```

---

## 2. Consolidación de usuarios

### 2.1 Usuarios que tienen contactos repartidos entre varias cuentas

La siguiente consulta identifica usuarios que tienen contactos distribuidos entre varias cuentas y requieren normalización/consolidación:

```sql
SELECT
  t.usuario_norm,
  SUBSTRING_INDEX(
    GROUP_CONCAT(t.user_id ORDER BY t.contactos DESC),
    ',', 1
  ) AS user_id_principal,
  MAX(t.contactos) AS contactos_principal,
  SUM(t.contactos) - MAX(t.contactos) AS contactos_restantes,
  SUM(t.contactos) AS contactos_total,
  COUNT(*) AS cuentas
FROM (
  SELECT
    LOWER(u.username) AS usuario_norm,
    u.user_id,
    COUNT(c.contact_id) AS contactos
  FROM users u
  LEFT JOIN contacts c
    ON u.user_id = c.user_id
  GROUP BY u.user_id, u.username
) t
GROUP BY t.usuario_norm
HAVING
  COUNT(*) > 1
  AND (SUM(t.contactos) - MAX(t.contactos)) > 0
ORDER BY contactos_restantes DESC;
```

### 2.2 Resumen general de la consolidación

```sql
SELECT
  SUM(CASE
        WHEN contactos_principal > 0 AND contactos_restantes = 0
        THEN 1 ELSE 0 END) AS solo_principal,

  SUM(CASE
        WHEN contactos_principal = 0 AND contactos_restantes > 0
        THEN 1 ELSE 0 END) AS solo_secundarias,

  SUM(CASE
        WHEN contactos_principal > 0 AND contactos_restantes > 0
        THEN 1 ELSE 0 END) AS principal_y_secundarias,

  SUM(CASE
        WHEN contactos_principal = 0 AND contactos_restantes = 0
        THEN 1 ELSE 0 END) AS sin_contactos,

  COUNT(*) AS total_usuarios_normalizados,

  (SELECT COUNT(*) FROM users) AS total_usuarios_raw

FROM (
  SELECT
    t.usuario_norm,
    MAX(t.contactos) AS contactos_principal,
    SUM(t.contactos) - MAX(t.contactos) AS contactos_restantes
  FROM (
    SELECT
      LOWER(u.username) AS usuario_norm,
      u.user_id,
      COUNT(c.contact_id) AS contactos
    FROM users u
    LEFT JOIN contacts c
      ON u.user_id = c.user_id
    GROUP BY u.user_id, u.username
  ) t
  GROUP BY t.usuario_norm
) resumen;
```

---

# 3. Relevamiento de identidades

## 3.1 Cantidad de identidades configuradas

```sql
SELECT COUNT(*)
FROM identities
WHERE del = 0;
```

Resultado observado:

```text
2157
```

## 3.2 Usuarios con múltiples identidades

Cantidad de usuarios con más de una identidad activa:

```sql
SELECT COUNT(*)
FROM (
    SELECT user_id
    FROM identities
    WHERE del = 0
    GROUP BY user_id
    HAVING COUNT(*) > 1
) t;
```

Resultado observado:

```text
10
```

Detalle de las identidades de esos usuarios:

```sql
SELECT
    u.username,
    i.standard,
    i.email,
    i.name,
    i.organization
FROM identities i
JOIN users u USING(user_id)
WHERE i.user_id IN(
    SELECT user_id
    FROM identities
    WHERE del=0
    GROUP BY user_id
    HAVING COUNT(*)>1
)
ORDER BY u.username,i.standard DESC;
```

Ejemplo de resultado:

```text
+-------------------------+----------+---------------------------------+-----------------------+----------------------------------------------------------+
| username                | standard | email                           | name                  | organization                                             |
+-------------------------+----------+---------------------------------+-----------------------+----------------------------------------------------------+
| unEmail@example.org     |        1 | unEmail@example.org             | unEmail               |                                                          |
| unEmail@example.org     |        0 | inffoo@web.com                  | Web Mail              | Web Mail                                                 |
```

## 3.3 Identidades con firma

```sql
SELECT COUNT(*)
FROM identities
WHERE signature IS NOT NULL
  AND TRIM(signature) <> '';
```

Resultado observado:

```text
204
```

## 3.4 Firmas HTML

```sql
SELECT COUNT(*)
FROM identities
WHERE html_signature = 1;
```

Resultado observado:

```text
118
```

## 3.5 Usuarios con preferencias personalizadas

```sql
SELECT COUNT(*)
FROM users
WHERE preferences IS NOT NULL;
```

Resultado observado:

```text
1017
```

## 3.6 Cantidad de grupos y usuarios que utilizan grupos

Cantidad de grupos:

```sql
SELECT COUNT(*) FROM contactgroups;
```

Resultado observado:

```text
133
```

Cantidad de usuarios con grupos:

```sql
SELECT COUNT(DISTINCT user_id)
FROM contactgroups;
```

Resultado observado:

```text
39
```

## 3.7 Grupos por usuario y contactos organizados en grupos

La consulta muestra:

- `user_id` / `username`: propietario de los grupos.
- `grupos`: cantidad de grupos de contactos creados por ese usuario.
- `contactos_en_grupos`: cantidad de contactos distintos pertenecientes al menos a uno de esos grupos.

No representa la cantidad total de contactos del usuario, sino cuántos de ellos están organizados dentro de grupos.

```sql
SELECT
    cg.user_id,
    u.username,
    COUNT(DISTINCT cg.contactgroup_id) AS grupos,
    COUNT(DISTINCT cgm.contact_id) AS contactos_en_grupos
FROM contactgroups cg
JOIN users u
    ON cg.user_id = u.user_id
LEFT JOIN contactgroupmembers cgm
    ON cg.contactgroup_id = cgm.contactgroup_id
GROUP BY cg.user_id, u.username
ORDER BY grupos DESC;
```

Ejemplo de resultado:

```text
+---------+-------------------------------------+--------+---------------------+
| user_id | username                            | grupos | contactos_en_grupos |
+---------+-------------------------------------+--------+---------------------+
|    1203 | unEmail@example.org                 |     30 |                  56 |
|     280 | otroEmail@example.org                |     17 |                  15 |
```

---

# 4. Auditoría de identidades

## 4.1 Identidades eliminadas

```sql
SELECT
    u.username,
    i.email,
    i.changed,
    i.standard,
    i.del
FROM identities i
JOIN users u USING(user_id)
WHERE i.del=1;
```

Ejemplo de resultado:

```text
+------------------------------------+------------------------------------+---------------------+----------+-----+
| username                           | email                              | changed             | standard | del |
+------------------------------------+------------------------------------+---------------------+----------+-----+
| unEmail@example.org              | otroEmail@example.org            | 2022-03-14 15:55:50 |        0 |   1 |
| email3@example.org   | email4@gmail.com         | 2020-10-16 11:43:28 |        0 |   1 |
```

## 4.2 Identidades activas con correo distinto al usuario

```sql
SELECT
    u.username,
    i.email,
    i.standard,
    i.del
FROM identities i
JOIN users u USING(user_id)
WHERE i.del=0
  AND LOWER(i.email)<>LOWER(u.username);
```

## 4.3 Reply-To externos activos

```sql
SELECT
    u.username,
    i.email,
    i.`reply-to`
FROM identities i
JOIN users u USING(user_id)
WHERE i.del=0
  AND i.`reply-to`<>''
  AND i.`reply-to` NOT LIKE '%@example.org';
```

## 4.4 BCC externos

```sql
SELECT
    u.username,
    i.email,
    i.bcc
FROM identities i
JOIN users u USING(user_id)
WHERE i.bcc<>''
  AND i.bcc NOT LIKE '%@example.org';
```

## 4.5 Correos externos como identidad

```sql
SELECT
    u.username,
    i.email,
    i.name
FROM identities i
JOIN users u USING(user_id)
WHERE i.email NOT LIKE '%@example.org';
```

## 4.6 Firmas potencialmente sospechosas

```sql
SELECT
    u.username,
    i.email,
    LEFT(i.signature,150)
FROM identities i
JOIN users u USING(user_id)
WHERE i.signature REGEXP
    'Toyota|Lottery|winner|Congratulations|million|claim|bank|beneficiary|donation|airport|inherit|fund|compensation';
```

---

# 5. Comparación de Roundcube con LDAP

## 5.1 Extraer los correos del LDAP

Desde el LDIF:

```bash
grep "^mail:" zentyal-ldap.ldif \
  | cut -d' ' -f2 \
  | tr '[:upper:]' '[:lower:]' \
  | sort -u > ldap_clean.txt
```

Contar:

```bash
wc -l ldap_clean.txt
```

## 5.2 Extraer los usuarios de Roundcube

Desde MySQL:

```sql
SELECT username
FROM users;
```

Guardar el resultado y luego normalizarlo:

```bash
tr '[:upper:]' '[:lower:]' < roundcube_users.txt \
  | sort -u > rc_clean.txt
```

Contar:

```bash
wc -l rc_clean.txt
```

## 5.3 Usuarios en Roundcube pero no en LDAP

```bash
comm -23 rc_clean.txt ldap_clean.txt > rc_sin_ldap.txt
```

Cantidad:

```bash
wc -l rc_sin_ldap.txt
```

## 5.4 Usuarios en LDAP pero no en Roundcube

```bash
comm -13 rc_clean.txt ldap_clean.txt > ldap_sin_rc.txt
```

Cantidad:

```bash
wc -l ldap_sin_rc.txt
```

## 5.5 Usuarios presentes en ambos

```bash
comm -12 rc_clean.txt ldap_clean.txt > comunes.txt
```

Cantidad:

```bash
wc -l comunes.txt
```

## 5.6 Verificación

Debería cumplirse:

```text
LDAP = comunes + ldap_sin_rc
Roundcube = comunes + rc_sin_ldap
```

## 5.7 Usuarios únicos directamente desde MySQL

```sql
SELECT COUNT(DISTINCT LOWER(username))
FROM users;
```

Este valor debería coincidir con la cantidad de líneas de `rc_clean.txt`.

## 5.8 Detectar correos duplicados en LDAP

```bash
grep "^mail:" zentyal-ldap.ldif \
  | cut -d' ' -f2 \
  | tr '[:upper:]' '[:lower:]' \
  | sort \
  | uniq -d
```

Para identificar los objetos correspondientes a un correo duplicado:

```bash
grep -B5 -A20 "mail: usuario1@example.org" zentyal-ldap.ldif
grep -B5 -A20 "mail: usuario2@example.org" zentyal-ldap.ldif
```

Durante el relevamiento se observó que se trataba de dos objetos `inetOrgPerson` distintos con el mismo correo. Uno tenía un `cn` válido y el otro correspondía a registros de prueba:

```text
cn: probando
cn: Yeti
```

Estos registros deberían revisarse y depurarse antes de importar o crear las cuentas.

---

# 6. Configuración de Postfix

## `sender_access`

```bash
cat /etc/postfix/sender_access
```

Ejemplo:

```text
unEmail@example.org REJECT Estamos en mantenimiento. Por favor intente nuevamente más tarde.
```

## `recipient_bcc`

```text
/etc/postfix/recipient_bcc
```

Ejemplo:

```text
unEmail@example.org unEmail@iredmail.example.org
otroEmail@example.org otroEmail@iredmail.example.org
... etc
```

## `tls_policy`

```text
/etc/postfix/tls_policy
```

Contenido observado:

```text
[192.0.2.200]:25 none
[192.0.2.201]:25 none
```

## `transport`

```text
/etc/postfix/transport
```

> No es necesario modificar este archivo

## Configuración efectiva de Postfix

Para consultar la configuración efectiva se utiliza `postconf`.

Archivo de configuración:

```text
/etc/postfix/main.cfg
```

Ejemplo de configuración observada:

```text
mynetworks = 127.0.0.0/8 192.168.0.0/24 etc
```

---

# 7. Verificación de autenticación Dovecot

Ejemplo para confirmar que la autenticación real funciona:

```bash
doveadm auth unEmail@example.org
Password:
passdb: unEmail@example.org auth succeeded
extra fields:
  user=unEmail@example.org
```

---

# Notas pendientes de verificación

- Para algunas pruebas se cambió `/etc/postfix/transport` en principio no se necesita cambiar pero un administrador debería revisar su contenido.
