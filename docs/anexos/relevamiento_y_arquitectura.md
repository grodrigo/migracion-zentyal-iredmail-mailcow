# Anexo — Relevamiento, arquitectura y evaluación técnica

> **Documento técnico de referencia del proyecto de migración Zentyal → iRedMail/Mailcow**
>
> Este anexo conserva el relevamiento técnico, la descripción de la arquitectura existente y la evaluación de las plataformas realizada durante el proyecto. Los procedimientos operativos vigentes deben consultarse en los documentos específicos de implementación e instalación del repositorio.

## 1.1 Introducción

El presente documento reúne la información técnica obtenida durante el proyecto de evaluación para la migración del servicio de correo electrónico institucional, debido a las limitaciones que presentaba para su actualización y mantenimiento.

Para ello se realizó un análisis de la infraestructura existente, se evaluaron distintas alternativas tecnológicas y se desarrollaron herramientas y procedimientos destinados a validar la factibilidad de una futura migración.

El objetivo de este documento es preservar el conocimiento generado y servir como referencia técnica para futuras tareas de implementación, mantenimiento y evolución de la infraestructura de correo electrónico institucional.

Este documento está dirigido a administradores de sistemas, personal técnico de infraestructura y futuros responsables del servicio de correo electrónico institucional, con el propósito de facilitar la comprensión de la arquitectura actual, las decisiones técnicas adoptadas durante el proyecto y los procedimientos desarrollados para una futura migración.

## 1.2 Relación con el resto de la documentación

Este anexo no pretende reemplazar al resto de la documentación ni ser una guía de instalación.

La documentación se organiza de la siguiente manera:

- `1_migracion_prod_general.md`: proceso general de migración.
- `2_migracion_iredmail.md`: implementación y configuración del servidor destino iredmail.
- `3_migracion_mailcow.md`: implementación y configuración del servidor destino mailcow.
- `4_app_password_portal.md`: Portal independiente para gestionar cambios de contraseña y otras fucionalidades.
- `anexos/instalacion_iredmail.md`: procedimiento de instalación y preparación.
- `anexos/auditoria_seguridad_cuentas.md`: controles y consideraciones de seguridad.
- `anexos/codigos_utiles.md`: consultas, comandos y procedimientos auxiliares.
- `anexos/relevamiento_y_arquitectura.md`: contexto técnico, relevamiento, evaluación de alternativas y decisiones que fundamentaron la solución.

## 2. Arquitectura de la plataforma existente

La plataforma institucional de correo electrónico actual se encuentra implementada sobre Zentyal, integrando distintos componentes de software
libre. Las figuras siguientes presentan la arquitectura lógica de la plataforma y el flujo general de recepción, acceso y envío de mensajes.

> El presente punto contiene contenido técnico teórico general sobre la plataforma, si tiene conocimientos sobre los componentes siéntase libre de pasar al punto siguiente.

La Figura 2.1 muestra los principales componentes que integran la plataforma. Postfix actúa como servidor de transporte de correo, Dovecot proporciona el acceso a los buzones y la autenticación de los usuarios,
OpenLDAP almacena la información de identidades, Kerberos administra las credenciales y Roundcube ofrece acceso al correo mediante un navegador web. Los mensajes son almacenados utilizando el formato Maildir.

![Arquitectura de la plataforma](images/100000010000057A00000462186C114A.png)

Respecto al flujo del correo, como se ve en Figura 2.2 los mensajes entrantes son recibidos mediante SMTP por Postfix, que aplica las validaciones correspondientes y, cuando el destinatario pertenece al dominio local, los almacena en el buzón Maildir del usuario.
Posteriormente, Dovecot permite acceder a dichos mensajes mediante los protocolos IMAP o POP3 desde clientes de correo o a través de Roundcube.

Para el envío de mensajes, los usuarios se autentican utilizando sus credenciales institucionales y Postfix retransmite el correo a través del relay SMTP externo, manteniendo la integración con la
infraestructura existente.

