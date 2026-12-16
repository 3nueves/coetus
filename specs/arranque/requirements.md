# Requirements — Feature #1 `arranque`

> De una frase a un equipo compuesto. Notación **EARS**.
> Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## R1
CUANDO el usuario envía `POST /api/v1/tasks` con un texto no vacío, el sistema DEBE
crear una o más tareas y devolver `201` con el identificador, el perfil requerido
y la criticidad de cada una.

## R2
CUANDO el usuario envía `POST /api/v1/tasks`, el sistema DEBE obtener el perfil de
cada tarea a través del puerto `TaskClassifier`.

## R3
SI el texto de la tarea está vacío o solo contiene espacios ENTONCES el sistema DEBE
devolver `422` sin crear ninguna tarea.

## R4
CUANDO el clasificador devuelva una confianza menor que el umbral configurado, el
sistema DEBE marcar la tarea como pendiente de revisión y crearla igualmente.

## R5
SI el perfil o la criticidad traen valores fuera del catálogo —arquetipo distinto de
los ocho, nivel distinto de `hard`/`medium`/`soft`, o criticidad distinta de
`must`/`should`/`could`— ENTONCES el sistema DEBE devolver `422`.

## R6
CUANDO el usuario envía `GET /api/v1/tasks`, el sistema DEBE devolver la lista de
tareas ordenada por fecha de creación descendente.

## R7
CUANDO el usuario envía `GET /api/v1/tasks/{task_id}` con un identificador existente,
el sistema DEBE devolver la tarea con su perfil y su criticidad.

## R8
SI el identificador de la tarea no existe ENTONCES el sistema DEBE devolver `404`.

## R9
CUANDO el usuario envía `POST /api/v1/agents` con un perfil válido, el sistema DEBE
registrar el agente y devolver `201`.

## R10
CUANDO el usuario envía `GET /api/v1/agents`, el sistema DEBE devolver el catálogo de
agentes con el perfil de cada uno.

## R11
CUANDO el usuario envía `POST /api/v1/teams/compose` con un `task_id` existente, el
sistema DEBE devolver el equipo compuesto, su puntuación y la explicación del porqué.

## R12
El sistema DEBE calcular la afinidad entre dos perfiles como función pura de dominio,
sin acceso a base de datos ni a red.

## R13
CUANDO el arquetipo de un agente coincida exactamente con el arquetipo requerido en el
mismo nivel, el sistema DEBE puntuar esa cobertura como `1.0`.

## R14
CUANDO el arquetipo de un agente no coincida con el requerido pero esté relacionado con
él, el sistema DEBE puntuar esa cobertura con un peso estrictamente menor que `1.0` y
mayor que `0.0`.

## R15
El sistema DEBE puntuar el equipo combinando la cobertura de los tres niveles requeridos
y la convivencia media entre los miembros elegidos.

## R16
El sistema DEBE seleccionar el equipo con un algoritmo greedy y devolver la puntuación
de cada candidato evaluado.

## R17
El sistema NO DEBE asignar el mismo agente a dos unidades de la misma tarea.

## R18
SI ningún agente del catálogo cubre el nivel `hard` de la tarea ENTONCES el sistema DEBE
devolver `409` indicando el arquetipo que falta.

## R19
El sistema DEBE construir la explicación del equipo con una plantilla a partir de los
números del score, sin llamar a ningún modelo.
