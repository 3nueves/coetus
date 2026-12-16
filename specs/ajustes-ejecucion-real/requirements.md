# Requirements — Feature #7 `ajustes-ejecucion-real`

> Tres **correcciones** que salieron de **ejecutar la aplicación de verdad** contra un modelo local,
> no de los tests. Las features #1–#6 están cerradas y verdes (472 tests). La evidencia está medida:
>
> 1. **El agente no sabe de qué fichero importar.** `InterfaceDeclaration` declara la firma y las
>    unidades que la producen y la consumen (`produces`/`consumes`, ids `u1`, `u3`), pero **no dice en
>    qué artefacto vive la firma**. El contexto que recibe el agente (R13/R14 de la #5) lleva esas
>    interfaces, así que el agente adivinó y escribió `from u1 import sumar, restar`. No es culpa del
>    agente: no tenía forma de saberlo.
> 2. **Errores con mensaje vacío.** Una unidad falló con el motivo `el agente no completó la unidad: `
>    (nada detrás). La causa era un **timeout de `httpx`**, cuya `str()` es vacía, y los adaptadores
>    hacen `AgentRunError(str(exc))`. Diagnosticarlo exigió bucear en los logs.
> 3. **Artefactos colgados.** Cuando una ejecución termina con una unidad `fallida` o `escalada`, los
>    artefactos que esa unidad había reservado se quedan en `reservado` indefinidamente, así que
>    ninguna ejecución posterior puede tomarlos (el registro rechaza reservar algo que no está
>    `libre`). En la prueba real hubo que liberarlos a mano con SQL.
>
> Decisiones ya cerradas en `docs/proyecto-coetus.md` §7.1 («la unidad de propiedad: el artefacto»;
> estados `libre → reservado → entregado`), §7.2 («el contrato es un fichero»: el contrato declara las
> interfaces), §7.3 («el contexto viaja por el contrato, no por conversación»), §7.5 («la propiedad se
> **aplica**, no se pide») y §7.7 («el handoff es un cambio de estado y **una línea en el contrato**»).
>
> **Fuera de alcance:** la reparación (feature #6, cerrada); el paralelismo entre unidades; el
> paralelismo entre ejecuciones del mismo contrato; la creación, modificación o borrado de unidades e
> interfaces por parte de la ejecución (feature #4, congelado); cualquier cambio de rutas, métodos o
> campos existentes del contrato HTTP.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## Corrección 1 — La interfaz declara en qué artefacto vive la firma

## R1
El sistema DEBE declarar, en cada interfaz del contrato, la ruta del artefacto del contrato donde vive
la firma.

## R2
CUANDO se cree un contrato cuya interfaz no declare artefacto, el sistema DEBE resolver ese artefacto
al **primer** artefacto declarado de la unidad que **produce** la interfaz.

## R3
SI una interfaz declara un artefacto que no pertenece a la unidad que la produce ENTONCES el sistema
DEBE rechazar la creación del contrato y NO DEBE persistirlo.

## R4
CUANDO el orquestador envíe `POST /api/v1/contracts` con interfaces que no incluyan el campo del
artefacto, el sistema DEBE aceptar la petición, DEBE devolver `201` y DEBE devolver en cada interfaz
el artefacto resuelto.

## R5
CUANDO el sistema persista un contrato, el sistema DEBE guardar el artefacto de cada interfaz y DEBE
reconstruirlo al leer el contrato.

## R6
CUANDO el sistema construya el contexto de una unidad, el sistema DEBE incluir en cada interfaz de ese
contexto el artefacto donde está definida su firma.

## R7
CUANDO el sistema construya el cuerpo de la petición al modelo para una unidad, el sistema DEBE
incluir el artefacto de cada interfaz del contexto.

## R8
El sistema NO DEBE incluir en el contexto del agente el título, el criterio, el agente, las
dependencias ni los artefactos de las demás unidades, salvo el artefacto declarado en cada interfaz
que la unidad produce o consume.

## R9
El sistema DEBE comprobar que el artefacto de una interfaz pertenece a la unidad que la produce con
una función **pura** de dominio, sin base de datos, sin red, sin logger, sin IO y sin procesos.

## Corrección 2 — Los errores llevan siempre un motivo no vacío

## R10
SI la llamada al modelo del agente falla con una excepción cuyo mensaje está vacío ENTONCES el sistema
DEBE lanzar `AgentRunError` con un mensaje no vacío que incluya el **tipo** de la excepción.

## R11
SI la llamada al modelo del clasificador falla con una excepción cuyo mensaje está vacío ENTONCES el
sistema DEBE lanzar `ClassifierUnavailableError` con un mensaje no vacío que incluya el **tipo** de la
excepción.

## R12
CUANDO la excepción traiga un mensaje no vacío, el sistema DEBE lanzar el error con ese mensaje.

## R13
CUANDO el agente falle, el sistema DEBE registrar la unidad como `fallida` con un motivo que incluya
el mensaje del error del adaptador.

## Corrección 3 — Los artefactos reservados no se quedan colgados

## R14
CUANDO una ejecución termine, el sistema DEBE devolver a `libre` los artefactos que quedaron en estado
`reservado` por unidades que no se entregaron.

## R15
MIENTRAS un artefacto pertenezca a una unidad entregada, el sistema NO DEBE cambiar su estado al
terminar la ejecución.

## R16
CUANDO el sistema libere artefactos reservados al terminar una ejecución, el sistema DEBE añadir una
línea al **handoff** del contrato por cada unidad cuyos artefactos se liberaron.

## R17
CUANDO una ejecución posterior reserve un artefacto que quedó liberado, el sistema DEBE conceder la
reserva sin ninguna intervención manual.

## R18
CUANDO una ejecución termine, el sistema DEBE persistir la liberación de los artefactos y su línea de
handoff antes de publicar el evento `ExecutionFinished`.

## R19
El sistema DEBE calcular la liberación de los artefactos reservados como una transición **pura** de
dominio y DEBE aplicarla a través del repositorio del contrato.

## Alcance y no regresión

## R20
El sistema NO DEBE cambiar las rutas, los métodos ni los campos existentes del contrato HTTP; el campo
nuevo del artefacto de la interfaz DEBE ser **opcional** en la petición y DEBE aparecer en la
respuesta del contrato.

## R21
El sistema NO DEBE añadir ningún comando nuevo al módulo `execution`: la liberación de artefactos DEBE
aplicarse por el repositorio del contrato, no por un caso de uso nuevo.

## R22
El dominio del módulo `execution` DEBE seguir siendo puro (sin base de datos, sin red, sin logger, sin
IO y sin lanzar procesos) y la capa de aplicación del módulo NO DEBE importar `httpx` ni `subprocess`.

## R23
El sistema DEBE verificar el comportamiento de esta feature con **fakes**, sin red y sin lanzar
procesos (salvo el test del verificador de comandos, que ya existe).

## R24
El sistema DEBE mantener verdes los tests existentes de las features #4, #5 y #6, salvo las
aserciones que fijan **por diseño** el comportamiento corregido (el estado de los artefactos colgados,
el artefacto de la interfaz dentro del contexto y el handoff de la liberación), que se actualizan y
quedan documentadas en `tasks.md`.
