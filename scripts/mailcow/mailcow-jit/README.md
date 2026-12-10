# Mailcow JIT — Zentyal → OpenLDAP

## Objetivo

Este paquete contiene la implementación JIT validada para el escenario:

    Mailcow (authsource=ldap)
              |
              v
          OpenLDAP
              |
              +-- fallback temporal --> Zentyal LDAP

El JIT se integra en la capa PHP de Mailcow, dentro de
`ldap_mbox_login()`. No requiere modificar Dovecot mediante
`passdb`, `checkpassword` ni `passwd-verify.lua`.

## Versión de referencia

Mailcow commit de referencia:

    d1feebf

El patch fue generado sobre el archivo `data/web/inc/functions.auth.inc.php`
proporcionado para esta documentación.

SHA-256 del archivo de referencia recibido:

    25c9db7ad0d310cdeb6109c3bc1096a0112e83ab51e1229af34e5c9546ea46ba

## Contenido

- `mailcow_jit.patch`
  Patch unificado que agrega las cinco funciones JIT y modifica
  el bloque de autenticación de `ldap_mbox_login()`.

- `functions.auth.inc.php.jit-functions`
  Solo las funciones JIT que deben agregarse. Útil para reconstruir
  manualmente la modificación si el patch deja de aplicar.

- `ldap_mbox_login.replacement.txt`
  Bloque que reemplaza el `try/catch` de autenticación LDAP original.

- `apply_jit.sh`
  Hace backup, ejecuta `patch --dry-run` y, si la prueba es correcta,
  aplica el patch y recrea `php-fpm-mailcow`.

- `README.md`
  Estas instrucciones.

## Variables de entorno

Antes de probar el JIT deben estar disponibles:

    ZENTYAL_FALLBACK_ENABLED=true
    ZENTYAL_FALLBACK_HOST=<ZENTYAL_HOST>
    ZENTYAL_FALLBACK_PORT=<ZENTYAL_LDAP_PORT>
    ZENTYAL_FALLBACK_BASE=<ZENTYAL_USER_BASE>

    OPENLDAP_HOST=<OPENLDAP_HOST>
    OPENLDAP_PORT=389
    OPENLDAP_BIND_DN=<OPENLDAP_BIND_DN>
    OPENLDAP_BIND_PASSWORD=<OPENLDAP_BIND_PASSWORD>

Las credenciales no deben almacenarse en el código fuente.

## Aplicación automática

Copiar este directorio a una máquina Mailcow y ejecutar:

    cd /ruta/mailcow-jit
    ./apply_jit.sh

Por defecto se utiliza:

    /opt/mailcow-dockerized

Puede cambiarse con:

    MAILCOW_DIR=/ruta/a/mailcow ./apply_jit.sh

El script:

1. verifica que exista `data/web/inc/functions.auth.inc.php`;
2. crea un backup;
3. ejecuta `patch --dry-run`;
4. solamente si el dry-run es correcto aplica el patch;
5. recrea `php-fpm-mailcow`.

## Si el patch no aplica

NO modificar manualmente a ciegas el archivo.

Primero comparar la versión instalada con el commit de referencia:

    cd /opt/mailcow-dockerized
    git rev-parse HEAD

Si la versión cambió, revisar `functions.auth.inc.php` y reconstruir
la modificación utilizando:

    functions.auth.inc.php.jit-functions

y:

    ldap_mbox_login.replacement.txt

### Cómo reconstruir manualmente

1. Buscar:

       function ldap_mbox_login($user, $pass, $extra = null){

2. Agregar antes de esa función las cinco funciones de
   `functions.auth.inc.php.jit-functions`.

3. Dentro de `ldap_mbox_login()`, localizar el bloque que realiza:

       $iam_provider->auth()->attempt($user_res['dn'], $pass)

4. Mantener intacta la consulta LDAP anterior y el código posterior
   de provisioning/login.

5. Sustituir solamente el `try/catch` de autenticación por el contenido
   de `ldap_mbox_login.replacement.txt`.

## Desactivación

Para dejar de utilizar Zentyal como fallback:

    ZENTYAL_FALLBACK_ENABLED=false

Recrear el servicio:

    cd /opt/mailcow-dockerized
    docker compose up -d --force-recreate php-fpm-mailcow

Cuando ya no sea necesario conservar el código JIT, restaurar el backup
o retirar las funciones JIT y el bloque de fallback.
