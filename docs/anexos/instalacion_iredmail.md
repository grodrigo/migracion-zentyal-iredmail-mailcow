# Anexo — Instalación de iRedMail

> Procedimiento utilizado para preparar el servidor destino.
>
> Este documento constituye un prerrequisito para iniciar el procedimiento de auditoría, preparación y normalización de los datos.

---

## 1. Requisitos

Para la prueba de concepto se utilizó:

| Recurso | Configuración |
|---|---|
| Sistema operativo | Ubuntu Server 24.04 LTS |
| CPU | 2 vCPU |
| Memoria | 4 GB RAM |
| Disco | 40 GB |
| Particionado | LVM |
| Red | IP fija |
| Backend de usuarios | OpenLDAP |
| Web server | Nginx |
| Webmail | Roundcube |
| Versión iRedMail | 1.8.0 |

Para esta PoC se utilizó el particionado automático de Ubuntu. El volumen raíz dispone inicialmente de aproximadamente 19 GB, dejando espacio libre en el VG para poder ampliar posteriormente el sistema de archivos si fuera necesario.

Para una PoC de iRedMail se mantiene todo el almacenamiento bajo `/`; no es necesario crear un volumen `/var` independiente.

---

## 2. Configuración inicial del sistema

### 2.1 Hostname

Configurar un nombre FQDN para el servidor:

```bash
hostnamectl set-hostname iredmail.example.org
```

Verificar:

```bash
hostname -f
```

Configurar `/etc/hosts`:

```text
127.0.0.1 localhost
127.0.1.1 iredmail.example.org testmail1
```

### 2.2 Red

Configurar mediante Netplan:

- dirección IP fija;
- gateway;
- servidor DNS.

Ejemplo:

```yaml
network:
  version: 2
  ethernets:
    ens18:
      addresses:
        - "192.0.2.200/24"
      nameservers:
        addresses:
          - 192.0.2.1
      routes:
        - to: "default"
          via: "192.0.2.1"
```

Aplicar:

```bash
netplan apply
```

Verificar conectividad y resolución DNS:

```bash
ip a
ip r
ping 8.8.8.8
ping google.com
```

La resolución DNS debe funcionar correctamente antes de instalar iRedMail.

### 2.3 Zona horaria

```bash
timedatectl set-timezone America/Argentina/Buenos_Aires
```

Verificar:

```bash
timedatectl
```

### 2.4 Swappiness

Para la PoC se configuró:

```bash
sysctl vm.swappiness=10
```

Persistir:

```bash
echo "vm.swappiness=10" >> /etc/sysctl.conf
```

Verificar:

```bash
cat /proc/sys/vm/swappiness
```

---

## 3. Preparar la instalación

Actualizar los paquetes:

```bash
apt update
apt upgrade -y
```

Instalar los paquetes requeridos por el instalador:

```bash
apt install -y gzip dialog
```

No instalar previamente Postfix, Dovecot, OpenLDAP, MariaDB, Nginx, Roundcube ni los demás componentes de correo. iRedMail debe instalarse sobre un sistema limpio.

---

## 4. Snapshot

Antes de ejecutar el instalador, crear un snapshot de la VM.

Nombre sugerido:

```text
ubuntu-2404-pre-iredmail
```

Esto permite repetir la instalación desde el mismo estado inicial durante las pruebas.

---

## 5. Descargar iRedMail

Descargar la versión utilizada para la PoC y descomprimirla en `/root`.

Referencia:

```text
https://docs.iredmail.org/install.iredmail.on.debian.ubuntu.html#download-the-latest-release-of-iredmail
```

Ejemplo:

```bash
cd /root
tar xzf 1.8.0.tar.gz
cd iRedMail-1.8.0
```

El instalador se ejecuta desde este directorio:

```bash
bash iRedMail.sh
```

La ubicación `/root/iRedMail-1.8.0` corresponde únicamente al instalador; no es la ubicación donde iRedMail almacena sus datos.

---

## 6. Opciones de instalación

Durante el instalador seleccionar:

| Opción | Valor |
|---|---|
| Almacenamiento de buzones | `/var/vmail` |
| Backend de cuentas | OpenLDAP |
| Web server | Nginx |
| Dominio | `example.org` |
| Administrador del dominio | `postmaster@example.org` |
| Webmail | Roundcube |
| Administración | iRedAdmin |
| Monitorización | Netdata |
| Protección | Fail2ban |

El LDAP suffix utilizado es:

```text
dc=example,dc=org
```

La base LDAP utilizada por iRedMail queda estructurada bajo:

```text
o=domains,dc=example,dc=org
```

La configuración anterior corresponde a la instalación efectivamente realizada durante la PoC.

---

## 7. Finalización de la instalación

Al finalizar, el instalador muestra:

- ubicación del almacenamiento de buzones;
- backend LDAP;
- dominio configurado;
- componentes instalados;
- URLs de las aplicaciones;
- credenciales iniciales;
- ubicación de `iRedMail.tips`.

Revisar:

```bash
cat /root/iRedMail-1.8.0/iRedMail.tips
```

El archivo contiene información sensible. Debe almacenarse de forma segura y no incorporarse al repositorio del proyecto.

El instalador también genera:

```text
/root/iRedMail-1.8.0/config
```

Este archivo contiene credenciales y parámetros sensibles utilizados durante la instalación. Debe retirarse de la VM o almacenarse de forma segura una vez finalizada la instalación.

En instalaciones posteriores, la contraseña del administrador LDAP también puede consultarse mediante:

```text
/root/.iredmail/kv/ldap_root_password
```

Este archivo debe tratarse igualmente como información sensible.

---

## 8. Reiniciar y verificar

Reiniciar el servidor:

```bash
reboot
```

Después verificar los principales servicios:

```bash
systemctl status postfix
systemctl status dovecot
systemctl status slapd
systemctl status mariadb
systemctl status nginx
```

Verificar la versión instalada:

```bash
cat /etc/iredmail-release
```

Comprobar acceso al webmail y al panel de administración:

```text
https://iredmail.example.org/mail/
https://iredmail.example.org/iredadmin/
```

---

## 9. Acceso desde una estación sin DNS

Cuando el servidor no sea accesible directamente mediante DNS, puede utilizarse un túnel SSH:

```bash
ssh -L 8443:192.0.2.200:443 usuario@bastion.example.org
```

Agregar en el archivo `hosts` de la estación:

```text
127.0.0.1 iredmail.example.org
```

El acceso se realiza entonces mediante:

```text
https://iredmail.example.org:8443/
```

---

## 10. Estado final

Una vez completados estos pasos, el servidor debe contar con:

```text
Ubuntu 24.04
├── Postfix
├── Dovecot
├── OpenLDAP
├── MariaDB
├── Nginx
├── Roundcube
├── iRedAdmin
├── Netdata
└── Fail2ban
```

y quedar preparado para comenzar el procedimiento de migración, iniciando por la etapa de auditoría de LDAP y Roundcube.

---

## 11. Prerrequisitos para continuar con la migración

Descargar el proyecto:

```text
https://github.com/grodrigo/migracion-zentyal-iredmail-mailcow
```

en:

```text
/root/migration
```

Desde el Zentyal de origen, obtener el LDIF del LDAP:

```bash
slapcat > zentyal-ldap.ldif
```

Crear una base de datos en la VM de destino de Roundcube denominada:

```text
roundcube_old
```

Desde el Roundcube de origen, obtener la base de datos e importarla en el servidor de destino como:

```text
roundcube_old
```

Con el LDIF y la base de datos `roundcube_old` disponibles se puede iniciar la auditoría y migración.
