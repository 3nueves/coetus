# Requirements — Feature #3 `afinidad`

> Dos correcciones en la puntuación del equipo. **(1)** El grafo de relaciones entre
> arquetipos vuelve a ser el de **eklegein** (8 pares), como decía `specs/arranque/design.md`
> y `docs/proyecto-coetus.md` §6.2. **(2)** La cobertura de cada nivel la aporta el
> **miembro asignado a ese nivel**, no el máximo de todos los miembros elegidos.
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## R1
El sistema DEBE definir el grafo `ARCHETYPE_RELATIONS` con exactamente los ocho pares de
eklegein en ambos sentidos: `creative`–`planner`, `creative`–`astronaut`,
`symbolist`–`revolutionary`, `symbolist`–`planner`, `astronaut`–`philosopher`,
`revolutionary`–`dreambuilder`, `dreambuilder`–`futurist` y `philosopher`–`futurist`
(16 aristas dirigidas, dos por cada uno de los ocho arquetipos).

## R2
CUANDO dos arquetipos formen uno de los ocho pares del grafo, el sistema DEBE reconocer
la afinidad en los dos órdenes del par.

## R3
CUANDO dos arquetipos distintos no formen ninguno de los ocho pares del grafo, el sistema
DEBE reconocer que no hay afinidad entre ellos (p. ej. `astronaut`–`planner` y
`creative`–`dreambuilder`).

## R4
CUANDO los dos arquetipos comparados sean el mismo, el sistema DEBE reconocer que no hay
afinidad entre ellos, porque la coincidencia exacta se puntúa aparte.

## R5
CUANDO el arquetipo de un agente no sea el requerido pero esté relacionado con él según el
grafo de eklegein, el sistema DEBE puntuar la cobertura de ese nivel como el peso del
nivel multiplicado por `0.5`, es decir, estrictamente mayor que `0.0` y estrictamente
menor que `1.0`.

## R6
CUANDO el sistema puntúe un equipo, el sistema DEBE calcular la cobertura de cada nivel
requerido con el perfil del miembro asignado a ese nivel, y no con el máximo de los
miembros elegidos.

## R7
SI un miembro del equipo cubre más de un nivel requerido ENTONCES el sistema NO DEBE
contar su cobertura en ningún nivel distinto del que tiene asignado.

## R8
MIENTRAS ningún miembro esté asignado a un nivel requerido, el sistema DEBE puntuar la
cobertura de ese nivel como `0.0`.

## R9
El sistema DEBE calcular la cobertura del equipo como la media de las coberturas de los
tres niveles requeridos.

## R10
CUANDO el equipo tenga menos de dos miembros, el sistema DEBE puntuar la convivencia como
`0.0`.

## R11
SI se intenta puntuar un equipo sin ningún miembro ENTONCES el sistema DEBE lanzar
`ValidationError`.

## R12
El sistema DEBE puntuar el equipo con una función pura de dominio que reciba la asignación
nivel → perfil de cada miembro, sin base de datos, sin red y sin logger.

## R13
SI la asignación de miembros incluye un nivel distinto de `hard`, `medium` o `soft`
ENTONCES el sistema DEBE lanzar `ValidationError`.

## R14
CUANDO el sistema componga un equipo, la cobertura de cada nivel del titular DEBE ser el
mismo número que la puntuación del miembro asignado a ese nivel en la línea de la
explicación.

## R15
El sistema NO DEBE cambiar el contrato HTTP de `POST /api/v1/teams/compose`: mismos campos
de respuesta (`team_id`, `task_id`, `members`, `score`, `candidates`, `explanation`),
mismos campos dentro de `score` y mismo código `200`.

## R16
CUANDO ningún agente del catálogo tenga el arquetipo exacto de un nivel, el sistema DEBE
asignar a ese nivel un agente cuyo arquetipo esté relacionado con el arquetipo requerido
según el grafo de eklegein, con la cobertura descontada de R5.

## R17
El sistema NO DEBE asignar el mismo agente a dos niveles de la misma tarea.

## R18
El sistema DEBE mantener la firma `compose_team(required, candidates)` y su pureza (sin
base de datos, sin red y sin logger).

## R19
CUANDO se ejecute la suite de tests, el sistema DEBE mantener en verde los tests de dominio
de `teams` (`tests/teams/test_domain/`), incluidos los que esta corrección actualiza.
