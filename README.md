# Migración de correo: Zentyal → iRedMail / Mailcow

Código y documentación técnica de la migración del servicio de correo electrónico de una institución desde Zentyal hacia iRedMail o Mailcow.

**Autor:** Rodrigo Gil

## Descripción

El proyecto aborda la migración del servicio de correo electrónico institucional de un organismo público, actualmente implementado sobre Zentyal, hacia una nueva plataforma. Se evaluaron dos alternativas mediante pruebas de concepto (PoC): **iRedMail** y **Mailcow**.

El repositorio incluye:

- scripts de relevamiento, depuración y normalización de usuarios (LDAP) y datos de Roundcube (contactos, grupos, identidades);
- scripts de migración de usuarios, buzones (Maildir) y datos de webmail hacia iRedMail y Mailcow;
- un mecanismo de migración de contraseñas *just-in-time* (JIT), que valida al usuario contra Zentyal en su primer inicio de sesión;
- **Password Portal**, una aplicación web para el cambio de contraseñas sincronizado entre plataformas;
- la documentación técnica del relevamiento, la arquitectura y los procedimientos de instalación y migración.

## Tecnologías

| Área | Tecnologías |
|---|---|
| Lenguajes | Python 3, Bash, PHP (parche JIT para Mailcow), SQL |
| Plataformas de correo | Zentyal, iRedMail, Mailcow (dockerized) |
| Servicios | Postfix, Dovecot, OpenLDAP, Roundcube, SOGo, MySQL/MariaDB, Nginx |
| Bibliotecas Python | python-ldap, PyMySQL, mysql-connector, requests |
| Password Portal | Flask, Flask-Limiter, Google reCAPTCHA, Docker / Docker Compose |
| Infraestructura | Ubuntu Server / Debian, Docker, rsync, doveadm |

## Anonimización

Este repositorio es una versión anonimizada del trabajo original. Los dominios, nombres de host, direcciones IP, nombres de usuario y credenciales del entorno real fueron reemplazados por valores genéricos:

- dominio: `example.org` (`dc=example,dc=org`);
- servidores: `iredmail.example.org`, `mailcow.example.org`, `relay.example.net`;
- direcciones IP: rango de documentación `192.0.2.0/24` (RFC 5737);
- credenciales: `CHANGE_ME` o variables de entorno.

Los resultados de consultas incluidos en la documentación conservan valores estadísticos agregados, sin datos personales.

## Documentación

| Archivo | Contenido |
|---|---|
| [`1_migracion_prod_general.md`](docs/1_migracion_prod_general.md) | **Preparación y normalización.** Relevamiento, respaldos, análisis y depuración de LDAP y Roundcube, auditoría de identidades y normalización de datos. |
| [`2_migracion_iredmail.md`](docs/2_migracion_iredmail.md) | **Migración a iRedMail.** Creación de usuarios y buzones, migración de Roundcube y Maildir y mecanismo JIT para contraseñas. |
| [`3_migracion_mailcow.md`](docs/3_migracion_mailcow.md) | **Migración a Mailcow.** Creación de buzones, migración de contactos y Maildir, API, LDAP y mecanismo JIT. |
| [`4_app_password_portal.md`](docs/4_app_password_portal.md) | **Password Portal.** Aplicación Flask, autenticación LDAP y actualización de contraseñas en Zentyal, iRedMail y Mailcow. |

### Anexos

| Archivo | Contenido |
|---|---|
| [`instalacion_iredmail.md`](docs/anexos/instalacion_iredmail.md) | **Instalación de iRedMail.** Preparación, instalación y verificación de la plataforma. |
| [`instalacion_mailcow.md`](docs/anexos/instalacion_mailcow.md) | **Instalación de Mailcow.** Docker, Mailcow, DNS, Nginx Proxy Manager, certificados y OpenLDAP. |
| [`relevamiento_y_arquitectura.md`](docs/anexos/relevamiento_y_arquitectura.md) | **Relevamiento y arquitectura.** Infraestructura de origen, arquitectura de Zentyal, LDAP, Roundcube y evaluación de plataformas. |
| [`auditoria_seguridad_cuentas.md`](docs/anexos/auditoria_seguridad_cuentas.md) | **Seguridad y auditoría.** Análisis de identidades, Reply-To, BCC y configuraciones potencialmente riesgosas. |
| [`codigos_utiles.md`](docs/anexos/codigos_utiles.md) | **Códigos y consultas de referencia.** Comandos, consultas SQL, búsquedas LDAP y procedimientos auxiliares utilizados durante el relevamiento. |

## Configuración

Los archivos reales de configuración no forman parte del repositorio. Deben crearse a partir de los archivos `.example` correspondientes:

```text
scripts/config.py.example
    → scripts/config.py

scripts/iredmail/auth-migration.conf.example
    → scripts/iredmail/auth-migration.conf

passwordportal/app/passwordportal_config.py.example
    → passwordportal/app/passwordportal_config.py
```

Los archivos reales contienen valores específicos del entorno y credenciales, y están excluidos mediante `.gitignore`.

## Ejecución de los scripts

Todos los scripts deben ejecutarse desde el directorio `scripts/`, que constituye la raíz de ejecución:

```bash
cd /ruta/migration/scripts
```

Por ejemplo:

```bash
python3 common/02_filtrar_usuarios_ldif.py
python3 common/03_validar_usuarios_ldif.py
python3 common/04_convertir_usuarios_ldif_a_csv.py
...
python3 iredmail/10_create_mailboxes.py
python3 iredmail/11_bootstrap_roundcube.py
python3 iredmail/12_migrar_roundcube.py
python3 iredmail/13_migrar_maildirs.py

python3 mailcow/mailcow_create_mailboxes_from_csv.py
python3 mailcow/mailcow_migrar_maildirs.py
```

Las rutas relativas utilizadas por los scripts, como `./work/`, se interpretan respecto del directorio `scripts/`.

## Licencia

Distribuido bajo la licencia MIT. Ver [`LICENSE`](LICENSE).
