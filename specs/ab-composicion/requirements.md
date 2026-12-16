# Requirements — Feature #15 `ab-composicion`

> **La prueba que justifica el producto.** La misma tarea, el mismo modelo y los mismos criterios, en
> dos modos:
>
> - **(a) Un solo agente, sin contrato**: se le da la tarea entera y escribe en el conjunto de ficheros
>   de la tarea. Sin reparto por unidades, sin propiedad de artefactos, sin interfaces y sin criterios
>   por unidad.
> - **(b) Equipo con contrato**: el flujo del producto (composición → contrato → ejecución con
>   criterios por unidad y reparación por niveles).
>
> Y se comparan: **si pasa los criterios** (los mismos comandos para los dos modos), **el retrabajo**
> (intentos y reintentos), **los tokens y el coste** (la traza ya existe, feature #10) y **el tiempo**.
>
> **El experimento es una herramienta, no un endpoint del producto.** Se ejecuta con un comando
> (`python -m scripts.ab_composicion`), escribe el informe en `progress/` y **no toca el producto**:
> ni endpoints, ni dominio, ni contrato HTTP, ni migraciones.
>
> **Fuera de alcance:** cambiar cualquier operación HTTP existente; añadir endpoints o schemas;
> tocar `domain/`, `application/` o `infrastructure/` de ningún módulo; añadir una migración;
> reimplementar la afinidad, la cobertura, la composición, la reparación o la persistencia; medir la
> calidad del código más allá de los criterios; y comparar contra un equipo mal compuesto (ablación).
>
> **Nota sobre lo que este experimento NO puede concluir:** la muestra es pequeña (seis tareas
> elegidas por nosotros), con un solo modelo, sin clasificador y sin la llamada que redacta el
> contrato. El `design.md` (§13) lo dice en voz alta y el propio informe lo repite; el veredicto se
> **deriva** de los números con una regla declarada, para que no se pueda adornar.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md`).

## El comando

## R1
CUANDO se ejecuta el comando del experimento, el sistema DEBE ejecutar cada tarea de las fixtures en
los dos modos y escribir el informe en `progress/`.

## R2
El sistema DEBE permitir limitar la ejecución a las tareas que indique la línea de comandos.

## R3
El sistema DEBE permitir repetir cada tarea el número de veces que indique la línea de comandos.

## R4
El sistema DEBE escribir el informe en el directorio que indique la línea de comandos, con `progress/`
por defecto.

## R5
El sistema DEBE ejecutarse sin PostgreSQL y sin arrancar la API: el equipo, el contrato y la ejecución
se guardan en una base SQLite en memoria.

## R6
El sistema DEBE ejecutar cada modo sobre un workspace propio, distinto del de la otra modalidad.

## El modo de un solo agente (sin contrato)

## R7
MIENTRAS se ejecute el modo de un solo agente, el sistema DEBE darle la tarea entera, todos los
ficheros de la tarea y ninguna interfaz declarada.

## R8
El sistema DEBE dar al modo de un solo agente el agente que la composición del producto asigna al
nivel `hard` de la tarea.

## R9
CUANDO el criterio de la tarea falle en el modo de un solo agente, el sistema DEBE reintentar con el
mismo agente y el log del criterio en el contexto.

## R10
SI la política de reparación del producto pidiera cambiar de agente ENTONCES el sistema DEBE parar el
modo de un solo agente y registrar el motivo de la parada.

## R11
SI el modo de un solo agente agotara el presupuesto de reintentos ENTONCES el sistema DEBE parar y
registrar el motivo de la parada.

## R12
SI la llamada al agente falla ENTONCES el sistema DEBE registrar el intento fallido con su motivo y no
reintentar.

## El modo de equipo con contrato

## R13
MIENTRAS se ejecute el modo de equipo con contrato, el sistema DEBE componer el equipo con la función
pura de composición del producto (`teams/domain/services/composition.py`).

## R14
El sistema DEBE construir el contrato del modo de equipo con las unidades, los artefactos, las
dependencias, las interfaces y los criterios declarados en la fixture de la tarea.

## R15
El sistema DEBE asignar cada unidad al miembro del equipo compuesto que cubre el nivel que la unidad
declara.

## R16
SI la composición de una tarea no cubre el nivel de alguna de sus unidades ENTONCES el sistema DEBE
parar con un mensaje que nombre la tarea y el nivel que falta.

## R17
El sistema DEBE ejecutar el contrato del modo de equipo con la tarea de fondo del producto
(`RunExecution`), con su reserva de artefactos y su reparación por niveles.

## La barra común (los mismos criterios para los dos modos)

## R18
El sistema DEBE juzgar los dos modos con los mismos comandos de criterio de la tarea.

## R19
CUANDO juzgue un modo, el sistema DEBE ejecutar los criterios de la tarea en el workspace de ese modo
con el verificador real del producto (`ShellCriterionVerifier`).

## R20
El sistema DEBE usar el mismo adaptador de agente del producto (`LlmAgentRunner`) en los dos modos.

## R21
El sistema NO DEBE llamar al clasificador de tareas ni a ningún otro adaptador de modelo fuera de los
dos modos.

## Las medidas

## R22
El sistema DEBE registrar por tarea y modo el número de intentos y el número de reintentos.

## R23
El sistema DEBE registrar por tarea y modo los tokens de entrada, los tokens de salida, el total y el
coste estimado.

## R24
El sistema DEBE registrar por tarea y modo el tiempo de pared del modo.

## R25
El sistema DEBE registrar por tarea y modo el resultado de cada criterio, con el log del criterio que
falle.

## R26
El sistema DEBE registrar por unidad del modo de equipo su estado, sus intentos y su motivo.

## R27
El sistema DEBE guardar las medidas en un informe legible y en un fichero de datos, con el mismo
contenido.

## R28
El sistema DEBE declarar en el informe el modelo, el formato de respuesta, la versión de las fixtures,
el precio del millón de tokens, el presupuesto de reintentos, la marca de tiempo del experimento, la
ruta de los workspaces y los criterios usados.

## El veredicto

## R29
El sistema DEBE derivar el veredicto de los números con la regla declarada: gana el modo que pasa los
criterios en más tareas.

## R30
CUANDO los dos modos pasen los criterios en el mismo número de tareas, el informe DEBE decir que
empatan.

## R31
CUANDO el modo de un solo agente pase los criterios en más tareas que el equipo, el informe DEBE decir
que gana el agente solo.

## R32
El sistema DEBE contar una tarea como pasada por un modo solo si ese modo pasa los criterios en todas
las repeticiones de esa tarea.

## R33
El informe DEBE incluir el detalle por tarea y el agregado de los dos modos.

## R34
El informe DEBE incluir una sección que declare los límites del experimento.

## La muestra

## R35
El sistema DEBE ejecutar al menos cuatro tareas de dificultad variada, cada una con sus unidades y sus
criterios declarados en las fixtures.

## R36
El sistema DEBE usar criterios que empiecen por un intérprete de la lista blanca del producto
(`execution/domain/services/criterion_policy.py`).

## Alcance y reutilización

## R37
El sistema NO DEBE cambiar el producto: ni los endpoints, ni el contrato HTTP, ni el dominio, ni las
migraciones.

## R38
MIENTRAS se ejecuten los tests del experimento, el sistema NO DEBE hacer llamadas de red ni lanzar
procesos.

## R39
El sistema NO DEBE reimplementar la afinidad, la cobertura, la composición, la reparación ni la
persistencia del producto: las usa.