### 2.3 Postfix

**Postfix** es el Mail Transfer Agent (MTA) de la plataforma y constituye el componente responsable del transporte del correo electrónico mediante el protocolo **SMTP** (Simple Mail Transfer Protocol). Su función principal consiste en recibir mensajes provenientes de Internet o de clientes autenticados, aplicar las políticas de procesamiento configuradas y entregarlos al destinatario correspondiente, ya sea localmente o reenviándolos hacia otros servidores de correo.

En la plataforma implementada sobre Zentyal, Postfix actúa como punto central para el envío y recepción de mensajes, integrándose con el resto de los componentes del sistema para completar el proceso de entrega.
Cuando un mensaje está destinado a un usuario local, Postfix lo deposita en el buzón correspondiente utilizando el formato **Maildir**, desde donde posteriormente puede ser accedido mediante Dovecot. Asimismo, utilizaba el directorio LDAP para resolver la existencia de usuarios, dominios y alias administrados por la plataforma. Para el envío de correo hacia dominios externos, Postfix retransmite los mensajes a través del relay SMTP configurado por la infraestructura institucional.

Además de la entrega de mensajes, Postfix incorpora mecanismos internos para la administración de colas de correo, permitiendo almacenar temporalmente aquellos mensajes que no pueden ser entregados inmediatamente y reintentando su envío de forma automática. Esta funcionalidad resulta fundamental para garantizar la confiabilidad del servicio ante fallas temporales de conectividad o indisponibilidad de servidores remotos.

### 2.4 Dovecot

**Dovecot** es el componente encargado del acceso a los buzones de correo mediante los protocolos **IMAP y POP3**, así como de la autenticación de los usuarios del sistema. Su función consiste en validar las credenciales suministradas por los distintos clientes de correo y permitir el acceso a los mensajes almacenados en formato **Maildir**.

En la plataforma implementada sobre Zentyal, Dovecot obtiene la información de autenticación desde OpenLDAP, integrándose con el esquema de credenciales administrado por el sistema. De esta manera, tanto el acceso mediante clientes de escritorio (como Thunderbird u Outlook) como el acceso a través del webmail comparten un mecanismo de autenticación
centralizado.

Además del proceso de autenticación, Dovecot administra el acceso concurrente a los buzones, mantiene los índices utilizados para acelerar las búsquedas y garantiza la consistencia de la información almacenada en Maildir, proporcionando una interfaz uniforme para los distintos clientes de correo.

### 2.5 OpenLDAP

OpenLDAP constituye el directorio centralizado de identidades utilizado por Zentyal para la administración de usuarios, grupos y demás objetos relacionados con el servicio de correo electrónico. El directorio almacena la información necesaria para identificar las cuentas de usuario y proporciona a los distintos servicios de la plataforma una fuente común de información sobre identidades, dominios, alias y otros objetos administrativos.

La información se organiza mediante una estructura jerárquica (Directory Information Tree, DIT), compuesta por distintas unidades organizativas (Organizational Units, OU) que agrupan los diferentes tipos de objetos administrados por el sistema. Entre ellas se encuentran las unidades destinadas a usuarios, grupos, alias y otros elementos utilizados por la infraestructura de correo electrónico.

Los registros almacenados en el directorio incluyen atributos como identificadores de usuario, direcciones de correo electrónico, nombres, apellidos, cuotas de almacenamiento y otros metadatos utilizados por los distintos componentes de la plataforma. Esta organización permite centralizar la administración de identidades y mantener un único repositorio de información para todos los servicios que requieren autenticación o consulta de usuarios.

```text
dc=example,dc=org
│
├── ou=Users
│   ├── uid=usuario1
│   ├── uid=usuario2
│   └── ...
│
├── ou=Groups
│
├── ou=UsersExt
│
└── ou=Aliases
```

### 2.6 Kerberos

Si bien OpenLDAP almacena la información de identidad de los usuarios, la gestión de las credenciales en Zentyal se encuentra integrada con Kerberos, protocolo de autenticación que permite validar la identidad de los usuarios sin almacenar directamente las contraseñas reutilizables en el directorio LDAP.

