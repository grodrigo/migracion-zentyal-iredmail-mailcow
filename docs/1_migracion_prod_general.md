# Migración de correo — Preparación, relevamiento y normalización
> Documento general de referencia para la migración del servicio de correo.
>
> Este documento cubre la preparación del servidor de origen, respaldos, relevamiento de usuarios, depuración de LDAP y Roundcube, auditoría de identidades y normalización de la base de datos.
>
> Los procedimientos específicos de seguridad, los códigos/scripts de utilidad y la implementación concreta de iRedMail se documentan por separado.
>
> **Como prerrequisito para la preparación de los datos y las etapas posteriores de la migración, se deberá disponer de una instalación funcional de iRedMail/Mailcow en el servidor de destino, preparada según el procedimiento descrito en [`anexos/instalacion_iredmail.md`](anexos/instalacion_iredmail.md) o en [`anexos/instalacion_mailcow.md`](anexos/instalacion_mailcow.md).**


# PARTE I — Preparación y respaldos

---

## 1. Preparación de la migración

### 1.1 Planificación

Antes de comenzar la migración:

- Informar la ventana de mantenimiento.
- Verificar backups anteriores y espacio disponible.
- Tener el servidor destino listo y probado.

### 1.2 Congelamiento del servidor origen

El objetivo del congelamiento es impedir que la información del servidor de origen cambie durante la migración.

Detener Apache/Roundcube:

```bash
systemctl stop apache2
```

Con esto nadie puede modificar:

- contactos;
- preferencias;
- identidades;
- firmas.

Sin embargo, Postfix puede seguir recibiendo correo y Dovecot puede seguir entregándolo al Maildir.

Por lo tanto, además se debe detener:

```bash
systemctl stop postfix
systemctl stop dovecot
```

o, como mínimo, Postfix.

Con esto:

- no ingresan correos nuevos;
- no salen correos;
- no cambia ningún Maildir;
- LDAP tampoco debería modificarse porque nadie puede autenticarse.

---

## 2. Respaldos

Antes de continuar con las Partes II y siguientes, se deberán realizar y verificar los respaldos necesarios. Las recomendaciones y procedimientos para realizar cada uno de ellos se desarrollan en las secciones posteriores. A continuación se detallan los principales componentes que deben respaldarse:

- LDAP;
- Roundcube;
- Maildir;
- Postfix;
- Dovecot;
- configuración del servidor.

**Información general del servidor.**

Obtener información del sistema:

```bash
hostnamectl
uname -a
lsb_release -a
df -h
free -h
ip a
ip r
systemctl list-unit-files
```

Inventario de paquetes para poder reconstruir el servidor:

```bash
dpkg -l
apt-mark showmanual
```

**Configuración de Zentyal.**

Respaldar:

```text
/etc/zentyal
```

Este directorio contiene prácticamente toda la configuración propia de Zentyal.

Además:

```text
/var/lib/zentyal
/var/log/zentyal
```

Dependiendo de la versión, `/var/lib/zentyal` puede guardar bastante información.

Los logs pueden ser necesarios posteriormente para revisar problemas durante la migración.

**LDAP.**

#### Base LDAP

Exportar la base:

```bash
slapcat > ldap.ldif
```

Exportar la configuración:

```bash
slapcat -n 0 > ldap_conf.ldif
```

Respaldar la configuración de `slapd`:

```text
/etc/ldap
```

incluyendo, según corresponda:

```text
schema
slapd.conf
ldap.conf
```

También se recomienda conservar una copia de la base física:

```text
/var/lib/ldap
```

aunque posteriormente no vaya a utilizarse.

**Postfix.**

Respaldar toda la configuración:

```text
/etc/postfix
```

No respaldar solamente `main.cf`, ya que existen numerosos mapas y otros archivos de configuración.

**Dovecot.**

Respaldar:

```text
/etc/dovecot
```

**Roundcube.**

Respaldar completamente la base de datos mediante `mysqldump`, no solamente tablas individuales.

