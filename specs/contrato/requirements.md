# Requirements — Feature #4 `contrato`

> El **contrato**: el orquestador reparte el trabajo en **unidades** y crea, programáticamente,
> un contrato con unidades, artefactos, dependencias, criterios e interfaces. El **registro**
> aplica la **propiedad** del artefacto (`libre → reservado → entregado`) y **rechaza** escribir
> fuera de tus artefactos. **Un solo escritor** (el orquestador) y muchos lectores.
>
> Decisiones ya cerradas en `docs/proyecto-coetus.md` §7 («El contrato: cómo no se pisan»),
> §4.2–4.3 (el reparto y el orden de dependencias) y el apartado `execution` de
> `docs/architecture.md` (módulo, capas, CQRS, puertos, eventos y vocabulario compartido).
>
> **Fuera de alcance:** la ejecución (runner, llamadas al modelo, criterios lanzados, rectificación).
> Eso es la feature #5 (`ejecucion`). Aquí solo el contrato, el registro y la propiedad.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## R1
CUANDO el orquestador envía `POST /api/v1/contracts` con un cuerpo válido (tarea, unidades e
interfaces), el sistema DEBE crear el contrato y devolver `201` con su identificador, su tarea,
su equipo, sus unidades (cada una con sus artefactos, sus dependencias y su criterio) y sus
interfaces.

## R2
CUANDO el sistema cree un contrato para una tarea, el sistema DEBE tomar el equipo compuesto de
esa tarea y DEBE registrar en el contrato su identificador de equipo y la lista de sus miembros.

## R3
SI el agente declarado en una unidad no pertenece al equipo de la tarea ENTONCES el sistema DEBE
rechazar la creación del contrato con `422`.

## R4
El sistema DEBE asignar cada artefacto del contrato a exactamente una unidad.

## R5
SI un mismo artefacto aparece en más de una unidad del contrato ENTONCES el sistema DEBE rechazar
la creación del contrato con `422`, indicando el artefacto con más de un dueño.

## R6
CUANDO el sistema cree un contrato, el sistema DEBE registrar el estado inicial de cada artefacto
como `libre` y el de cada unidad como `pendiente`.

## R7
SI la tarea indicada no existe ENTONCES el sistema DEBE devolver `404`.

## R8
SI la tarea indicada no tiene ningún equipo compuesto ENTONCES el sistema DEBE devolver `409`.

## R9
SI una unidad depende de un identificador que no está en el contrato o de sí misma ENTONCES el
sistema DEBE rechazar la creación del contrato con `422`.

## R10
SI las dependencias declaradas en el contrato forman un ciclo ENTONCES el sistema DEBE rechazar la
creación del contrato con `422`.

## R11
SI una interfaz del contrato referencia una unidad que no está en el contrato, o declara el mismo
identificador como `produces` y como `consumes` ENTONCES el sistema DEBE rechazar la creación del
contrato con `422`.

## R12
SI el criterio de una unidad está vacío ENTONCES el sistema DEBE rechazar la creación del contrato
con `422`.

## R13
CUANDO el orquestador pida reservar un artefacto en nombre de la unidad que lo posee, el sistema
DEBE cambiar el estado de ese artefacto de `libre` a `reservado` y DEBE devolver el artefacto con
su estado nuevo.

## R14
SI una unidad intenta reservar un artefacto que pertenece a otra unidad ENTONCES el sistema DEBE
rechazarlo con `409` y NO DEBE modificar el estado de ningún artefacto.

## R15
SI una unidad intenta reservar un artefacto que ya está `reservado` ENTONCES el sistema DEBE
rechazarlo con `409` y NO DEBE modificar el estado de ningún artefacto.

## R16
El sistema DEBE aplicar la reserva de un artefacto de forma atómica: si el artefacto dejó de estar
`libre` entre la lectura y la escritura del registro, el sistema DEBE rechazar la reserva con `409`
y NO DEBE dejar el registro a medias.

## R17
El sistema DEBE exponer en el dominio una comprobación pura de escritura que rechace escribir un
artefacto que no pertenece a la unidad indicada, sin base de datos, sin red y sin logger.

## R18
CUANDO el orquestador entregue una unidad, el sistema DEBE cambiar el estado de la unidad a
`entregada` y el de todos sus artefactos de `reservado` a `entregado`.

## R19
CUANDO el sistema entregue una unidad, el sistema DEBE añadir exactamente una línea al registro de
handoff del contrato, con el identificador de la unidad, su agente y sus artefactos.

## R20
El sistema NO DEBE entregar el handoff como mensaje entre agentes: el handoff DEBE quedar como
cambio de estado y línea en el contrato, y el sistema NO DEBE exponer ningún puerto de mensajería
entre agentes.

## R21
SI se entrega una unidad que tiene algún artefacto que no está `reservado` ENTONCES el sistema DEBE
rechazarlo con `422` y NO DEBE modificar el estado de ningún artefacto.

## R22
SI se entrega una unidad ya entregada ENTONCES el sistema DEBE rechazarlo con `409` y NO DEBE
modificar el estado de ningún artefacto.

## R23
El sistema DEBE mantener las unidades y las interfaces de un contrato fijadas en su creación:
ningún caso de uso y ningún endpoint DEBE añadir, quitar ni modificar unidades o interfaces de un
contrato existente.

## R24
MIENTRAS un contrato exista, el sistema DEBE permitir a los agentes solo leerlo y cambiar el estado
de los artefactos de su propia unidad.

## R25
CUANDO el orquestador consulte `GET /api/v1/contracts/{contract_id}`, el sistema DEBE devolver `200`
con el contrato (tarea, equipo, miembros, unidades, interfaces y registro de handoff) y `404` si el
contrato no existe.

## R26
CUANDO el orquestador consulte `GET /api/v1/contracts/{contract_id}/units`, el sistema DEBE devolver
`200` con un contenedor de unidades (`items`, `total`, `page`, `per_page`) en el orden en que se
declararon, cada una con sus artefactos, sus dependencias, su criterio y su estado, y `404` si el
contrato no existe.

## R27
El sistema DEBE declarar las interfaces en el contrato y NO DEBE hacer ninguna llamada a un modelo
al crear ni al consultar un contrato.

## R28
El sistema NO DEBE ejecutar el criterio de ninguna unidad: el criterio DEBE guardarse como texto y
NO DEBE lanzarse ningún proceso al crear, reservar, entregar ni consultar un contrato.

## R29
El sistema NO DEBE cambiar el contrato HTTP existente: mismas rutas, mismos métodos y mismas
respuestas en `POST /api/v1/tasks`, `GET /api/v1/tasks`, `GET /api/v1/tasks/{task_id}`,
`GET /api/v1/agents` y `POST /api/v1/teams/compose`.

## R30
El dominio del módulo `execution` DEBE ser puro: sin base de datos, sin red, sin logger y sin IO, y
el módulo DEBE respetar la regla de dependencia (el dominio no importa `application/` ni
`infrastructure/` de ningún módulo).

## R31
CUANDO un comando del módulo `execution` cambie el estado del registro, el sistema DEBE publicar el
evento de dominio correspondiente (`ArtifactReserved` al reservar y `UnitDelivered` al entregar) a
través del puerto `EventBus`.

## R32
El sistema DEBE verificar el contrato con tests que no salgan a la red, con SQLite in-memory para
los repositorios y con fakes para los puertos.
