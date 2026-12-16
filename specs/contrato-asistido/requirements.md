# Requirements — Feature #9 `contrato-asistido`

> El flujo de coetus es **frase → tareas (modelo) → contrato → ejecución (modelo)**. Las features #1–#8
> están cerradas y verdes. El **contrato** —qué unidades, qué artefactos, qué dependencias y qué
> criterios— **lo escribe hoy una persona a mano**, en un `POST /api/v1/contracts` con un JSON largo.
>
> **El problema está medido, no inventado.** Se pidió «un formulario de login»: el clasificador creó las
> tareas y el flujo **se quedó ahí**, porque nadie escribió el contrato. No falta el compositor (la #1 lo
> cierra), ni el ejecutor (la #5), ni la reparación (la #6): falta **el plan**, y hoy el plan es un
> formulario que hay que rellenar a mano.
>
> **Qué debe quedar verdadero:** que el **modelo proponga** el contrato y el **humano lo valide**. El
> modelo propone unidades, artefactos, dependencias, criterios e interfaces; el sistema comprueba ese
> borrador contra **las reglas del dominio que ya existen** y lo devuelve **marcado con sus problemas**;
> el humano corrige lo que quiera y crea el contrato con el `POST /api/v1/contracts` de siempre.
>
> Decisiones ya cerradas en `docs/proyecto-coetus.md` §7.6 («puntual: una llamada al modelo propone la
> firma y **el humano valida**») y §7.3 («el contexto viaja por el contrato, no por conversación»). La
> composición (§4.4, §6) y el registro de propiedad (§7.1, §7.5) **siguen siendo programáticos**: esta
> feature no toca ninguno de los dos.
>
> **Fuera de alcance:** crear el contrato por HTTP (feature #4, congelado); ejecutar el contrato
> (feature #5); reparar unidades (feature #6); componer equipos (feature #1); persistir el borrador;
> cualquier cambio de rutas, métodos o campos existentes del contrato HTTP; cualquier migración de
> esquema.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## El endpoint del borrador

## R1
CUANDO el orquestador envíe `POST /api/v1/contracts/draft` con el identificador de una tarea que tiene
equipo compuesto, el sistema DEBE devolver `200` con un borrador de contrato que lleve la tarea, el
equipo, sus unidades, sus interfaces, si es válido y la lista de problemas.

## R2
El sistema DEBE devolver el borrador con **la misma forma que el cuerpo de `POST /api/v1/contracts`**:
cada unidad con `id`, `title`, `agent_id`, `artifacts` (lista de rutas) `depends_on` y `criterion`, y
cada interfaz con `signature`, `produces`, `consumes` y `artifact`.

## R3
El sistema NO DEBE persistir el borrador: el caso de uso del borrador NO DEBE recibir ningún repositorio
de contratos ni ningún bus de eventos, y NO DEBE guardar ni publicar nada.

## R4
CUANDO el cuerpo de la petición incluya pistas del humano, el sistema DEBE incluirlas en el contexto que
recibe el modelo.

## R5
SI la tarea no existe ENTONCES el sistema DEBE devolver `404` y NO DEBE llamar al modelo.

## R6
SI la tarea no tiene equipo compuesto ENTONCES el sistema DEBE devolver `409` y NO DEBE llamar al modelo.

## R7
CUANDO el sistema devuelva un borrador, DEBE devolver el identificador del equipo compuesto de la tarea y
los identificadores de sus miembros.

## El puerto y su adaptador

## R8
El sistema DEBE generar el borrador con **una sola** llamada al modelo, detrás del puerto `ContractDrafter`
de la capa de aplicación, implementado por el adaptador `LlmContractDrafter` de la capa de infraestructura.

## R9
El adaptador DEBE enviar el campo `response_format` según el modo configurado (`json_schema`,
`json_object`, `text` o `none`), con `json_schema` por defecto y con su propio esquema de borrador de
contrato en ese modo.

## R10
SI el modo configurado no es uno de los cuatro admitidos ENTONCES el sistema DEBE fallar al construir el
adaptador con un mensaje que liste los modos admitidos.

## R11
CUANDO el adaptador construya el cuerpo de su petición al modelo, DEBE incluir la tarea (texto, título,
perfil requerido y criticidad), los miembros del equipo con su perfil de tres arquetipos y las reglas del
contrato, y NO DEBE incluir ningún otro dato del sistema.

## R12
SI el modelo no responde o su respuesta no se puede leer como un borrador ENTONCES el sistema DEBE lanzar
`ContractDraftUnavailableError`, que el endpoint traduce en `502` con un mensaje no vacío.

## R13
El adaptador DEBE aceptar el JSON del modelo con o sin vallas markdown y quedarse con el primer valor JSON
válido, descartando lo que venga detrás.

## R14
El adaptador NO DEBE enviar la cabecera `Authorization` cuando la clave de la API está vacía y DEBE
enviarla como `Bearer <clave>` cuando tiene valor.

## Las reglas del dominio, devueltas como problemas

Cada regla de este bloque es una regla que el contrato **ya** aplica al crearse. El borrador NO DEBE
lanzar la excepción: DEBE devolver el problema, con la regla que incumple y dónde.

## R15
CUANDO el borrador no declare ninguna unidad, el sistema DEBE devolver un problema con esa regla y NO DEBE
lanzar ninguna excepción.

## R16
CUANDO el borrador declare dos unidades con el mismo identificador, el sistema DEBE devolver un problema
con esa regla y ese identificador.

## R17
CUANDO el borrador declare una unidad con el título o el criterio vacíos, el sistema DEBE devolver un
problema con esa regla y esa unidad.

## R18
CUANDO el borrador declare una unidad sin ningún artefacto, el sistema DEBE devolver un problema con esa
regla y esa unidad.

## R19
CUANDO el borrador declare un artefacto reclamado por más de una unidad, el sistema DEBE devolver un
problema con esa regla, ese artefacto y esa unidad.

## R20
CUANDO el borrador asigne una unidad a un agente que no está en el equipo de la tarea, el sistema DEBE
devolver un problema con esa regla, esa unidad y ese agente.

## R21
CUANDO el borrador declare una dependencia hacia una unidad que no está en el borrador o hacia sí misma, el
sistema DEBE devolver un problema con esa regla y esa unidad.

## R22
CUANDO las dependencias del borrador formen un ciclo, el sistema DEBE devolver un problema con esa regla y
una de las unidades del ciclo.

## R23
CUANDO el borrador declare una interfaz que referencia una unidad que no está en el borrador, el sistema
DEBE devolver un problema con esa regla y esa unidad.

## R24
CUANDO el borrador declare una interfaz cuyo artefacto no pertenece a la unidad que la produce, el sistema
DEBE devolver un problema con esa regla, esa unidad y ese artefacto.

## R25
CUANDO el borrador declare una interfaz con la firma vacía o con la misma unidad como productora y
consumidora, el sistema DEBE devolver un problema con el motivo que da el value object del contrato y NO
DEBE lanzar esa excepción.

## R26
CUANDO el borrador declare un artefacto con la ruta vacía, el sistema DEBE devolver un problema con el
motivo que da el value object del contrato y NO DEBE lanzar esa excepción.

## R27
El sistema DEBE comprobar **todas** las reglas del borrador y devolver **todos** los problemas encontrados,
no solo el primero.

## R28
El sistema DEBE calcular los problemas del borrador con una función **pura** de dominio, sin base de
datos, sin red, sin logger, sin IO y sin procesos.

## R29
El sistema NO DEBE reimplementar las reglas del contrato: DEBE delegar en las funciones puras de dominio
que ya existen (`assert_unique_artifact_owners`, `assert_known_dependencies` y
`assert_acyclic_dependencies`).

## El borrador listo para crear

## R30
CUANDO el borrador no incumpla ninguna regla, el sistema DEBE devolverlo con `valid` en `true` y con la
lista de problemas vacía.

## R31
CUANDO el borrador incumpla alguna regla, el sistema DEBE devolver `200` con el borrador y sus problemas,
con `valid` en `false`, y NO DEBE devolver un error opaco.

## R32
CUANDO un borrador no tenga problemas, el sistema DEBE aceptarlo como cuerpo de `POST /api/v1/contracts`
—descontando los campos que el borrador añade— y crear el contrato con `201`.

## R33
El sistema DEBE garantizar que la lista de problemas de un borrador está vacía **si y solo si** el
contrato se puede construir con esas unidades e interfaces y cada unidad declara al menos un artefacto.

## Alcance y no regresión

## R34
El sistema NO DEBE cambiar las rutas, los métodos ni los campos existentes del contrato HTTP: el endpoint
del borrador DEBE añadirse sin tocar ningún endpoint existente.

## R35
El sistema NO DEBE añadir ningún comando nuevo al módulo `execution`: el borrador DEBE resolverse con una
query, porque no muta estado.

## R36
El dominio del módulo `execution` DEBE seguir siendo puro y la capa de aplicación del módulo NO DEBE
importar `httpx` ni `subprocess`; el adaptador del borrador DEBE ser el único fichero nuevo del módulo que
usa red.

## R37
El sistema DEBE verificar esta feature con **fakes** del puerto `ContractDrafter` y con
`httpx.MockTransport` para el adaptador, sin red y sin lanzar procesos.
