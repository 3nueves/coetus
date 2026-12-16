# Requirements — Feature #10 `presupuesto`

> Con **OpenRouter** cada ejecucion cuesta dinero y hoy no hay **ni techo ni traza**: una ejecucion
> puede gastar sin limite (cada unidad es una llamada al modelo y la rectificacion de la #6 puede
> hacer hasta tres intentos por unidad) y al consultar `GET /api/v1/executions/{id}` **no se ve ni un
> token ni un centimo**. La premisa del diseño era «ahorro maximo» (§4.2 de `docs/proyecto-coetus.md`)
> y hoy no se puede ni medir.
>
> Esta feature hace verdad tres cosas: que la ejecucion **acumule el gasto** (por intento, el original
> y los reintentos), que haya un **techo configurable** que la pare, y que el gasto **se vea** en la
> respuesta. El **uso lo traen los adaptadores** (es el unico sitio que habla con el proveedor); la
> acumulacion y el corte son **reglas puras de dominio** y el wiring, de aplicacion.
>
> **Fuera de alcance:** cobrar el gasto del clasificador y del redactor dentro del techo de la
> ejecucion (ocurren antes y fuera de ella: crear la tarea y redactar el borrador), un techo por
> peticion, el coste real facturado (solo se estima), el tablero (#16), el A/B (#15) y cualquier
> cambio de rutas, metodos o campos existentes.
>
> Notacion **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## Los ajustes

## R1
El sistema DEBE leer del entorno el techo de tokens de una ejecucion en la variable
`EXECUTION_MAX_TOKENS`.

## R2
SI `EXECUTION_MAX_TOKENS` vale 0 ENTONCES el sistema DEBE considerar que la ejecucion no tiene techo.

## R3
El sistema DEBE leer del entorno el precio por millon de tokens en la variable
`LLM_PRICE_PER_MILLION_TOKENS`.

## R4
El sistema DEBE documentar `EXECUTION_MAX_TOKENS` y `LLM_PRICE_PER_MILLION_TOKENS` en `.env.example`.

## R5
CUANDO no haya precio por millon de tokens configurado, el sistema NO DEBE informar de coste estimado
en la respuesta de una ejecucion.

## R6
CUANDO haya precio por millon de tokens configurado, el sistema DEBE calcular el coste estimado de
una ejecucion como su total de tokens multiplicado por ese precio y dividido entre un millon.

## El uso que devuelven los adaptadores

## R7
CUANDO el proveedor del modelo informe del uso de una llamada, el adaptador de modelo DEBE devolver
ese uso con los tokens de entrada y de salida que el proveedor reporte.

## R8
SI el proveedor del modelo no informa del uso de una llamada ENTONCES el adaptador de modelo DEBE
devolver una estimacion conservadora calculada a partir del tamaño del prompt y de la respuesta.

## R9
El sistema DEBE estimar los tokens de un texto como el menor entero que no baja de sus caracteres
divididos entre tres.

## R10
El adaptador del agente DEBE devolver el uso de su llamada en el DTO del resultado del agente
(`AgentRunDTO`).

## R11
El adaptador del clasificador DEBE devolver el uso de su llamada en las tareas clasificadas que
devuelve.

## R12
El adaptador del redactor del contrato DEBE devolver el uso de su llamada en el borrador que devuelve.

## La acumulacion y el corte (dominio puro)

## R13
El sistema DEBE acumular el uso de cada intento de una unidad en el intento registrado.

## R14
El sistema DEBE acumular el gasto de una ejecucion sumando el uso de todos sus intentos.

## R15
El sistema DEBE devolver el gasto de una unidad como la suma del uso de sus intentos.

## R16
CUANDO el gasto acumulado de una ejecucion alcance su techo, el sistema DEBE registrar la unidad en
curso como `escalada` con el motivo del presupuesto agotado.

## R17
CUANDO una unidad quede escalada por el presupuesto agotado, el sistema NO DEBE ejecutar ninguna
unidad mas del plan.

## R18
SI el techo ya estuviera agotado al empezar una unidad ENTONCES el sistema DEBE escalar esa unidad
sin pedirle nada al agente.

## R19
MIENTRAS el gasto acumulado este por debajo del techo, el sistema DEBE ejecutar y reparar la unidad
con las mismas reglas que sin techo.

## R20
CUANDO el criterio de una unidad pase, el sistema DEBE entregarla aunque el gasto acumulado haya
alcanzado el techo.

## R21
El sistema DEBE medir el techo sobre el gasto acumulado de la ejecucion, no sobre el de la unidad en
curso.

## La persistencia

## R22
CUANDO el sistema registre el resultado de una unidad, el sistema DEBE persistir el uso de cada uno
de sus intentos con ese resultado.

## R23
El sistema DEBE persistir el gasto acumulado de la ejecucion y reconstruirlo al leerla.

## R24
El sistema DEBE añadir el gasto acumulado a la base de datos con una migracion Alembic propia.

## La respuesta de la ejecucion

## R25
CUANDO el orquestador consulte `GET /api/v1/executions/{execution_id}`, el sistema DEBE informar del
total de tokens consumidos por la ejecucion.

## R26
CUANDO el orquestador consulte `GET /api/v1/executions/{execution_id}`, el sistema DEBE informar del
coste estimado de la ejecucion.

## R27
CUANDO el orquestador consulte `GET /api/v1/executions/{execution_id}`, el sistema DEBE informar de
los tokens consumidos por cada unidad del plan y del uso de cada uno de sus intentos.

## R28
CUANDO el orquestador consulte `GET /api/v1/executions/{execution_id}`, el sistema DEBE informar del
coste estimado de cada unidad del plan.

## R29
El sistema NO DEBE cambiar ninguna ruta, ningun metodo ni ningun campo existente de la respuesta de
la ejecucion.

## Capas, pureza y verificacion

## R30
El dominio del modulo `execution` DEBE ser puro: sin base de datos, sin red, sin logger, sin IO y sin
procesos.

## R31
La capa de aplicacion del modulo `execution` NO DEBE importar `httpx` ni `subprocess`.

## R32
El sistema DEBE declarar el value object del uso de tokens en el shared kernel, compartido por los
modulos `tasks` y `execution`.

## R33
El sistema DEBE verificar el corte por presupuesto con fakes de `AgentRunner`, `CriterionVerifier`,
`ExecutionRepository` y `EventBus`, sin red y sin lanzar procesos.

## R34
El sistema DEBE probar los tres adaptadores de modelo con `httpx.MockTransport`, sin salir a la red.