En esta arquitectura, OpenLDAP y Kerberos cumplen funciones complementarias. Mientras LDAP mantiene la información descriptiva de las cuentas de usuario, Kerberos administra las credenciales utilizadas durante el proceso de autenticación. De esta manera, los distintos servicios de la plataforma pueden consultar la información de identidad en LDAP y delegar la validación de las contraseñas al mecanismo de autenticación proporcionado por Kerberos.

### 2.7 Roundcube

Roundcube es el cliente web de correo (webmail) utilizado por la plataforma Zentyal, permitiendo a los usuarios acceder a sus buzones mediante un navegador web sin necesidad de utilizar un cliente de correo de escritorio.

Para el acceso a los mensajes, Roundcube utiliza el protocolo IMAP, comunicándose con Dovecot, mientras que el envío de mensajes se realiza mediante SMTP a través de Postfix. De esta manera, Roundcube actúa únicamente como una interfaz de usuario, delegando el almacenamiento de los mensajes y la autenticación en los componentes correspondientes de la plataforma.

Además del acceso al correo electrónico, Roundcube mantiene una base de datos propia donde almacena información específica del usuario, como las preferencias de configuración, identidades de envío, reglas personales y la libreta de contactos. Esta información es independiente del directorio LDAP y forma parte exclusivamente del funcionamiento del cliente web.

```text
      Navegador Web
            │
            ▼
       Roundcube
            │
      IMAP / SMTP
      ▼           ▼
  Dovecot      Postfix
      │
      ▼
 OpenLDAP + Kerberos
 ```

### 2.8 Maildir

Maildir es el formato de almacenamiento utilizado por la plataforma para los buzones de correo electrónico. A diferencia de otros formatos tradicionales, almacena cada mensaje como un archivo independiente dentro del sistema de archivos, organizando la información en una estructura de directorios estandarizada.

Cada buzón contiene, entre otros, los directorios cur, new y tmp, encargados de almacenar respectivamente los mensajes ya procesados, los mensajes recién entregados y los archivos temporales utilizados durante la recepción del correo. Asimismo, las carpetas creadas por el usuario, como Drafts, Sent o Trash, se representan mediante subdirectorios adicionales dentro del mismo Maildir.

El uso de Maildir proporciona ventajas como el acceso concurrente a los buzones, una mayor tolerancia a fallos y la posibilidad de manipular los mensajes directamente desde el sistema de archivos sin necesidad de convertir el formato de almacenamiento.

```text
Maildir/
│
├── cur/
├── new/
├── tmp/
├── .Drafts/
├── .Sent/
├── .Trash/
└── ...
```

### 3. Relevamiento técnico

Una vez comprendida la arquitectura de la plataforma existente, se realizó un relevamiento técnico con el objetivo de identificar la información necesaria para una futura migración y conocer en detalle la organización de los distintos componentes del sistema.

### 3.1 Servidor Zentyal

La plataforma **Zentyal**, sobre la cual se encontraba implementado el servicio de correo, actuaba principalmente como una plataforma de integración, centralizando la configuración de componentes como Postfix, Dovecot, OpenLDAP, Kerberos y Roundcube, además de incorporar herramientas propias para su administración.

Durante el relevamiento se identificaron, entre otros, los siguientes archivos de configuración:

```text
/var/lib/zentyal/latestversion
/etc/zentyal/zentyal.conf
/etc/dovecot/dovecot-ldap.conf
```

Los principales componentes identificados fueron:

