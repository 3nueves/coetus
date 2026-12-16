# Requirements — Feature #12 `auth-api`

> La API **no tiene autenticación**: cualquiera que llegue al puerto (hoy `localhost:8089`, mañana
> donde sea) puede crear contratos, lanzar ejecuciones que **escriben ficheros en el disco del
> usuario** y que **gastan dinero en OpenRouter**. No hay nada entre el puerto y el `POST`.
>
> **Qué debe quedar verdadero:** que los endpoints que **mutan** exijan una **clave de API
> configurable** (`API_KEY`), y que las **lecturas** puedan seguir abiertas para el uso local.
>
> La decisión de diseño que sostiene todo lo demás: **con `API_KEY` sin configurar, la API funciona
> exactamente como hoy**. Es lo que permite añadir la comprobación sin romper el uso local ni los
> tests que ya existen. La clave vacía es un modo, no un error de configuración.
>
> **Fuera de alcance:** usuarios, sesiones, tokens, roles y permisos; autenticación de las lecturas
> (`GET`); cifrado en tránsito; límites de tasa; el gasto por petición (eso es la #10); el tablero
> (#16). **No hay migración**: no se persiste nada nuevo.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## La clave de API y su ajuste

## R1
El sistema DEBE leer del entorno la clave de API de la variable `API_KEY`.

## R2
El valor por defecto de `API_KEY` DEBE ser la cadena vacía.

## R3
MIENTRAS `API_KEY` no esté configurada (vacía o con solo espacios), el sistema DEBE servir todas las
peticiones como hoy, sin exigir ninguna cabecera.

## R4
MIENTRAS `API_KEY` esté configurada con al menos un carácter que no sea espacio, el sistema DEBE
exigir la cabecera `X-API-Key` en los endpoints que mutan.

## R5
El sistema DEBE documentar `API_KEY` en `.env.example`, con su valor por defecto y el porqué (sin
clave, cualquiera que llegue al puerto puede crear contratos, escribir en el disco y gastar dinero en
el modelo).

## Qué endpoints la exigen

## R6
El sistema DEBE exigir la cabecera `X-API-Key` en todos los endpoints `POST` cuyo camino empiece por
`/api/v1/`.

## R7
El sistema NO DEBE exigir la cabecera `X-API-Key` en ningún endpoint `GET`.

## R8
El sistema NO DEBE exigir la cabecera `X-API-Key` en `/healthz` ni en `/`.

## La respuesta cuando falta o no cuadra

## R9
SI una petición a un endpoint que muta no lleva la cabecera `X-API-Key` ENTONCES el sistema DEBE
responder `401`.

## R10
SI la cabecera `X-API-Key` de una petición a un endpoint que muta no coincide con la clave
configurada ENTONCES el sistema DEBE responder `401`.

## R11
El sistema DEBE devolver el mismo cuerpo de error para la cabecera ausente y para la incorrecta, y su
mensaje DEBE nombrar la cabecera `X-API-Key`.

## R12
SI una petición a un endpoint que muta no está autorizada ENTONCES el sistema NO DEBE ejecutar el caso
de uso de ese endpoint.

## Cómo se compara la clave

## R13
El sistema DEBE comparar la clave recibida con la configurada en tiempo constante, con
`secrets.compare_digest`.

## R14
El sistema DEBE comparar las dos claves como bytes UTF-8, de modo que una clave con caracteres no
ASCII no provoque un error de servidor.

## Dónde vive la comprobación

## R15
La comprobación de la clave DEBE vivir en la capa de presentación, como una dependencia de FastAPI.

## R16
Ningún fichero de las capas `domain/` ni `application/` de ningún módulo DEBE nombrar la clave de API
ni la cabecera `X-API-Key`.

## Contrato, migración y verificación

## R17
El contrato HTTP NO DEBE cambiar para quien envía la cabecera: ninguna ruta, ningún método, ningún
campo ni ningún código de éxito de los endpoints existentes cambia.

## R18
CUANDO la cabecera `X-API-Key` quede documentada en el esquema OpenAPI de las operaciones que mutan,
`openapi.yaml` DEBE regenerarse y quedar idempotente (una segunda generación seguida no cambia el
fichero).

## R19
El sistema NO DEBE añadir ninguna migración de base de datos, y `alembic check` DEBE salir 0.

## R20
El sistema DEBE verificar con tests los tres casos: sin clave configurada todo funciona como hoy, con
clave configurada y sin cabecera responde `401`, y con la clave correcta funciona como antes.

## R21
El sistema DEBE verificar con tests que las lecturas (`GET`), `/healthz` y `/` siguen abiertas con
clave configurada.

## R22
Los tests existentes NO DEBEN romperse: la suite DEBE correr con la API sin clave configurada por
defecto.
