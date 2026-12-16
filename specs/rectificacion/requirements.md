# Requirements — Feature #6 `rectificacion`

> La **rectificación**: cuando el **criterio** de una unidad falla, la ejecución intenta reparar
> **esa unidad** —y solo esa— por niveles, de barato a caro: **N1** reintento con el mismo agente y
> **el error real en el contexto** (el log del criterio), **N2** cambio de agente por el **siguiente
> mejor candidato del score** y **N3** recomposición de la unidad. Con **presupuesto** (dos reintentos
> por unidad y un techo global) y **escalada al humano** cuando el presupuesto se agota o cuando el
> fallo es de **interfaz**. Cada intento queda registrado.
>
> Decisiones ya cerradas en `docs/proyecto-coetus.md` §8: §8.1 («pisarse» desaparece como categoría y
> quedan **fallos verificables**: criterio en rojo, interfaz rota, dependencia bloqueada, nadie cubre
> el `hard` y bucle), §8.2 («detectar es programático»), §8.3 («reparar en tres niveles, de barato a
> caro»: N1, N2, N3 y la escalada al humano si falla una interfaz), §8.4 («**se repara por unidad,
> nunca por proyecto**: no se tira el trabajo bueno») y §8.5 («**2 reintentos** por unidad y un techo
> global; al agotarse: para y avisa con el estado y el motivo»).
>
> **Fuera de alcance:** el paralelismo entre unidades, el clonado de perfiles, el modo global del
> reparto, el tablero y cualquier forma de diálogo entre agentes (siguen siendo estado, no
> conversación). La ejecución tampoco crea, modifica ni borra unidades ni interfaces del contrato.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## El disparador de la reparación

## R1
CUANDO el criterio de una unidad del plan falle, el sistema DEBE intentar repararla con los niveles de
reparación antes de registrar el resultado de esa unidad.

## R2
CUANDO una unidad falle por un motivo distinto de su criterio (el agente no completó la unidad, un
artefacto no estaba libre o una dependencia no se entregó), el sistema NO DEBE reintentarla.

## R3
El sistema NO DEBE volver a reservar los artefactos de una unidad en los reintentos de su reparación.

## Los niveles: N1, N2 y N3

## R4
CUANDO el criterio de una unidad falle por primera vez, el sistema DEBE reintentarla con el mismo
agente.

## R5
CUANDO el sistema reintente una unidad, el sistema DEBE incluir en el contexto de su agente el log del
criterio del intento anterior.

## R6
SI el criterio de una unidad sigue en rojo después del reintento con el mismo agente ENTONCES el
sistema DEBE cambiar el agente de esa unidad por el siguiente mejor candidato del score.

## R7
El sistema DEBE calcular el siguiente candidato de una unidad sobre el nivel requerido que el agente
actual de esa unidad cubre mejor.

## R8
El sistema NO DEBE proponer como candidato de una unidad un agente que ya se haya probado en esa
unidad.

## R9
SI ningún candidato del score cubre el nivel requerido de la unidad ENTONCES el sistema DEBE
recomponer esa unidad.

## R10
CUANDO el sistema recomponga una unidad, el sistema DEBE asignarle el agente que la composición pura
del módulo `teams` elija para el nivel requerido de esa unidad.

## R11
SI la recomposición de una unidad no cubre su nivel requerido ENTONCES el sistema DEBE escalar esa
unidad al humano.

## R12
El sistema NO DEBE aplicar el cambio de agente (N2) ni la recomposición (N3) antes de que el
reintento con el mismo agente (N1) haya fallado.

## R13
El sistema DEBE reutilizar las funciones puras de afinidad y de composición del módulo `teams` para
elegir el siguiente candidato y para recomponer la unidad.

## R14
El sistema NO DEBE reimplementar en el módulo `execution` el cálculo de afinidad, el de cobertura ni
la puntuación del equipo.

## El presupuesto

## R15
El sistema DEBE limitar a dos los reintentos de reparación de cada unidad.

## R16
CUANDO una unidad agote sus dos reintentos con el criterio en rojo, el sistema DEBE registrar su
resultado como `escalada` con el motivo del presupuesto agotado.