| Componente         | Versión                             | Función                                              |
| ------------------ | ----------------------------------- | ---------------------------------------------------- |
| Zentyal            | **3.3.10**                          | Plataforma de administración e integración           |
| Ubuntu             | **12.04.4 LTS (Precise Pangolin)**  | Sistema operativo                                    |
| Apache HTTP Server | **2.2.22**                          | Servidor web (Roundcube y paneles de administración) |
| Postfix            | **2.9.6**                           | Transporte de correo (SMTP)                          |
| Dovecot            | **2.0.19**                          | Acceso a buzones (IMAP/POP3) y autenticación         |
| OpenLDAP (slapd)   | **2.4.28**                          | Directorio de usuarios                               |
| Kerberos           | **MIT Kerberos 1.10 / Heimdal 1.6** | Autenticación centralizada                           |
| Roundcube          | **0.9.3-zentyal3**                  | Cliente web de correo                                |

**Tabla 3.1.** Componentes principales identificados durante el relevamiento de la plataforma.

### 3.2 Directorio OpenLDAP

Se utilizó la herramienta `slapcat` de OpenLDAP para exportar el contenido completo de la base de datos LDAP al formato **LDIF (LDAP Data Interchange Format)**. Este archivo de texto contiene las entradas y atributos del directorio y permite realizar análisis sin consultar directamente el servidor en producción, además de servir como insumo para respaldos y procesos de migración.

También se realizaron consultas LDAP sobre el árbol del directorio, identificando la estructura de unidades organizativas, las clases de objetos utilizadas y los atributos asociados a cada tipo de registro.

| OU         | Contenido                                              | Relevancia para la migración         |
| ---------- | ------------------------------------------------------ | ------------------------------------ |
| `Users`    | Usuarios internos                                      | Migración de cuentas                 |
| `UsersExt` | Usuarios externos                                      | Análisis de usuarios externos        |
| `Groups`   | Grupos                                                 | Relevamiento de grupos               |
| `postfix`  | Configuración específica de Postfix (dominios y alias) | Configuración del servicio de correo |

#### Resumen del directorio LDAP

| Concepto                      | Cantidad |
| ----------------------------- | -------: |
| Entradas `inetOrgPerson`      | **1145** |
| Entradas con atributo `mail`  | **1145** |
| Usuarios con `employeeNumber` |  **366** |
| Usuarios sin `employeeNumber` |  **779** |

El análisis permitió comprobar que los registros correspondientes a usuarios utilizaban principalmente la clase `inetOrgPerson`, incorporando además atributos específicos empleados por Zentyal para la administración del servicio de correo electrónico.

Entre los atributos relevados se identificaron `uid`, `mail`, `givenName`, `cn`, `sn`, `employeeNumber`, cuotas de almacenamiento y otros metadatos administrativos utilizados posteriormente durante el proceso de migración.

| Atributo         | Descripción                 |
| ---------------- | --------------------------- |
| `uid`            | Identificador de usuario    |
| `mail`           | Dirección de correo         |
| `givenName`      | Nombre                      |
| `cn`             | Nombre completo             |
| `sn`             | Apellido                    |
| `employeeNumber` | Identificador institucional |
| `quota`          | Cuota de almacenamiento     |

### 3.3 Base de datos de Roundcube

Con el fin de identificar la información almacenada por el cliente web de correo, se realizó un relevamiento de la base de datos MySQL utilizada por Roundcube. Las consultas realizadas permitieron determinar la cantidad de usuarios registrados, contactos personales, grupos de contactos e identidades configuradas por los usuarios.

La base de datos de Roundcube contiene registros de usuarios que pueden diferir únicamente en el uso de mayúsculas y minúsculas en la dirección de correo electrónico. Por este motivo, para el proceso de migración resulta necesario **normalizar las direcciones convirtiéndolas a minúsculas y eliminar los registros duplicados**, considerando como clave la dirección de correo normalizada.

Por ejemplo, para detectar direcciones duplicadas:

```bash
tr '[:upper:]' '[:lower:]' < roundcube_users.txt | sort | uniq -d
```

#### Resumen de Roundcube