También respaldar:

```text
/home/correo/public_html/
```

Revisar específicamente la configuración de `mailer`.

**Maildirs.**

Este es probablemente uno de los respaldos más importantes.

Respaldar completo:

```text
/var/vmail
```

Puede utilizarse, según el espacio disponible:

```bash
rsync -aHAX
```

o:

```bash
tar
```

**Certificados.**

Respaldar:

```text
/etc/ssl
```

incluyendo los certificados correspondientes a Zentyal y Roundcube, según corresponda.

**DNS.**

Si corresponde, respaldar:

```text
/etc/bind/
```

**Logs.**

No son imprescindibles para la migración, pero se pueden conservar:

```text
/var/log/mail.log
/var/log/mail.err
/var/log/mail.info
/var/log/syslog
```

**Cron.**

Conservar:

```bash
crontab -l
```

y, según corresponda:

```text
/etc/cron*
/var/spool/cron
```

**Scripts propios.**

Respaldar todo lo que no sea estándar del sistema.

Por ejemplo:

```text
/root
/home/administrador
/usr/local/bin
/opt
```

**Configuración de red.**

Guardar:

```text
/etc/hosts
/etc/hostname
/etc/network
/etc/resolv.conf
```

**Firewall.**

Si utiliza `iptables`:

```bash
iptables-save
```

Si utiliza `nftables`:

```bash
nft list ruleset
```

### Exportación de la configuración efectiva

Además de copiar archivos, generar un directorio con la configuración expandida de los servicios.

Por ejemplo:

```bash
postconf -n > postfix-main.cf.txt
postconf -M > postfix-master.txt
doveconf -n > dovecot.conf.txt
apachectl -S > apache-vhosts.txt
slapcat -n 0 > ldap-config.ldif
slapcat -n 1 > ldap-data.ldif
mysql --all-databases --no-data > schema.sql
```

---

# PARTE II — Relevamiento

Objetivos:

- determinar la cantidad de usuarios a migrar;
- detectar inconsistencias entre LDAP y Roundcube;
- identificar cuentas huérfanas;
- conocer el volumen de contactos;
- detectar configuraciones especiales;
- establecer una línea base para validar la migración.

Los scripts del repositorio harán un relevamiento y validación generando reportes necesarios para revisión por parte del administrador. Se dejan los siguientes comandos como referencia para revisiones manuales.

**Exportar usuarios LDAP**

```bash
ldapsearch -x -H ldap://127.0.0.1:390 \
  -D "cn=zentyal,dc=example,dc=org" \
  -W \
  -b "dc=example,dc=org" "(uid=*)" mail \
  | grep "^mail:" | awk '{print $2}' > ldap_users.txt
```

**Exportar usuarios Roundcube**

```bash
mysql -u root -p -N -e \
"SELECT username FROM roundcubemail.users;" \
> roundcube_users.txt
```

**Normalizar**

Convertir a minúsculas, ordenar y eliminar duplicados:

```bash
tr '[:upper:]' '[:lower:]' < roundcube_users.txt | sort | uniq > rc_clean.txt
tr '[:upper:]' '[:lower:]' < ldap_users.txt | sort | uniq > ldap_clean.txt
```

**Comparar**

Usuarios presentes en Roundcube pero ausentes en LDAP:

```bash
comm -23 rc_clean.txt ldap_clean.txt > rc_sin_ldap.txt
```

Usuarios presentes en LDAP pero ausentes en Roundcube:

```bash
comm -13 rc_clean.txt ldap_clean.txt > ldap_sin_rc.txt
```

Para ver solamente los dominios no institucionales:

```bash
grep -vi '@example\.org$' ldap_users.txt
```


## SEGURIDAD
> Consultar el documento específico de seguridad antes de continuar en: [`anexos/auditoria_seguridad_cuentas.md`](anexos/auditoria_seguridad_cuentas.md).

---

# PARTE III — Preparación de datos / LDAP

## Mapa de scripts

