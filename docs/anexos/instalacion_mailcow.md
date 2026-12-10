# Anexo – Instalación de Mailcow

Este documento describe la instalación y preparación de **Mailcow: dockerized** realizada durante la PoC2.

La instalación se realizó sobre una máquina virtual Debian 13 (Trixie). Los valores de red, hostname y recursos corresponden al entorno utilizado en la PoC y deben adaptarse al servidor donde se realice una instalación posterior.

---

## 1. Servidor de la PoC

Se configuró el hostname:

```bash
hostnamectl set-hostname mailcow.example.org
```

La interfaz de red quedó configurada con IP estática:

```text
allow-hotplug ens18
iface ens18 inet static
    address 192.0.2.201/24
    gateway 192.0.2.1
    dns-nameservers 192.0.2.1
```

También se incorporaron en `/etc/hosts` los nombres necesarios para la PoC.

---

## 2. Recursos y almacenamiento

Mailcow requiere una cantidad considerable de memoria, por lo que durante la PoC se agregó espacio de swap:

```bash
fallocate -l 500M /swapfile2
chmod 600 /swapfile2
mkswap /swapfile2
```

y se incorporó `/swapfile2` a `/etc/fstab`:

```text
/swapfile2 none swap sw 0 0
```

La máquina utilizada disponía aproximadamente de:

```text
RAM: 3 GB
Swap: 1.4 GB
```

La cantidad de recursos utilizada en la PoC no debe tomarse como referencia para una instalación productiva.

---

## 3. Preparación del sistema

Se actualizó el sistema:

```bash
apt update
apt upgrade -y
```

Se instalaron las herramientas necesarias para la instalación:

```bash
apt install -y git openssl curl gawk coreutils grep jq
```

---

## 4. Instalación de Docker

Se instaló Docker utilizando el instalador oficial:

```bash
curl -sSL https://get.docker.com/ | CHANNEL=stable sh
```

y se habilitó el servicio:

```bash
systemctl enable --now docker
```

Se verificó la instalación:

```bash
docker --version
docker compose version
```

---

## 5. Descarga e instalación de Mailcow

Se descargó Mailcow:

```bash
cd /opt
git clone https://github.com/mailcow/mailcow-dockerized
cd mailcow-dockerized
```

Se generó la configuración inicial:

```bash
./generate_config.sh
```

Durante la generación se indicó como hostname:

```text
mailcow.example.org
```

El archivo principal de configuración utilizado fue:

```text
/opt/mailcow-dockerized/mailcow.conf
```

En la PoC se configuró:

```text
MAILCOW_HOSTNAME=mailcow.example.org
SKIP_CLAMD=y
```

Se deshabilitó ClamAV debido a las limitaciones de recursos de la máquina utilizada para la prueba.

Finalmente se inició el stack:

```bash
docker compose up -d
```

El estado de los contenedores puede comprobarse con:

```bash
docker compose ps
```

---

## 6. Problemas de resolución DNS

Durante la instalación se detectó un problema importante de resolución DNS desde los contenedores de Mailcow.

Los síntomas incluían:

- contenedores sin resolución DNS;
- imposibilidad de descargar paquetes;
- errores durante la inicialización de algunos servicios;
- problemas con el contenedor `unbound-mailcow`.

Se realizaron pruebas como:

```bash
docker run --rm alpine apk update
```

y:

```bash
docker compose exec unbound-mailcow dig google.com
```

El problema estaba relacionado con la resolución DNS interna y la validación DNSSEC del dominio institucional `example.org`.

Para la PoC fue necesario modificar:

```text
/opt/mailcow-dockerized/data/conf/unbound/unbound.conf
```

Se configuró Unbound para utilizar el DNS institucional y tratar `example.org` como dominio interno.

Las modificaciones relevantes fueron:

```text
server:
    module-config: "iterator"
    domain-insecure: "example.org"
    private-domain: "example.org"

forward-zone:
    name: "."
    forward-addr: 192.0.2.1
```

Después de modificar la configuración se reinició el servicio:

```bash
docker compose restart unbound-mailcow
```