| Concepto                           |  Cantidad |
| ---------------------------------- | --------: |
| Usuarios registrados               |  **2147** |
| Usuarios únicos                    |  **1725** |
| Usuarios con contactos             |   **560** |
| Contactos personales               | **11504** |
| Grupos de contactos                |   **133** |
| Usuarios que utilizan grupos       |    **39** |
| Identidades de envío               |  **2157** |
| Usuarios con múltiples identidades |    **10** |
| Identidades con firma              |   **204** |
| Firmas HTML                        |   **118** |

Las tablas de Roundcube consideradas relevantes para el relevamiento fueron:

* `users`
* `contacts`
* `contactgroups`
* `identities`

#### Información relevante para la migración

Entre la información almacenada por Roundcube se identificaron principalmente los siguientes datos funcionales:

* **Contactos personales y grupos de contactos**, cuya preservación resulta prioritaria para evitar la pérdida de información utilizada diariamente por los usuarios.

* **Configuración de las identidades de envío**, almacenada en la tabla `identities`. Esta información incluye el nombre mostrado, dirección de correo, organización, dirección de respuesta (`Reply-To`), copia oculta predeterminada (BCC) y firmas de correo tanto en texto plano como en formato HTML.

  La mayoría de las identidades adicionales configuradas son válidas. No obstante, también se detectaron cuentas eliminadas (`del = 1`) y configuraciones anómalas asociadas a campañas de correo fraudulento. Estas situaciones fueron documentadas en el documento `auditoria_seguridad_cuentas.md`.

  El esquema de la tabla `identities` resultó compatible entre la versión 0.9.3 de Roundcube utilizada por Zentyal y la versión actual incluida en iRedMail, lo que indicó la factibilidad técnica de migrar dicha información entre ambas plataformas.

* **Preferencias del cliente web**, almacenadas en la tabla `users` mediante estructuras serializadas de PHP. Estas corresponden a configuraciones del cliente como tema visual, zona horaria, criterios de búsqueda y opciones de visualización de mensajes.

  Estas estructuras serializadas pueden no ser compatibles con la versión de Roundcube incluida en la nueva plataforma. Además, se observó que menos de la mitad de los usuarios cuentan con preferencias personalizadas, por lo que su migración no constituye una prioridad frente a los datos funcionales.

Se observó que únicamente **10 usuarios** habían configurado múltiples identidades de envío, mientras que **204 usuarios** contaban con firmas personalizadas, de las cuales **118** se encontraban almacenadas en formato HTML.

Durante el análisis también se identificó que la base de datos de Roundcube contenía **2147 registros de usuario**, que correspondían a **1725 direcciones de correo únicas** una vez normalizadas las diferencias de mayúsculas y minúsculas. Esto evidenció la existencia de múltiples registros asociados a una misma dirección de correo, generados durante los años de utilización del sistema.

Con el fin de evaluar el impacto de esta situación sobre la migración de contactos, se analizaron las libretas de direcciones almacenadas en cada registro de usuario. El relevamiento mostró que:

* **512 usuarios** tenían todos sus contactos concentrados en un único registro.
* **21 direcciones de correo** presentaban contactos distribuidos entre varias cuentas.
* **1192 usuarios** no almacenaban contactos personales.

Además de los contactos personales, Roundcube almacena grupos de contactos en la tabla `contactgroups`, utilizados para organizar las libretas de direcciones. Se identificaron **133 grupos pertenecientes a 39 usuarios**.

Debido a que esta información forma parte de la organización personal de los contactos, también fue considerada dentro de los datos a preservar durante la migración.

#### Otros hallazgos

| Hallazgo                                                    | Cantidad |
| ----------------------------------------------------------- | -------: |
| Usuarios con contactos repartidos entre múltiples registros |   **21** |
| Identidades activas con correo distinto al usuario          |    **5** |
| Direcciones duplicadas en LDAP                              |    **2** |
| Objetos `inetOrgPerson` sin atributo `mail`                 |    **1** |

### 3.4 Resumen del cruce LDAP - Roundcube

A partir del relevamiento de ambos sistemas se realizó un cruce de las cuentas presentes en LDAP y en la base de datos de Roundcube, utilizando la dirección de correo normalizada como criterio de comparación.