| Etapa | Script | Entrada | Salida | Modifica datos | Requiere revisión |
|---|---|---|---|---|---|
| LDAP | `02_filtrar_usuarios_ldif.py` | `zentyal-ldap.ldif` | `usuarios.ldif` | No | No |
| LDAP | `03_validar_usuarios_ldif.py` | `usuarios.ldif` | Informe por consola y `work/usuarios_dominios_no_institucionales.csv` | No | Sí |
| LDAP | `04_convertir_usuarios_ldif_a_csv.py` | `usuarios.ldif` | `work/usuarios.csv` | No | No |
| Roundcube | `05_1_depurar_usuarios_roundcube.py` | DB + LDAP CSV | CSV | Sí, solo con `--apply` | Sí |
| Roundcube | `05_2_validar_roundcube.py` | DB | CSV | No | Sí |
| Normalización | `06_1_normalizar_usuarios.py` | DB | DB `user_normalization_map` + `work/user_normalization_map.csv` | Sí, solo tabla de control | No |
| Normalización | `06_2_consolidar_contactos.py` | DB + mapa | DB + `work/contactos_pendientes.csv` | Sí | Sí |
| Normalización | `06_3_validar_grupos.py` | DB | Informe por consola + logs | No | Sí |
| Normalización | `06_4_auditar_identidades.py` | DB `user_normalization_map` | CSV + logs | No | Sí |
| Normalización | `06_5_consolidar_identidades.py` | DB + CSV de revisión | DB + logs | Sí | Sí |
| Normalización | `06_6_eliminar_registros_obsoletos.py` | DB | DB + logs | Sí | Sí |
| Migración | `12_migrar_roundcube.py` | DB normalizada | Destino | Sí | — |

---

## Setup inicial
Luego de completar los siguientes puntos:

- [x] Stopear servicios
- [x] Backup de todo lo necesario
- [x] Tener nueva vm destino configurada
- [x] Tener disponible la plataforma de destino y su mecanismo de importación preparado

Continuar con:
- Clonar el presente repositorio en `/root/migration`
- - Crear `scripts/config.py` a partir de `scripts/config.py.example`.
- - Si se implementa el mecanismo JIT de iRedMail, crear
  `scripts/iredmail/auth-migration.conf` a partir de
  `scripts/iredmail/auth-migration.conf.example`.
- Copiar la base de datos antigua de Roundcube de Zentyal al servidor actual
  como la base de datos `roundcube_old`.

```text
zentyal-ldap.ldif
```

a:

```text
~/migration/scripts
```

Copiar la base de datos antigua del Roundcube de Zentyal al servidor actual como la base de datos:

```text
roundcube_old
```
---
### Directorio de ejecución

Los scripts deben ejecutarse desde el directorio `scripts/`, que constituye
la raíz de ejecución de las herramientas de migración.

```bash
cd /root/migration/scripts
```

Y luego por ejemplo:
```bash
python3 common/02_filtrar_usuarios_ldif.py
python3 common/03_validar_usuarios_ldif.py
python3 common/04_convertir_usuarios_ldif_a_csv.py
```

El flujo utiliza `migration_utils.py` para mantener un registro simple de los pasos ejecutados mediante `migration.state` y verificar las condiciones mínimas de ejecución de los scripts que lo requieren.

---

## 3. Exportación y depuración de usuarios LDAP

### 3.1 Preparación del directorio LDAP

#### 3.1.1 Exportación

Exportar todos los usuarios mediante `ldapsearch` o `slapcat`.

Con `ldapsearch` en el servidor zentyal:

```bash
ldapsearch \
  -x \
  -H ldap://127.0.0.1:390 \
  -D "cn=zentyal,dc=example,dc=org" \
  -W \
  -b "ou=Users,dc=example,dc=org" \
  "(objectClass=inetOrgPerson)" \
  > zentyal-ldap.ldif
```

O mediante:

```bash
slapcat > zentyal-ldap.ldif
```

#### 3.1.2 Filtrado

El script:

```text
02_filtrar_usuarios_ldif.py
```

toma como entrada uno de esos LDIF y genera un nuevo archivo que contiene únicamente los atributos necesarios para la migración:

- `dn`
- `uid`
- `mail`
- `quota`
- `employeeNumber`
- `cn`
- `givenName`
- `sn`
- `description`

Salida:

```text
usuarios.ldif
```

#### 3.1.3 Validación

Revisar y depurar `usuarios.ldif`, ya que no necesariamente todos los usuarios del LDAP deben migrarse.

Ejecutar:

```bash
03_validar_usuarios_ldif.py
```

El script verifica:

- correos duplicados (la misma dirección asignada a más de un usuario);
- usuarios sin atributo `mail`;
- registros `cn: probando`;
- registros `cn: Yeti`;
- otros usuarios que se quieran excluir.

El resultado se genera en la terminal y, cuando encuentra dominios no institucionales, `work/usuarios_dominios_no_institucionales.csv`

#### 3.1.4 Depuración

Depurar `usuarios.ldif` con las cuentas finales.

Revisar el archivo a partir del informe generado durante la etapa anterior y eliminar o corregir manualmente los registros que no deban migrarse.

Entre ellos pueden encontrarse:

- cuentas de prueba;
- registros duplicados;
- usuarios sin dirección de correo electrónico;
- cuentas obsoletas;
- cualquier otro objeto que, por decisión del administrador, no deba formar parte del nuevo sistema.

#### 3.1.5 Generación de `usuarios.csv`

Ejecutar:

```text
04_convertir_usuarios_ldif_a_csv.py
```

El script toma como entrada:

```text
usuarios.ldif
```

y genera:

```text
usuarios.csv
```

con el siguiente formato:

```text
uid,mail,cn,givenName,sn,quota,employeeNumber,description
```

### 3.2 Relevar cuentas de servicio

Antes de la puesta en producción deberá confeccionarse un listado de las cuentas utilizadas por:

- aplicaciones;
- servicios SMTP;
- scripts;
- procesos automáticos.

Estas cuentas pueden no autenticarse mediante IMAP o Webmail, por lo que el mecanismo de migración Just-In-Time no garantiza por sí solo la actualización de sus credenciales.

Para cada cuenta deberá definirse si:

1. se migrará la contraseña previamente;
2. se asignará una nueva contraseña; o
3. se actualizará la configuración de la aplicación correspondiente.

---

# Parte IV - Preparación de los datos de Roundcube

### 4.1 Depuración de usuarios de Roundcube

Script:

```text
05_1_depurar_usuarios_roundcube.py
```

Este script compara los usuarios existentes en la base Roundcube de origen (`OLD_DB`) con los usuarios existentes en el LDAP institucional de Zentyal.

Normaliza las direcciones de correo para realizar la comparación sin distinguir mayúsculas y minúsculas.

Genera:

```text
usuarios_a_eliminar.csv
usuarios_solo_ldap.csv
usuarios_comunes.csv
```

Por defecto se ejecuta en **DRY-RUN**, por lo que no modifica la base.

Los usuarios presentes en Roundcube pero ausentes en LDAP se consideran candidatos a eliminación.

Una vez revisado:

```text
usuarios_a_eliminar.csv
```

puede ejecutarse:

```bash
python3 05_1_depurar_usuarios_roundcube.py --apply
```

En modo `--apply`, el script elimina esos usuarios exclusivamente de la base Roundcube de origen definida en `OLD_DB`.

---

### 4.2 Revisión de inconsistencias detectadas

La ejecución de:

```text
05_2_validar_roundcube.py
```

no modifica la base de datos.

Su finalidad es generar reportes que el administrador deberá revisar antes de iniciar la normalización.

#### Revisión obligatoria antes de migrar

- `firmas_sospechosas.csv`
- `identidades_sospechosas.csv`
- `identidades_con_configuracion_distinta.csv`
- `identidades_multiples_standard.csv`

#### Revisión recomendada

