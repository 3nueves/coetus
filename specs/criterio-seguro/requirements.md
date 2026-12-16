# Requirements — Feature #11 `criterio-seguro`

> El **criterio** de cada unidad es un comando que se ejecuta **en la máquina del usuario**
> (`ShellCriterionVerifier`, `asyncio.create_subprocess_shell`). Lo escribe un **modelo** (el borrador
> asistido de la #9) o una persona, y hoy **se ejecuta tal cual**: lo único que hay puesto es un tiempo
> límite. Un `rm -rf`, un `curl … | sh` o cualquier cosa que el modelo invente se ejecuta con los
> permisos de quien lanza la aplicación.
>
> **Qué debe quedar verdadero:** que antes de lanzar el comando se **valide** contra una **lista blanca
> configurable de intérpretes** y que el comando corra con **tiempo límite** (ya existe) y con **límite
> de tamaño de la salida registrada**. Un criterio que no pase la lista blanca **no se ejecuta**: la
> unidad queda **fallida** con un motivo que nombra el comando, y **no se lanza ningún proceso**.
>
> La regla de la lista blanca es **pura de dominio** (sin IO, sin procesos, sin logger): recibe el
> comando y los prefijos permitidos y devuelve la decisión con su motivo. La **comprobación previa**
> vive en el caso de uso de la ejecución, para que el adaptador del shell siga siendo tonto, y la
> **lista blanca sale de la configuración** (`CRITERION_ALLOWED_COMMANDS`), con un valor por defecto
> que **no rompe los contratos que ya existen** (sus criterios son del estilo `python -c "..."`).
>
> **Fuera de alcance:** un sandbox de verdad (contenedores, `seccomp`, límites de memoria o de CPU),
> el consumo de memoria del proceso mientras corre (lo que se acota es el log **registrado**), un
> intérprete de shell propio, la validación del criterio al **crear** el contrato, el borrador
> asistido (#9), el presupuesto de tokens (#10), el tablero (#16) y cualquier cambio de rutas,
> métodos o campos del contrato HTTP existente. No hay migración: no se persiste nada nuevo.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## La lista blanca y su ajuste

## R1
El sistema DEBE leer del entorno la lista blanca de intérpretes permitidos de la variable
`CRITERION_ALLOWED_COMMANDS`.

## R2
El sistema DEBE interpretar `CRITERION_ALLOWED_COMMANDS` como una lista de entradas separadas por
comas, ignorando los espacios de los extremos y las entradas vacías.

## R3
El valor por defecto de `CRITERION_ALLOWED_COMMANDS` DEBE permitir `python` y `python3`.

## R4
El valor por defecto de `CRITERION_ALLOWED_COMMANDS` DEBE contener `python`, `python3`, `pytest`,
`node`, `npm test` y `make`.

## R5
El sistema DEBE documentar `CRITERION_ALLOWED_COMMANDS` en `.env.example`, con su valor por defecto y
el porqué de la lista.

## La regla pura de dominio

## R6
El sistema DEBE decidir si un criterio se puede ejecutar con una función pura de dominio que recibe el
comando y la lista de prefijos permitidos.

## R7
CUANDO el criterio empiece por un intérprete permitido, la función DEBE devolver que el criterio está
permitido.

## R8
CUANDO el criterio no empiece por ningún intérprete permitido, la función DEBE devolver que el
criterio no está permitido y el motivo del rechazo.

## R9
El motivo del rechazo DEBE nombrar el comando rechazado.

## R10
SI el criterio está vacío ENTONCES la función DEBE devolver que el criterio no está permitido con el
motivo del criterio vacío.

## R11
SI la lista de prefijos permitidos está vacía ENTONCES la función DEBE devolver que el criterio no
está permitido.

## R12
SI el criterio empieza por un intérprete que solo coincide a medias con un prefijo permitido
(`python3` frente a `python`) ENTONCES la función DEBE devolver que el criterio no está permitido.

## R13
CUANDO un prefijo permitido tenga varias palabras, la función DEBE permitir el comando que empiece por
esas palabras, solo o con más argumentos detrás.

## R14
SI una entrada de la lista de prefijos permitidos está vacía ENTONCES la función NO DEBE dar por
permitido ningún criterio por esa entrada.

## R15
La función pura NO DEBE hacer IO, ni lanzar procesos, ni usar logger, ni tocar la base de datos.

## R16
El sistema DEBE devolver la decisión de la lista blanca como un valor inmutable que lleve si el
criterio está permitido y, cuando no lo esté, un motivo no vacío.

## La comprobación previa en la ejecución

## R17
El caso de uso de la ejecución DEBE comprobar la lista blanca del criterio de cada unidad antes de
ejecutar ese criterio.

## R18
SI el criterio de una unidad no está permitido ENTONCES el sistema NO DEBE llamar al verificador del
criterio.

## R19
SI el criterio de una unidad no está permitido ENTONCES el sistema NO DEBE pedirle al agente el
contenido de sus artefactos.

## R20
SI el criterio de una unidad no está permitido ENTONCES el sistema NO DEBE reservar los artefactos de
la unidad.

## R21
SI el criterio de una unidad no está permitido ENTONCES el sistema DEBE registrar la unidad como
`fallida` con el motivo del rechazo.

## R22
SI el criterio de una unidad no está permitido ENTONCES el sistema NO DEBE reintentar ni escalar esa
unidad.

## R23
CUANDO una unidad quede fallida por un criterio no permitido, el sistema DEBE ejecutar las unidades
siguientes del plan.

## R24
MIENTRAS la lista blanca sea la de por defecto, el sistema DEBE ejecutar los criterios de los
contratos existentes que empiezan por `python`.

## El límite de la salida registrada

## R25
El sistema DEBE leer del entorno el límite de caracteres del log del criterio de la variable
`EXECUTION_CRITERION_MAX_LOG_CHARS`.

## R26
El sistema DEBE documentar `EXECUTION_CRITERION_MAX_LOG_CHARS` en `.env.example`.

## R27
CUANDO la salida del criterio supere el límite, el verificador DEBE registrar solo los primeros
caracteres del límite.

## R28
CUANDO la salida del criterio se trunque, el log DEBE decir que se truncó y cuántos caracteres se
registraron de cuántos había.

## R29
MIENTRAS la salida del criterio no supere el límite, el verificador DEBE registrar la salida entera,
sin ninguna marca de truncado.

## R30
CUANDO el límite valga 0, el verificador NO DEBE truncar la salida.

## R31
El verificador DEBE seguir aplicando el tiempo límite del comando.

## R32
El verificador NO DEBE lanzar excepciones: un comando que no existe, que no arranca o cuyo workspace
falta DEBE ser un resultado fallido con su log.

## Capas, contrato y verificación

## R33
El dominio del módulo `execution` DEBE seguir siendo puro y la capa de aplicación del módulo NO DEBE
importar `httpx` ni `subprocess`.

## R34
El sistema NO DEBE cambiar ninguna ruta, ningún método ni ningún campo del contrato HTTP existente, y
`openapi.yaml` NO DEBE cambiar.

## R35
El sistema NO DEBE añadir ninguna migración de base de datos, y `alembic check` DEBE salir 0.

## R36
El sistema DEBE verificar la comprobación previa con un verificador falso, sin red y sin lanzar
procesos; el único test que lanza procesos DEBE ser el del adaptador del verificador.

## R37
El sistema DEBE verificar la regla pura con sus casos: criterio permitido, criterio no permitido,
lista blanca vacía, criterio vacío y prefijo que coincide a medias.