| Concepto                     | Cantidad |
| ---------------------------- | -------: |
| Usuarios únicos en Roundcube | **1725** |
| Usuarios únicos en LDAP      | **1143** |
| Usuarios presentes en ambos  | **1060** |
| Usuarios sólo en Roundcube   |  **665** |
| Usuarios sólo en LDAP        |   **83** |

El cruce permitió identificar **83 usuarios presentes en LDAP que no contaban con un registro correspondiente en Roundcube**. Esto puede corresponder a cuentas que nunca utilizaron el webmail, usuarios que accedieron al correo mediante otros clientes —como Outlook o Thunderbird—, cuentas utilizadas exclusivamente mediante IMAP u otras situaciones que deberán analizarse durante la migración.

Asimismo, los **2147 registros de usuario de Roundcube** se redujeron a **1725 direcciones únicas** luego de la normalización, evidenciando **422 registros adicionales asociados a direcciones ya existentes**. Esta situación debe resolverse durante la migración mediante la normalización de las cuentas y la consolidación de la información asociada, especialmente los contactos.

### 3.4.1 Inconsistencias detectadas en el directorio LDAP

Durante el análisis del directorio LDAP se detectaron inconsistencias relacionadas con direcciones de correo duplicadas y registros sin atributo `mail`.

El relevamiento inicial identificó:

* **1145 objetos `inetOrgPerson`**.
* **2 direcciones de correo duplicadas**:
* **1 objeto `inetOrgPerson` sin atributo `mail`**.

Las direcciones duplicadas corresponden a objetos `inetOrgPerson` distintos que utilizan la misma dirección de correo.
Comparten el campo mail pero sus cn son distintos, lo que podría generar conflictos. En particular, se identificaron registros cuyo atributo `cn` corresponde a:

```text
cn: probando
cn: Yeti
```

## 4. Evaluación y comparación de plataformas

A partir del relevamiento realizado y de las pruebas de concepto, se evaluaron **iRedMail** y **Mailcow** como alternativas para la nueva plataforma de correo electrónico.

Ambas soluciones permitieron satisfacer los requerimientos funcionales definidos para el proyecto y fueron utilizadas para validar la migración de usuarios, contactos y buzones, así como el funcionamiento de los servicios de correo y de la estrategia de migración progresiva de credenciales.

Las principales diferencias identificadas corresponden al modelo de arquitectura y administración de cada plataforma.

### 4.1 Comparación general

| Aspecto                 | iRedMail                                                   | Mailcow                                                |
| ----------------------- | ---------------------------------------------------------- | ------------------------------------------------------ |
| Arquitectura            | Componentes estándar sobre Linux                           | Plataforma integrada basada en Docker                  |
| Administración          | Administración de los componentes individuales             | Administración centralizada mediante interfaz web      |
| Usuarios                | OpenLDAP como repositorio principal                        | Base de datos propia, integración posible con LDAP externo para autenticación             |
| Automatización          | LDAP y scripts                                             | API REST y scripts      |
| Actualizaciones         | Mantenimiento de los componentes y del sistema operativo   | Procedimiento centralizado de actualización            |
| Backups                 | Respaldo de los distintos componentes y datos persistentes | Scripts y procedimientos específicos de la plataforma  |
| Observabilidad          | Logs y herramientas estándar de Linux                      | Interfaz web, estado de servicios y logs centralizados |
| Webmail                 | Roundcube                                                  | SOGo                                                   |
| Componentes principales | Postfix, Dovecot, OpenLDAP, Roundcube, etc.                | Postfix, Dovecot, SOGo y servicios integrados          |

### 4.2 Diferencias relevantes

La principal diferencia entre ambas alternativas se encuentra en el modelo de administración.

**iRedMail** utiliza componentes estándar del ecosistema Linux, cada uno con sus propios mecanismos de configuración y administración. Este modelo proporciona acceso directo a los servicios, archivos de configuración, bases de datos y directorios utilizados por la plataforma, ofreciendo un alto grado de control y flexibilidad.