Y se verificó la resolución:

```bash
docker compose exec unbound-mailcow dig google.com
```

Esta modificación fue necesaria para el entorno de la PoC debido al uso de DNS interno institucional y no debe trasladarse automáticamente a una instalación productiva sin revisar previamente la política DNS correspondiente.

---

## 7. Integración con Nginx Proxy Manager

En la PoC se decidió colocar Mailcow detrás de un Nginx Proxy Manager común a los demás servicios.

Para evitar que Mailcow administre directamente los puertos HTTP/HTTPS y los certificados Let's Encrypt, se modificó `mailcow.conf`:

```text
HTTP_PORT=8080
HTTP_BIND=
HTTPS_PORT=8443
HTTPS_BIND=

HTTP_REDIRECT=n
SKIP_LETS_ENCRYPT=y
```

De esta manera, Mailcow atiende internamente en:

```text
HTTP  8080
HTTPS 8443
```

mientras que Nginx Proxy Manager recibe las conexiones externas en los puertos 80 y 443.

---

## 8. Red Docker compartida

Se creó una red Docker externa para permitir que los servicios de la PoC fueran accesibles entre sí:

```bash
docker network create npm-network
```

Mailcow se incorporó a esta red mediante:

```text
docker-compose.override.yml
```

El archivo utilizado fue:

```yaml
version: '2.1'

services:
  nginx-mailcow:
    networks:
      npm-network:

networks:
  npm-network:
    name: npm-network
    external: true
```

El uso de un `docker-compose.override.yml` permite conservar esta modificación fuera del `docker-compose.yml` principal generado por Mailcow.

Esto es importante porque el archivo principal puede cambiar al actualizar Mailcow.

---

## 9. Certificado utilizado durante la PoC

Como la instancia no se encontraba publicada y no se utilizó Let's Encrypt, se generó un certificado autofirmado:

```bash
openssl req -x509 -nodes -days 365   -newkey rsa:2048   -keyout cert.key   -out cert.crt   -subj "/C=XX/ST=State/L=City/O=Example/CN=*.mailcow.example.org"   -addext "subjectAltName = DNS:*.mailcow.example.org, DNS:mailcow.example.org"
```

El certificado y la clave se incorporaron en Nginx Proxy Manager.

Para una instalación productiva deberá utilizarse el mecanismo de certificados definido para el entorno.

---

## 10. Nginx Proxy Manager

Nginx Proxy Manager se desplegó como un servicio independiente conectado a `npm-network`.

El acceso administrativo utilizado durante la PoC fue mediante el puerto:

```text
81
```

Desde Nginx Proxy Manager se creó un Proxy Host para Mailcow apuntando al servicio:

```text
mailcowdockerized-nginx-mailcow-1:8080
```

---

## 11. Integración de OpenLDAP para la PoC

Para las pruebas de integración LDAP se desplegó además un OpenLDAP independiente.

La finalidad de este componente fue proporcionar un directorio de prueba para evaluar la integración de Mailcow con LDAP.

OpenLDAP se conectó a:

```text
npm-network
```

y posteriormente también a:

```text
mailcowdockerized_mailcow-network
```

para permitir la comunicación directa entre los contenedores.

---

## 12. Ubicación de la instalación

Se decidió utilizar:

```text
/opt
```

como ubicación para los componentes desplegados.

La estructura utilizada quedó conceptualmente:

```text
/opt/
├── mailcow-dockerized/
├── openldap/
├── nginxproxymanager/
└── passwordportal/
```

Esta organización permite separar los distintos componentes y facilita su administración.

Sobre esta instalación se realizaron posteriormente las pruebas documentadas en [`docs/3_migracion_mailcow.md`](../3_migracion_mailcow.md), incluyendo creación de buzones, migración de contactos, migración de Maildir, integración LDAP, API y mecanismos de autenticación.

> **Nota:** este documento describe la instalación concreta realizada para la PoC2. Los valores de IP, hostname, recursos, certificados, DNS y contraseñas deben considerarse específicos del laboratorio y no deben copiarse directamente a producción.