Conviene verificar que sigan siendo válidos:

- `identidades_externas.csv`
- `identidades_eliminadas.csv`
- `replyto_externos.csv`
- `bcc_externos.csv`

#### Sólo informativo

Estos casos son resueltos automáticamente por los scripts:

- `usuarios_duplicados.csv`
- `contactos_a_consolidar.csv`
- `identidades_duplicadas.csv`

### Acciones recomendadas por reporte

| Archivo | Acción recomendada |
|---|---|
| `usuarios_duplicados.csv` | No realizar modificaciones. Será resuelto automáticamente durante la normalización (`06_1_normalizar_usuarios.py`). |
| `contactos_a_consolidar.csv` | No realizar modificaciones. La consolidación será realizada automáticamente por `06_2_consolidar_contactos.py`. |
| `identidades_externas.csv` | Verificar que la identidad corresponda a una dirección de envío válida. Eliminar aquellas que ya no deban conservarse. |
| `identidades_eliminadas.csv` | Revisar si corresponde mantenerlas marcadas como eliminadas o eliminarlas definitivamente. |
| `replyto_externos.csv` | Confirmar que el Reply-To continúe siendo necesario y apunte al destinatario correcto. |
| `bcc_externos.csv` | Confirmar que el envío automático mediante BCC continúe siendo requerido. |
| `firmas_sospechosas.csv` | Revisar el contenido de la firma. Eliminar textos publicitarios, campañas de spam o información maliciosa. |
| `identidades_duplicadas.csv` | Revisar únicamente con fines informativos. La consolidación será realizada automáticamente durante `06_5_consolidar_identidades.py`. |
| `identidades_con_configuracion_distinta.csv` | Comparar las configuraciones de las identidades (nombre, organización, Reply-To, BCC y firma). Si existen diferencias legítimas, decidir cuál debe conservarse antes de la normalización. |
| `identidades_sospechosas.csv` | Revisar cuidadosamente nombres, organizaciones, firmas y direcciones asociadas. Si corresponden a campañas de spam, phishing o configuraciones ajenas al usuario, eliminarlas antes de continuar. |
| `identidades_multiples_standard.csv` | Verificar que exista una única identidad predeterminada por usuario. En caso contrario, definir manualmente cuál debe permanecer como estándar. |

---

# PARTE V — Normalización de Roundcube

## 5. Normalización de la base de Roundcube

Una vez finalizada la etapa de validación y revisadas las inconsistencias detectadas, se procede a normalizar la base de datos de trabajo:

```text
roundcube_old
```

Los scripts utilizados se encuentran en:

```text
06_scripts_normalizacion/
```

Antes de ejecutar el proceso debe crearse `config.py` a partir de `config.py.example`, utilizando la misma configuración que posteriormente empleará el proceso de migración de contactos (`12_migrar_roundcube.py`).

La normalización se ejecuta mediante el script principal:

```text
06_normalizar_roundcube.py
```

que invoca secuencialmente los siguientes módulos.

| Orden | Script | Función |
|---:|---|---|
| 1 | `06_1_normalizar_usuarios.py` | Detecta usuarios equivalentes (ignorando diferencias de mayúsculas y minúsculas), selecciona el usuario principal y genera la tabla `user_normalization_map` y su representación CSV en `work/user_normalization_map.csv`. |
| 2 | `06_2_consolidar_contactos.py` | Consolida los contactos de los usuarios secundarios sobre el usuario principal, preservando la información más completa, las membresías a grupos y eliminando duplicados cuando corresponde. |
| 3 | `06_3_validar_grupos.py` | Verifica la consistencia de los grupos de contactos luego de la consolidación, comprobando la inexistencia de grupos activos duplicados, referencias huérfanas y otras inconsistencias. |
| 4 | `06_4_auditar_identidades.py` | Analiza las identidades de los usuarios que serán consolidados, identifica conflictos y determina qué casos pueden resolverse automáticamente y cuáles requieren revisión manual. |
| 5 | `06_5_consolidar_identidades.py` | Consolida las identidades de envío (`identities`) de los usuarios secundarios sobre el usuario principal, evitando duplicados y preservando la configuración más completa. |
| 6 | `06_6_eliminar_registros_obsoletos.py` | Elimina los usuarios secundarios y los registros auxiliares que, luego de la normalización, ya no poseen referencias válidas dentro de la base de datos. |