**Mailcow** integra los distintos servicios mediante contenedores Docker y proporciona una interfaz centralizada para su administración. Esto simplifica las tareas operativas habituales y reduce la necesidad de administrar individualmente cada componente.

En cuanto a la gestión de identidades, existe una diferencia estructural entre ambas plataformas.

**iRedMail permite seleccionar OpenLDAP o una base de datos SQL como backend de las cuentas de correo.** En el caso de utilizar OpenLDAP, el directorio no se limita a proporcionar autenticación: también contiene la información asociada a las cuentas de correo y distintos atributos utilizados por los componentes de la plataforma para determinar servicios habilitados, estado de la cuenta, alias, transporte y otras características de la operación del servicio. De esta forma, el directorio puede constituir el repositorio central de las cuentas de correo y de sus atributos administrativos.

**Mailcow utiliza su propia base de datos como repositorio de la configuración y administración de las cuentas de correo.** La plataforma permite incorporar LDAP como proveedor externo de identidad para la autenticación y asociar las cuentas de Mailcow con los usuarios del directorio. También dispone de mecanismos de importación y sincronización periódica de usuarios y atributos desde LDAP.

Esta diferencia implica que **iRedMail puede mantener el directorio como fuente principal de las cuentas de correo**, mientras que en Mailcow debe gestionarse la relación entre la información existente en LDAP y los objetos administrativos correspondientes en Mailcow introduciendo una dependencia entre ambos repositorios necesitando definir la fuente de cada dato y cómo se propagan las altas, bajas y modificaciones.

### 4.3 Automatización e integración

Mailcow dispone de una **API REST** que permite automatizar las principales operaciones administrativas de la plataforma, facilitando su integración con aplicaciones externas.

En iRedMail no existe una API equivalente que centralice estas operaciones. Sin embargo, las mismas tareas pueden automatizarse mediante LDAP, scripts y las herramientas propias de los componentes que conforman la plataforma.

### 4.4 Actualizaciones y mantenimiento

Las dos plataformas cuentan con procedimientos definidos para actualizar sus componentes, aunque el modelo operativo es diferente.

En **iRedMail**, las actualizaciones se realizan siguiendo procedimientos específicos para cada versión. La documentación establece una secuencia de actualización entre releases y, en determinados casos, requiere actualizar componentes o archivos de configuración individualmente. Este modelo ofrece mayor control sobre los componentes, pero requiere una intervención más cercana a la administración tradicional de servidores Linux.

En **Mailcow**, la actualización de la plataforma se encuentra más centralizada. El proyecto proporciona el script `update.sh`, que gestiona la actualización del conjunto de servicios y sus imágenes Docker. También permite comprobar cambios antes de actualizar y contempla mecanismos para resolver o revertir determinadas modificaciones.

En consecuencia, **Mailcow presenta una ventaja operativa en la actualización de la plataforma**, mientras que iRedMail proporciona mayor control individual sobre los componentes.

### 4.5 Backups y recuperación

En **iRedMail**, la estrategia de backup debe contemplar los distintos componentes según el backend y la configuración utilizada. En el escenario evaluado con LDAP, esto incluye principalmente:

* directorio LDAP;
* buzones y Maildir;
* bases de datos utilizadas por otros componentes;
* configuraciones de Postfix y Dovecot;
* configuración de Roundcube;
* certificados y claves;
* demás archivos necesarios para reconstruir la plataforma.

El modelo distribuido permite definir políticas de respaldo independientes, pero requiere identificar y mantener correctamente todos los elementos involucrados.

**Mailcow** dispone de un script específico para backup y restore que permite respaldar los principales componentes de datos de la plataforma, incluyendo buzones, bases de datos y otros datos persistentes. El procedimiento puede automatizarse mediante `cron` y contempla también la restauración de los datos respaldados.

