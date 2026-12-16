# Requirements — Feature #2 `clasificador-portable`

> El formato de respuesta del clasificador es configurable por entorno, con `json_schema`
> por defecto, para que el adaptador hable con OpenAI y con LM Studio sin cambiar el puerto.
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## R1
El sistema DEBE leer el formato de respuesta del clasificador de la variable de entorno
`LLM_RESPONSE_FORMAT`.

## R2
MIENTRAS `LLM_RESPONSE_FORMAT` no esté definida, el sistema DEBE usar `json_schema` como
formato de respuesta del clasificador.

## R3
DONDE `LLM_RESPONSE_FORMAT` valga `json_schema`, el sistema DEBE incluir en el payload de la
petición un `response_format` de tipo `json_schema` con el esquema de tareas: `titulo`,
`perfil` con `hard`, `medium` y `soft`, `criticidad` y `confianza`.

## R4
DONDE `LLM_RESPONSE_FORMAT` valga `json_schema`, el sistema NO DEBE incluir en el payload
ningún `response_format` de tipo `json_object`.

## R5
DONDE `LLM_RESPONSE_FORMAT` valga `json_object`, el sistema DEBE incluir en el payload un
`response_format` de tipo `json_object`.

## R6
DONDE `LLM_RESPONSE_FORMAT` valga `json_object`, el sistema NO DEBE incluir en el payload
ningún esquema (`json_schema`).

## R7
MIENTRAS `LLM_RESPONSE_FORMAT` valga `text` o `none`, el sistema NO DEBE incluir el campo
`response_format` en el payload.

## R8
SI `LLM_RESPONSE_FORMAT` toma un valor distinto de `json_schema`, `json_object`, `text` o
`none` ENTONCES el sistema DEBE fallar al construir el adaptador con un mensaje que nombre
el valor rechazado y los cuatro valores admitidos.

## R9
SI `LLM_RESPONSE_FORMAT` toma un valor no admitido ENTONCES el sistema NO DEBE realizar
ninguna petición HTTP al modelo.

## R10
El sistema DEBE aceptar como respuesta del modelo JSON envuelto en vallas markdown en los
cuatro formatos de respuesta.

## R11
El sistema DEBE aceptar como respuesta del modelo JSON sin vallas markdown en los cuatro
formatos de respuesta.

## R12
SI el servidor del modelo responde con un código de error HTTP ENTONCES el sistema DEBE
lanzar `ClassifierUnavailableError`.

## R13
SI el servidor del modelo responde con un código de error HTTP ENTONCES el sistema NO DEBE
devolver ninguna tarea clasificada.

## R14
El sistema DEBE exponer el clasificador a través del puerto `TaskClassifier` sin cambiar su
firma `classify(text) -> list[ClassifiedTask]` ni su contrato de errores.

## R15
El sistema DEBE mantener sin cambios el contrato HTTP de `POST /api/v1/tasks`,
`GET /api/v1/tasks`, `GET /api/v1/tasks/{task_id}`, `POST /api/v1/teams/compose`,
`POST /api/v1/agents` y `GET /api/v1/agents`.

## R16
CUANDO el clasificador lance `ClassifierUnavailableError`, el sistema DEBE responder `502`
en `POST /api/v1/tasks`.

## R17
El sistema DEBE declarar `LLM_RESPONSE_FORMAT=json_schema` en `.env.example`.

## R18
CUANDO `LLM_API_KEY` esté vacía, el sistema NO DEBE enviar la cabecera `Authorization`; CUANDO
tenga valor, DEBE enviar `Authorization: Bearer <LLM_API_KEY>`.