## R17
El sistema DEBE limitar con un techo global configurable el número total de reintentos de una
ejecución.

## R18
CUANDO una ejecución agote su techo global de reintentos, el sistema DEBE registrar la unidad en
curso como `escalada` con el motivo del techo global agotado.

## La escalada

## R19
CUANDO una unidad quede escalada, el sistema NO DEBE procesar las unidades restantes del plan.

## R20
CUANDO una unidad quede escalada, el sistema DEBE marcar la ejecución como `escalada`.

## R21
El sistema DEBE registrar el motivo de una unidad escalada como un texto no vacío.

## R22
El sistema NO DEBE admitir una unidad escalada sin motivo.

## R23
SI el criterio de una unidad falla con el código reservado al fallo de interfaz ENTONCES el sistema
DEBE escalar esa unidad al humano.

## R24
SI el criterio de una unidad falla con el código reservado al fallo de interfaz ENTONCES el sistema
NO DEBE aplicar ningún nivel de reparación a esa unidad.

## R25
El sistema DEBE clasificar el fallo del criterio por su código de salida: el código `2` significa
fallo de interfaz y cualquier otro código distinto de cero significa fallo ordinario de criterio.

## R26
SI el sistema no puede calcular el siguiente candidato de una unidad ni recomponerla ENTONCES el
sistema DEBE escalar esa unidad con ese motivo.

## El registro de los intentos

## R27
CUANDO el sistema realice un intento de una unidad (el original o un reintento), el sistema DEBE
registrar ese intento con su nivel, el agente usado, si el criterio pasó y el motivo del fallo.

## R28
CUANDO el sistema entregue una unidad, el sistema DEBE registrar su resultado como `entregada` con
los intentos realizados.

## Eventos

## R29
CUANDO el sistema aplique un nivel de reparación a una unidad, el sistema DEBE publicar el evento
`UnitRepaired` por el puerto `EventBus`.

## R30
CUANDO una unidad quede escalada, el sistema DEBE publicar el evento `UnitEscalated` por el puerto
`EventBus`.

## Consulta, alcance, capas y contrato HTTP

## R31
CUANDO el orquestador consulte `GET /api/v1/executions/{execution_id}`, el sistema DEBE devolver, por
cada unidad del plan, sus intentos con su nivel, su agente, si pasó y su motivo.

## R32
El sistema DEBE persistir el estado `escalada` y los intentos de cada unidad, con su migración Alembic
propia.

## R33
El sistema NO DEBE modificar las unidades ni las interfaces del contrato al cambiar el agente de una
unidad o al recomponerla.

## R34
El sistema NO DEBE volver a tocar una unidad ya entregada del plan: no la reserva, no la pide al
agente y no la verifica.

## R35
CUANDO el sistema repare una unidad, el sistema NO DEBE volver a pedir al agente ni verificar las
unidades del plan que ya están entregadas.

## R36
El dominio del módulo `execution` DEBE ser puro: sin base de datos, sin red, sin logger, sin IO y sin
procesos.

## R37
La capa de aplicación del módulo `execution` NO DEBE importar `httpx` ni `subprocess`.

## R38
El sistema DEBE verificar el bucle de reparación con fakes de `AgentRunner`, `CriterionVerifier`,
`TaskReader` y `AgentCatalog`, sin red y sin lanzar procesos.

## R39
El sistema DEBE declarar el puerto `AgentCatalog` en la capa de aplicación del módulo `execution`.

## R40
El sistema DEBE implementar el puerto `AgentCatalog` en la capa de infraestructura del módulo
`execution`, delegando en el repositorio de agentes del módulo `agents`.

## R41
El sistema NO DEBE cambiar ninguna ruta, ningún método ni ningún campo existente del contrato HTTP.

## R42
El sistema DEBE añadir el campo `attempts` a la respuesta de `GET /api/v1/executions/{execution_id}`.

## R43
El sistema DEBE informar del estado `escalada` en los campos `status` de la ejecución y de la unidad
escalada de esa respuesta.
