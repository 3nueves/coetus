# Requirements — Feature #13 `modo-global`

> El **modo global** del reparto: en vez de componer el equipo de **una** tarea (`POST
> /api/v1/teams/compose`, el modo local), repartir de una sola vez **todas las tareas que no tienen
> equipo**, reservando agentes por el camino.
>
> Decisiones ya cerradas en `docs/proyecto-coetus.md` §6.4 («Dos modos, un motor»: *el global es el
> local en bucle*; orden del reparto: criticidad → dependencias → lo más restringido primero) y §6.5
> («Exclusiva o clonar»: *exclusiva por defecto; clonar solo si la tarea es `must` y no hay nadie
> libre*; y la nota conceptual: **los agentes no escasean**, el límite no es la disponibilidad, es el
> **dinero**).
>
> **Fuera de alcance:** cambiar el modo local (`POST /api/v1/teams/compose`), reimplementar la afinidad
> o la cobertura, tocar las funciones puras de composición, añadir dependencias al modelo de `tasks`,
> repartir tareas que ya tienen equipo, y cualquier forma de diálogo entre agentes.
>
> **Nota de alcance sobre las dependencias:** `docs/proyecto-coetus.md` §5.3 dice que el clasificador
> devuelve `depende_de` por tarea, pero el modelo de `tasks` **no tiene hoy ese campo** (ni columna, ni
> entidad, ni clasificador). Esta feature **no lo añade** (el módulo `tasks` está fuera de su alcance):
> el reparto global ordena por las dependencias **que el backlog declare** y, mientras nadie las
> declare, el segundo criterio del orden es un no-op y el orden sigue siendo determinista (R12, R17).
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## El disparador y el resultado

## R1
CUANDO el cliente envía `POST /api/v1/teams/assign`, el sistema DEBE repartir en una sola operación
todas las tareas del backlog que no tienen equipo y devolver 200 con el resultado por tarea.

## R2
MIENTRAS una tarea ya tenga un equipo compuesto, el sistema NO DEBE incluirla en el reparto global.

## R3
El sistema DEBE leer el backlog, el catálogo de agentes y el registro de clones a través de puertos
locales del módulo `teams` (`application/interfaces/`), sin importar la infraestructura de otro módulo.

## R4
CUANDO el backlog no tenga ninguna tarea sin equipo, el sistema DEBE devolver 200 con un reparto
vacío.

## R5
CUANDO una tarea del backlog se coloque, el sistema DEBE devolver su equipo con sus miembros, la
puntuación del equipo y el porqué de la composición.

## R6
SI una tarea del backlog no se puede colocar ENTONCES el sistema DEBE devolver esa tarea con el motivo
por el que no se pudo.

## R7
SI una tarea del backlog no se puede colocar ENTONCES el sistema DEBE seguir repartiendo las demás
tareas del backlog.

## R8
El sistema DEBE devolver las tareas del reparto en el orden en que se repartieron.

## R9
CUANDO el reparto global componga el equipo de una tarea, el sistema DEBE guardar ese equipo asociado
a su tarea.

## R10
CUANDO el reparto global componga el equipo de una tarea, el sistema DEBE publicar el evento
`TeamComposed` de esa tarea.

## El orden del reparto

## R11
El sistema DEBE repartir antes las tareas de criticidad `must`, después las `should` y por último las
`could`.

## R12
CUANDO una tarea del backlog declare depender de otra tarea del backlog, el sistema DEBE repartir antes
la tarea de la que depende.

## R13
CUANDO dos tareas del backlog estén listas para repartirse, el sistema DEBE repartir antes la tarea con
menos candidatos.

## R14
CUANDO dos tareas del backlog empaten en criticidad, dependencias y número de candidatos, el sistema
DEBE desempatar por el identificador de la tarea.

## R15
El sistema DEBE contar los candidatos de una tarea con las funciones puras de afinidad y cobertura del
módulo `teams`.

## R16
SI el backlog declara un ciclo de dependencias ENTONCES el sistema DEBE repartir igualmente todas las
tareas, manteniendo un orden determinista.

## R17
El sistema DEBE calcular el orden del reparto una sola vez, antes de asignar ningún agente, de modo
que el orden no dependa de las reservas que vayan ocurriendo.

## La exclusiva

## R18
MIENTRAS un agente esté asignado a una tarea del reparto, el sistema NO DEBE asignarlo a ninguna otra
tarea del mismo reparto.

## R19
El sistema NO DEBE proponer como candidato de una tarea un agente que ya esté asignado en el mismo
reparto.

## El clonado

## R20
CUANDO una tarea sea `must` y ningún agente libre cubra su nivel `hard`, el sistema DEBE clonar el
perfil del mejor agente del catálogo que cubra ese nivel `hard`.

## R21
SI la tarea no es `must` ENTONCES el sistema NO DEBE clonar ningún agente.

## R22
SI ningún agente del catálogo cubre el nivel `hard` de una tarea ENTONCES el sistema DEBE devolver esa
tarea con su motivo.

## R23
SI ningún agente del catálogo cubre el nivel `hard` de una tarea ENTONCES el sistema NO DEBE clonar
ningún agente para esa tarea.

## R24
CUANDO el sistema clone un agente, el sistema DEBE registrar el clon en el catálogo de agentes con un
identificador propio y un nombre que lo identifique como clon.

## R25
CUANDO el sistema clone un agente, el sistema DEBE devolver en el resultado de esa tarea que se clonó,
qué agente se clonó y el identificador del clon.

## R26
CUANDO el sistema clone un agente para una tarea, el sistema DEBE tratar el clon como un agente
distinto del original a efectos de la exclusiva.

## R27
El sistema DEBE clonar como mucho un agente por tarea.

## R28
CUANDO el sistema clone el mismo perfil más de una vez en un mismo reparto, el sistema DEBE dar a cada
clon un nombre distinto.

## La composición no se reimplementa

## R29
CUANDO el reparto global elija el equipo de una tarea, el sistema DEBE usar la función pura de
composición local (`teams/domain/services/composition.py`).

## R30
El sistema NO DEBE reimplementar el cálculo de afinidad ni el de cobertura en el reparto global.

## R31
El sistema NO DEBE modificar las funciones puras de afinidad ni de composición: el modo local
(`POST /api/v1/teams/compose`) sigue componiendo y puntuando igual.

## Alcance, pureza y contrato

## R32
MIENTRAS el reparto global se ejecute, el sistema NO DEBE hacer llamadas de red ni lanzar procesos: ni
`domain/` ni `application/` del módulo `teams` importan `httpx` ni `subprocess`.

## R33
El sistema NO DEBE requerir una migración de base de datos para el reparto global.

## R34
El sistema NO DEBE cambiar ninguna operación HTTP existente: el reparto global añade la operación
`POST /api/v1/teams/assign` y no toca ninguna otra.

## R35
CUANDO se exporte el esquema OpenAPI de la aplicación, el sistema DEBE producir un `openapi.yaml` que
incluya la operación nueva y que sea idempotente (exportarlo otra vez no cambia el fichero).