En este aspecto, **Mailcow presenta una ventaja operativa**, principalmente por la integración del procedimiento de respaldo y recuperación. No obstante, en ambas plataformas será necesario definir en producción la política de retención, ubicación de las copias, protección frente a fallas del almacenamiento y pruebas periódicas de restauración.

### 4.6 Observabilidad y operación

En **iRedMail**, el diagnóstico se realiza principalmente mediante las herramientas estándar de Linux y los mecanismos de logging de cada componente. Esto permite acceder directamente a los registros de Postfix, Dovecot, OpenLDAP y demás servicios.

En **Mailcow**, los servicios se ejecutan en contenedores y sus registros pueden consultarse de forma centralizada mediante Docker Compose. La plataforma también proporciona información operativa desde su interfaz web.

El modelo de Mailcow simplifica determinadas tareas de consulta y operación cotidiana, mientras que el modelo de iRedMail proporciona acceso más directo a los componentes individuales.

En ambos casos se recomienda complementar las herramientas propias de la plataforma con un sistema institucional de monitoreo y gestión de logs, en lugar de depender exclusivamente de la interfaz de administración.

### 4.7 Aspectos sin diferencias significativas

Durante las pruebas no se identificaron diferencias relevantes en las capacidades básicas del servicio de correo.

Ambas alternativas permiten implementar:

* transporte de correo mediante SMTP;
* acceso mediante IMAP y POP3;
* autenticación de usuarios;
* filtrado antispam y antivirus;
* SPF;
* DKIM;
* DMARC.

### 4.8 Cliente web

Una diferencia relevante desde el punto de vista del usuario final es el cliente web.

La plataforma actual utiliza **Roundcube**, mientras que Mailcow incorpora **SOGo**. El cambio implica una modificación de la interfaz y de la experiencia de uso, además de incorporar funcionalidades adicionales de colaboración que no forman parte de los requerimientos actuales del organismo.

Por este motivo, en caso de seleccionarse Mailcow, se recomienda realizar una **prueba piloto con usuarios representativos** antes de la migración masiva, con el objetivo de validar la experiencia de uso y las funcionalidades actualmente utilizadas.

### 4.9 Conclusión de la evaluación

Las pruebas realizadas permitieron determinar que **tanto iRedMail como Mailcow son técnicamente viables** para la implementación del nuevo servicio de correo y que ambas pueden cubrir los requerimientos funcionales identificados.

La evaluación no se limitó a las características documentadas de cada plataforma, sino que incluyó pruebas de creación y administración de cuentas, integración con LDAP, migración de información de Roundcube y buzones Maildir, administración de identidades y firmas, automatización de tareas y funcionamiento de los servicios SMTP, IMAP, POP3 y webmail. También se validaron mecanismos para la migración progresiva de credenciales.

Las diferencias se encuentran principalmente en el modelo de operación. **iRedMail** ofrece una arquitectura basada en componentes estándar, mayor control directo sobre los servicios y la posibilidad de utilizar OpenLDAP como repositorio principal de las cuentas de correo, manteniendo además Roundcube como cliente web. **Mailcow** concentra la administración de los servicios en una plataforma integrada, incorpora una API REST y procedimientos más centralizados para determinadas tareas operativas, requiere Docker y utiliza su propio modelo de administración de cuentas, además de reemplazar Roundcube por SOGo.

Respecto de la infraestructura, **Mailcow presenta un requerimiento de recursos base más elevado y explícito**, debido a la cantidad de servicios integrados en su arquitectura. Su documentación establece un mínimo de 6 GiB de RAM más 1 GiB de swap, sin considerar el almacenamiento de los buzones. El dimensionamiento definitivo debe realizarse de acuerdo con la carga y las funcionalidades habilitadas.

En consecuencia, las capacidades básicas de correo son similares, pero las plataformas se diferencian en el **modelo de operación, integración con el directorio institucional, mantenimiento, requerimientos de infraestructura y cliente web**. La selección deberá priorizar el modelo que resulte más adecuado para las capacidades operativas y necesidades de integración del organismo.
