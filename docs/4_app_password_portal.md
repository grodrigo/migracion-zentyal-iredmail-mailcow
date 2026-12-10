# Password Portal y pruebas de integración

Durante la PoC2 se desarrolló una aplicación Flask que tuvo dos objetivos relacionados:

1. ofrecer un posible portal para que los usuarios pudieran migrar/cambiar su contraseña durante la transición desde Zentyal; y
2. servir como herramienta de prueba para evaluar distintas formas de integración entre el LDAP de origen, iRedMail y Mailcow.

La aplicación no forma parte de una solución productiva definida. Algunas de sus funcionalidades o ideas pueden reutilizarse según la arquitectura finalmente adoptada.

## 1. Portal para migración de contraseñas

La idea inicial surgió antes de definir el mecanismo JIT: permitir que un usuario ingresara su contraseña actual de Zentyal, estableciera una nueva contraseña y que esta pudiera trasladarse al sistema destino.

El flujo conceptual es:

```text
Usuario
   │
   ├── contraseña actual de Zentyal
   └── nueva contraseña
          │
          ▼
    Password Portal
          │
          ├── valida credencial contra Zentyal LDAP
          │
          └── actualiza el sistema destino
```

Esta alternativa podría utilizarse si se necesitara ofrecer a los usuarios un mecanismo explícito de migración de contraseña, por ejemplo antes o durante el cambio de plataforma.

La existencia posterior de un mecanismo JIT no invalida esta posibilidad: el portal puede conservarse como alternativa operativa o como herramienta para casos en los que JIT no resulte aplicable.

## 2. Pruebas de conectividad y autenticación LDAP

Durante la PoC se comprobó el acceso al LDAP de Zentyal desde la aplicación y desde las herramientas del sistema.

Se validaron:

```text
ldapsearch
ldapwhoami
```

contra:

```text
Zentyal LDAP
```

incluyendo autenticación de usuarios mediante su DN.

Esto permitió comprobar que una aplicación externa puede validar directamente la contraseña actual de un usuario contra Zentyal sin necesidad de conocer ni almacenar su contraseña.

La aplicación implementó esta validación mediante `ldapwhoami`.

## 3. Pruebas con iRedMail

La aplicación incorporó una función para actualizar la contraseña del usuario en el LDAP utilizado por iRedMail.

El procedimiento genera un hash SSHA y ejecuta `ldapmodify` sobre el directorio de iRedMail.

De esta manera se pudo evaluar el modelo:

```text
Zentyal LDAP
     │
     │ validar contraseña actual
     ▼
Password Portal
     │
     │ actualizar credencial
     ▼
iRedMail LDAP
```

La misma experiencia sirvió posteriormente como base para estudiar alternativas de actualización de credenciales en Mailcow.

## 4. Pruebas con Mailcow

En Mailcow se evaluaron dos enfoques diferentes para la gestión de contraseñas y autenticación.

### 4.1 Mailcow como backend mediante API

Se implementó la posibilidad de modificar la contraseña de un buzón mediante:

```text
POST /api/v1/edit/mailbox
```

utilizando la API oficial de Mailcow.

El flujo es:

```text
Password Portal
       │
       ▼
Mailcow API
       │
       ▼
mailbox
```

Esta alternativa permite mantener a LDAP como fuente de identidad y utilizar Mailcow como sistema destino que recibe los cambios mediante API.

### 4.2 Mailcow utilizando LDAP como IdP

También se desplegó un OpenLDAP de prueba y se evaluó su utilización como Identity Provider de Mailcow.

Se crearon usuarios de prueba en:

```text
ou=Users,dc=example,dc=org
```

y se configuró Mailcow para utilizar el LDAP.

Durante las pruebas se modificó el atributo:

```text
mailbox.authsource
```

por ejemplo:

```sql
UPDATE mailbox
SET authsource='ldap'
WHERE username='anusername@example.org';
```

Esto permitió experimentar con la selección de la fuente de autenticación de un buzón.

La aplicación incorporó además una funcionalidad para cambiar `authsource` de forma masiva entre:

```text
ldap
mailcow
```

para facilitar las pruebas.

El objetivo era poder comparar:

```text
Mailcow
   │
   ├── authsource = mailcow
   │       └── autenticación interna
   │
   └── authsource = ldap
           └── autenticación mediante IdP LDAP
```

La PoC también incorporó una función para cambiar la contraseña directamente en el OpenLDAP utilizado como IdP y comprobar posteriormente el bind con la nueva credencial.

## 5. Creación de usuarios para las pruebas LDAP

La aplicación incorporó una pequeña herramienta para crear usuarios en el OpenLDAP de la PoC.

Esto permitió generar rápidamente cuentas de prueba con atributos como:

```text
uid
mail
cn
sn
displayName
userPassword
```

y comprobar posteriormente su autenticación.

Esta funcionalidad fue utilizada como apoyo a las pruebas de integración de Mailcow y no constituye por sí misma un mecanismo de aprovisionamiento productivo.

## 6. Qué permitió comprobar la herramienta

El desarrollo del portal permitió experimentar con varias arquitecturas posibles:

### Migración de contraseña mediante portal

```text
Zentyal LDAP
     │
     ▼
Password Portal
     │
     ▼
Sistema destino
```

Además, la posibilidad de cambiar `authsource` permitió alternar durante las pruebas entre la autenticación interna de Mailcow y la basada en LDAP.

## 7. Posibles componentes reutilizables

Aunque la aplicación no se considera productiva, durante la PoC se desarrollaron y probaron distintos componentes que podrían reutilizarse según la arquitectura definitiva:

- **Validación de la contraseña actual contra Zentyal LDAP**, para un eventual portal de migración voluntaria de contraseñas.
- **Actualización de contraseñas en iRedMail mediante LDAP**, utilizando `ldapmodify` y generación del hash SSHA.
- **Actualización de contraseñas mediante la API de Mailcow**, utilizando el endpoint `edit/mailbox`.
- **Actualización de contraseñas en el OpenLDAP utilizado como IdP de Mailcow**, incluyendo una verificación posterior mediante LDAP bind.
- **Creación de usuarios en OpenLDAP**, como herramienta de apoyo para las pruebas del IdP.
- **Gestión de `authsource` de Mailcow**, permitiendo probar la autenticación interna de Mailcow y la autenticación mediante LDAP.
- **Controles para un portal de uso por usuarios**, como reCAPTCHA, rate limiting, validación de contraseñas y registro de operaciones.

La aplicación permitió, de esta manera, explorar tanto un posible **portal de migración de contraseñas para usuarios** como distintas alternativas de integración entre el directorio de origen, iRedMail y Mailcow.

No es necesario conservar la aplicación completa para aprovechar el trabajo realizado: pueden reutilizarse únicamente los componentes que resulten necesarios para la arquitectura definitiva.