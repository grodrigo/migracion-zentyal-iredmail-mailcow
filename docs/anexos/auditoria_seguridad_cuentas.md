# Anexo — Auditoría de seguridad de las cuentas

Durante el relevamiento de la base de datos de Roundcube se analizaron las identidades de envío configuradas por los usuarios. Además de su utilidad para la migración, este análisis permitió detectar configuraciones anómalas que podrían indicar cuentas comprometidas o mal configuradas.

Este anexo documenta las consultas utilizadas, los hallazgos observados y las recomendaciones derivadas.

## 1. Identidades con más de un correo

La siguiente consulta permite distinguir si un usuario tiene varias identidades asociadas a una misma dirección o a direcciones distintas:

```sql
SELECT
    user_id,
    COUNT(DISTINCT email) AS mails,
    COUNT(*) AS identidades
FROM identities
WHERE del = 0
GROUP BY user_id
HAVING COUNT(*) > 1;
```

- Si `mails = 1`, se trata de varias identidades para la misma dirección de correo.
- Si `mails > 1`, el usuario utiliza efectivamente más de un remitente.

Resultado observado:

| user_id | mails | identidades |
|---:|---:|---:|
| 151 | 1 | 2 |
| 163 | 1 | 2 |
| 167 | 2 | 2 |
| 415 | 2 | 2 |
| 426 | 1 | 2 |
| 473 | 1 | 2 |
| 692 | 1 | 2 |
| 831 | 2 | 2 |
| 1449 | 1 | 2 |
| 2002 | 2 | 2 |

Al revisar el detalle de estas identidades se encontraron configuraciones inconsistentes con el uso esperado de una cuenta institucional, como por ejemplo:

```text
usuario.a@example.org | 0 | usuario.b@example.org | Toyota Corporation | Toyota Corporation
```

## 2. Identidades con remitente distinto de la cuenta

Esta consulta es la más relevante del análisis, ya que muestra todas las identidades cuyo remitente no coincide con la cuenta del usuario:

```sql
SELECT
    u.username,
    i.email,
    i.standard
FROM identities i
JOIN users u USING(user_id)
WHERE LOWER(i.email) <> LOWER(u.username);
```

## 3. Identidades con direcciones fuera del dominio

```sql
SELECT
    u.username,
    i.email,
    i.name
FROM identities i
JOIN users u USING(user_id)
WHERE i.email NOT LIKE '%@example.org';
```

Las identidades que utilizan proveedores externos (Gmail, Outlook, Yahoo, etc.) deben revisarse individualmente.

## 4. Identidades con Reply-To configurado

```sql
SELECT
    u.username,
    i.email,
    i.`reply-to`
FROM identities i
JOIN users u USING(user_id)
WHERE i.`reply-to` <> '';
```

Un `Reply-To` distinto del correo institucional puede ser legítimo, pero también es un mecanismo habitual en campañas de fraude, ya que desvía las respuestas hacia otra cuenta.

## 5. Identidades con BCC automático

```sql
SELECT
    u.username,
    i.email,
    i.bcc
FROM identities i
JOIN users u USING(user_id)
WHERE i.bcc <> '';
```

El BCC automático es una funcionalidad válida, pero también puede utilizarse para copiar en forma silenciosa todos los mensajes enviados a una cuenta externa. Se recomienda verificar cada caso.

## 6. Hallazgos

Las consultas anteriores revelaron identidades con configuraciones anómalas, entre ellas:

- nombres mostrados correspondientes a empresas, bancos u organismos sin relación con el usuario (por ejemplo `Toyota Corporation`, `IMF`, `HERITAGE SYNERGY BANK`, `ZHEN HUN STEEL`, `Tatts Lotto`);
- direcciones de proveedores externos (Gmail, Outlook, AOL, Foxmail, QQ, Yandex, entre otros);
- `Reply-To` apuntando a cuentas personales ajenas al usuario;
- BCC automáticos dirigidos a cuentas personales externas.

Estos hallazgos no permiten afirmar por sí solos la existencia de un incidente, pero son compatibles con cuentas que en algún momento fueron comprometidas o configuradas indebidamente. El patrón coincide con campañas de *Business Email Compromise* (BEC), en las que el atacante modifica:

- el nombre mostrado;
- el `Reply-To`;
- el BCC automático;
- las identidades de envío;

de modo que las respuestas y copias de los mensajes terminen llegando a una cuenta bajo su control.

## 7. Recomendaciones

Si bien el alcance del proyecto fue la migración y no una auditoría de seguridad, se recomienda:

- revisar con los responsables de cada cuenta las identidades señaladas por las consultas anteriores, priorizando aquellas que presentan varios indicadores simultáneamente;
- eliminar las identidades, `Reply-To` y BCC que no sean reconocidos por el usuario;
- forzar el cambio de contraseña de las cuentas afectadas;
- no trasladar a la nueva plataforma configuraciones de identidades sin validar.

Las consultas detalladas se encuentran en [`codigos_utiles.md`](codigos_utiles.md), sección **"4. Auditoría de identidades"**.