Los módulos que registran actividad generan archivos de log en el directorio:

```text
logs/
```

y muestran un resumen por consola.

### 5.1 Auditoría de identidades

Como parte del proceso de normalización se ejecuta:

```text
06_4_auditar_identidades.py
```

**Objetivo:** identificar las identidades que, luego de la normalización de usuarios, quedarían asociadas a un mismo usuario y dirección de correo electrónico.

El script no modifica la base de datos.

Analiza las identidades del usuario principal y de los usuarios secundarios definidos en `user_normalization_map`, clasificando cada caso en una de las siguientes categorías:

| Estado | Descripción |
|---|---|
| `APTO` | Las identidades son compatibles y serán consolidadas automáticamente durante `06_5_consolidar_identidades.py`. |
| `REVISAR` | Existen diferencias que requieren una decisión del administrador antes de continuar. |

Genera:

```text
identidades_pendientes_revision.csv
```

Contiene únicamente los casos que requieren revisión manual.

También genera:

```text
auditoria_identidades_auto.csv
```

Contiene los casos que serán resueltos automáticamente durante la consolidación.

Además, muestra un resumen por consola con el estado general de la auditoría.

Cada registro pendiente de revisión incluye una consulta SQL para facilitar la inspección de las identidades involucradas.

### Resolución de conflictos

Para cada conflicto el administrador debe determinar cuál de las identidades representa la configuración que desea conservar luego de la migración.

Si una identidad corresponde a una configuración obsoleta, inválida o innecesaria, deberá marcarse como eliminada:

```text
del = 1
```

Cuando ambas identidades contengan información válida, deberá conservarse manualmente la configuración deseada en una única identidad y marcar la restante como eliminada.

Finalizada la revisión deberá ejecutarse nuevamente:

```text
06_4_auditar_identidades.py
```

La migración podrá continuar únicamente cuando no existan registros pendientes de revisión.

### Validaciones posteriores a la normalización

Al finalizar la normalización se verifica:

- ausencia de contactos asociados a usuarios secundarios;
- ausencia de grupos activos duplicados;
- ausencia de identidades asociadas a usuarios secundarios;
- ausencia de referencias huérfanas en `contactgroupmembers`;
- preservación íntegra de los contactos preexistentes, incluso cuando múltiples contactos comparten una misma dirección de correo electrónico pero representan entidades diferentes.

Las comprobaciones se realizan mediante consultas SQL sobre la base normalizada antes de continuar con la migración.

---

# PARTE VI — Condiciones para continuar

Las siguientes condiciones deben verificarse antes de continuar con las etapas
posteriores de la migración.

### LDAP

- [ ] No existen usuarios duplicados no resueltos.
- [ ] No existen usuarios sin `mail` que deban migrarse.
- [ ] Se identificaron las cuentas de servicio.
- [ ] `usuarios.ldif` fue revisado.

### Roundcube

- [ ] `usuarios_a_eliminar.csv` fue revisado.
- [ ] `firmas_sospechosas.csv` fue revisado.
- [ ] `identidades_sospechosas.csv` fue revisado.
- [ ] `identidades_con_configuracion_distinta.csv` fue revisado.
- [ ] `identidades_multiples_standard.csv` fue resuelto.
- [ ] `06_4_auditar_identidades.py` no devuelve casos `REVISAR`.

### Normalización

- [ ] No quedan usuarios secundarios.
- [ ] No quedan grupos duplicados.
- [ ] No quedan referencias huérfanas.
- [ ] No quedan identidades asociadas a usuarios secundarios.
- [ ] Los contactos fueron preservados y validados.