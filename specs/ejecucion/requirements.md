# Requirements — Feature #5 `ejecucion`

> La **ejecución**: el runner recorre las unidades del contrato **en orden de dependencias** y, por
> cada unidad, **reserva** sus artefactos, pide al agente **una** llamada al modelo con el contenido
> de **sus** ficheros, los escribe en el workspace, **ejecuta el criterio como comando** y **entrega**
> la unidad o la marca **fallida**. El criterio es un comando ejecutable: **no** es la opinión de un
> agente. La ejecución corre como **tarea de fondo** y se puede consultar.
>
> Decisiones ya cerradas en `docs/proyecto-coetus.md` §4.1–4.3 («todo el arranque es un programa, el
> LLM solo entra a escribir código»; «cada agente recibe su unidad + el contrato»; «si dos piden el
> mismo fichero, el registro bloquea»; «el orden de dependencias»), §7 («el contrato», §7.3 «el
> contexto viaja por el contrato, no por conversación», §7.5 «la propiedad se **aplica**, no se pide»,
> §7.7 «el handoff es un cambio de estado, no un mensaje»), §8.1–8.2 («detectar es programático: el
> `criterio` es un comando que sale 0 o no») y §3.4 («cero diálogo entre agentes»).
>
> **Fuera de alcance:** la **rectificación** (reintentos N1, cambio de agente N2, recomposición N3,
> escalada al humano, presupuesto), que es la feature #6; el **paralelismo** entre unidades; el
> **clonado de perfiles**; el **modo global** del reparto; el **tablero**; la creación, modificación
> o borrado de unidades e interfaces (congeladas por la feature #4).
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## Lanzamiento de la ejecución

## R1
CUANDO el orquestador envíe `POST /api/v1/executions` con el identificador de un contrato existente y
un workspace válido, el sistema DEBE crear la ejecución en estado `pendiente` y DEBE devolver `202`
con el identificador de la ejecución creada.

## R2
SI el contrato indicado no existe ENTONCES el sistema DEBE devolver `404` y NO DEBE crear ninguna
ejecución.

## R3
SI el workspace indicado está vacío, es una ruta absoluta o sale de la raíz de workspace ENTONCES el
sistema DEBE rechazar el lanzamiento con `422` y NO DEBE crear ninguna ejecución.

## R4
CUANDO el sistema cree una ejecución, el sistema DEBE fijar su **plan** como la lista de
identificadores de las unidades del contrato **en orden de dependencias** y DEBE persistir ese plan
con la ejecución.

## R5
El sistema DEBE calcular el orden de dependencias del plan con una función **pura** de dominio, sin
base de datos, sin red, sin logger y sin IO.

## R6
MIENTRAS el orden de dependencias admita varios órdenes válidos, el sistema DEBE producir siempre el
mismo orden, tomando las unidades que ya tienen sus dependencias satisfechas en el orden en que se
declararon en el contrato.

## La tarea de fondo

## R7
CUANDO el sistema lance una ejecución, el sistema DEBE ejecutarla como **tarea de fondo** fuera del
request HTTP y DEBE devolver la respuesta `202` sin esperar a que la ejecución termine.

## R8
CUANDO el sistema recorra las unidades de una ejecución, el sistema DEBE procesarlas en el orden del
plan fijado al lanzarla.

## R9
SI la ejecución ya no está `pendiente` cuando la tarea de fondo la toma ENTONCES el sistema NO DEBE
ejecutar ninguna unidad ni cambiar el estado de la ejecución.

## Ejecución de una unidad

## R10
CUANDO el sistema empiece a ejecutar una unidad, el sistema DEBE reservar sus artefactos antes de
pedirle nada al agente.

## R11
SI algún artefacto de la unidad ya no está `libre` al reservarlo ENTONCES el sistema DEBE registrar la
unidad como `fallida` con su motivo y NO DEBE pedir la unidad al agente.

## R12
CUANDO el sistema pida una unidad al agente, el sistema DEBE hacer **exactamente una** llamada al
modelo para esa unidad.

## R13
El sistema DEBE entregar al agente un contexto con su unidad (identificador, título, agente,
artefactos y criterio) y con las interfaces declaradas en el contrato que esa unidad **produce o
consume**, y nada más.

## R14
El sistema NO DEBE incluir en el contexto del agente las demás unidades del contrato (sus
identificadores, títulos, agentes, artefactos, dependencias ni criterios) ni el contrato completo.

## R15
CUANDO el agente devuelva el contenido de sus ficheros, el sistema DEBE escribir en el workspace
**solo** los artefactos declarados en el contexto de esa unidad.

## R16
SI el agente devuelve un fichero que no está entre los artefactos de su unidad ENTONCES el sistema
DEBE rechazarlo y NO DEBE escribir ningún fichero.

## R17
SI la ruta de un fichero devuelto por el agente sale de la raíz del workspace ENTONCES el sistema DEBE
rechazarlo y NO DEBE escribir ningún fichero.

## R18
MIENTRAS una unidad del plan ya esté `entregada` en el contrato, el sistema DEBE registrar esa unidad
como `entregada` sin reservarla y sin pedírsela al agente.

## El criterio

## R19
CUANDO la unidad tenga sus artefactos escritos en el workspace, el sistema DEBE ejecutar su criterio
como **comando** con el workspace de la ejecución como directorio de trabajo.

## R20
El sistema DEBE decidir el resultado del criterio por el código de salida del comando: `0` significa
que el criterio pasó y cualquier otro código significa que falló.

## R21
CUANDO el criterio de una unidad pase, el sistema DEBE entregar la unidad (sus artefactos pasan a
`entregado` y la unidad a `entregada`) y DEBE registrar su resultado como `entregada`.

## R22
CUANDO el criterio de una unidad falle, el sistema NO DEBE entregar la unidad y DEBE registrar su
resultado como `fallida` con el motivo del fallo y el log del criterio.

## R23
CUANDO el criterio falle sin escribir nada por su salida, el sistema DEBE registrar en el log el
código de salida del comando.

## R24
SI el criterio excede el tiempo límite configurado ENTONCES el sistema DEBE dar el criterio por
fallido y DEBE registrar en el log que agotó el tiempo.

## Fallos, cierre y eventos

## R25
SI la llamada al agente falla ENTONCES el sistema DEBE registrar la unidad como `fallida` con su
motivo, NO DEBE entregarla y DEBE seguir con las unidades restantes del plan.

## R26
SI una unidad del plan depende de una unidad que no se entregó ENTONCES el sistema DEBE registrar la
unidad como `fallida` con el motivo de dependencia no entregada y NO DEBE pedírsela al agente.

## R27
CUANDO el sistema termine de recorrer el plan, el sistema DEBE marcar la ejecución como `completada`
si todas las unidades del plan quedaron `entregadas` y como `fallida` en caso contrario.

## R28
El sistema DEBE registrar exactamente un resultado por unidad del plan y DEBE rechazar un segundo
resultado para la misma unidad.

## R29
El sistema DEBE registrar el motivo de cada unidad fallida como un texto no vacío y NO DEBE admitir
una unidad fallida sin motivo.

## R30
CUANDO el sistema registre el resultado de una unidad, el sistema DEBE confirmar la transacción antes
de pasar a la siguiente unidad del plan.

## R31
CUANDO el sistema entregue una unidad, el sistema DEBE publicar el evento `UnitDelivered` a través
del puerto `EventBus`.

## R32
CUANDO el criterio de una unidad falle, el sistema DEBE publicar el evento `CriterionFailed` a través
del puerto `EventBus`.

## R33
CUANDO la ejecución termine, el sistema DEBE publicar el evento `ExecutionFinished` a través del
puerto `EventBus`.

## Consulta, persistencia y alcance

## R34
CUANDO el orquestador consulte `GET /api/v1/executions/{execution_id}`, el sistema DEBE devolver `200`
con el estado de la ejecución, su contrato, su workspace y el resultado de cada unidad (su estado, su
motivo y el log de su criterio), y DEBE devolver `404` si la ejecución no existe.

## R35
El sistema DEBE persistir la ejecución como entidad con su estado, su plan y sus resultados por
unidad, y DEBE crear su tabla con una migración Alembic propia.

## R36
El sistema NO DEBE crear, modificar ni borrar unidades ni interfaces del contrato: la ejecución DEBE
limitarse a leer el contrato y a cambiar el estado de sus artefactos y de sus unidades.

## R37
El sistema NO DEBE exponer ningún puerto de mensajería entre agentes ni ninguna conversación entre
unidades: la coordinación DEBE ser el estado y el contrato.

## Puertos, capas y contrato HTTP

## R38
El sistema DEBE declarar el puerto `AgentRunner` en la capa de aplicación del módulo `execution` y
DEBE implementarlo en la capa de infraestructura, de forma que la ejecución no dependa de ningún
proveedor de modelo concreto.

## R39
El sistema DEBE declarar el puerto `CriterionVerifier` en la capa de aplicación del módulo `execution`
y DEBE implementarlo en la capa de infraestructura, de forma que la ejecución no dependa de ningún
intérprete de comandos concreto.

## R40
El dominio del módulo `execution` DEBE ser puro (sin base de datos, sin red, sin logger, sin IO y sin
lanzar procesos) y la capa de aplicación del módulo NO DEBE importar `httpx` ni `subprocess`.

## R41
El sistema DEBE verificar el dominio, los casos de uso y los endpoints de la ejecución con fakes de
`AgentRunner` y de `CriterionVerifier`, sin red y sin lanzar procesos.

## R42
El sistema DEBE verificar el adaptador que ejecuta comandos con un comando trivial en un directorio
temporal, sin red.

## R43
El sistema NO DEBE cambiar el contrato HTTP existente: mismas rutas, mismos métodos y mismas
respuestas en `POST /api/v1/tasks`, `GET /api/v1/tasks`, `GET /api/v1/tasks/{task_id}`,
`GET /api/v1/agents`, `POST /api/v1/teams/compose` y en los endpoints de `contracts`.
