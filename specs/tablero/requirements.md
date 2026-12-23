# Requirements — Feature #16 `tablero`

> La **pantalla 2** del diseño (`docs/proyecto-coetus.md` §4.1): hoy se puede lanzar una ejecución
> (`POST /api/v1/executions`) y consultarla una a una (`GET /api/v1/executions/{id}`), pero no hay
> ninguna forma de **ver el conjunto**: ni qué ejecuciones hay, ni cómo va cada unidad mientras corre,
> ni cuánto se ha gastado. La única manera de mirar es pegar un `uuid` en un cliente HTTP.
>
> Esta feature sirve **una página HTML desde la propia API**: `GET /tablero`. Muestra las ejecuciones
> recientes con sus unidades (cada una con el título que declara su contrato), su estado, su motivo,
> sus intentos, su log del criterio y su gasto, y se refresca sola. **Sin frontend aparte**: HTML, CSS
> y JavaScript servidos por FastAPI, sin build y sin dependencias nuevas.
>
> El tablero **lee, no muta**: no crea ni cambia ejecuciones, unidades ni artefactos. El **contrato HTTP
> existente no cambia**: las rutas del tablero viven fuera de `/api/v1` y fuera del esquema OpenAPI, y
> `openapi.yaml` queda **byte a byte igual**.
>
> **En alcance desde la aprobación:** los **títulos de las unidades**. No viven en la ejecución sino en
> el contrato (`UnitResult.title`), así que el tablero hace una segunda lectura —una sola para todos
> los contratos de la página— además de la de las ejecuciones (R40–R43). Los **estados** del contrato
> (`pendiente`/`entregada` de sus unidades y `libre`/`reservado`/`entregado` de sus artefactos) siguen
> **fuera**: el tablero cuenta ejecuciones y el estado que enseña es el del resultado, no el del
> contrato.
>
> **Fuera de alcance:** escribir o lanzar ejecuciones desde el tablero, gráficas o históricos, los
> estados y los artefactos del **contrato**, autenticación de la página (es una lectura, y las lecturas
> están abiertas por la #12), elegir `workspace` o contrato desde la página, y cualquier cambio de
> rutas, métodos o campos del contrato JSON.
>
> Notación **EARS**. Cada `R<n>` es verificable por al menos un test concreto (ver `tasks.md` y la
> tabla de trazabilidad de `design.md` §11).

## Dónde vive el tablero y qué no se toca

## R1
CUANDO el cliente pida `GET /tablero`, el sistema DEBE responder `200` con la cabecera
`Content-Type: text/html`.

## R2
El sistema DEBE registrar las rutas del tablero fuera del prefijo `/api/v1`.

## R3
El sistema DEBE declarar las rutas del tablero fuera del esquema OpenAPI de la aplicación.

## R4
El sistema NO DEBE cambiar ninguna ruta, ningún método ni ningún campo del contrato JSON existente.

## R5
CUANDO se regenere `openapi.yaml` con `scripts/export_openapi.py`, el sistema DEBE producir un fichero
idéntico al que ya está en el repositorio.

## R6
El sistema DEBE servir el tablero con su CSS y su JavaScript dentro del propio HTML, sin referenciar
ningún recurso externo ni ningún fichero suelto.

## R7
El sistema NO DEBE añadir ninguna dependencia nueva de frontend ni de plantillas: el HTML se construye
con la biblioteca estándar de Python y FastAPI.

## R8
El sistema NO DEBE llamar a ningún modelo ni lanzar ningún proceso para servir el tablero.

## Qué pinta: las ejecuciones y sus unidades

## R9
CUANDO el cliente pida `GET /tablero`, el sistema DEBE incluir una entrada por cada ejecución devuelta
por la consulta, ordenadas de la más reciente a la más antigua.

## R10
CUANDO la petición no indique el parámetro `limit`, el sistema DEBE limitar el listado a las 20
ejecuciones más recientes.

## R11
CUANDO la petición indique el parámetro `limit`, el sistema DEBE acotarlo al rango de 1 a 100 y usarlo
como tamaño del listado.

## R12
SI el parámetro `limit` no es un número entero válido ENTONCES el sistema DEBE usar el valor por
defecto sin devolver un error.

## R13
SI no hay ninguna ejecución ENTONCES el sistema DEBE responder `200` con la página del tablero y un
aviso de que no hay ejecuciones.

## R14
El sistema DEBE mostrar de cada ejecución su identificador, su contrato, su workspace, su estado, su
fecha de creación y su fecha de fin cuando la tenga.

## R15
El sistema DEBE mostrar de cada ejecución todas las unidades de su plan, no solo las unidades que ya
tienen resultado.

## R16
CUANDO una unidad del plan todavía no tenga resultado, el sistema DEBE mostrar su estado como
`pendiente`.

## R17
El sistema DEBE mostrar el estado del resultado de cada unidad con el mismo valor que devuelve la API
(`entregada`, `fallida` o `escalada`).

## R18
CUANDO una unidad tenga un motivo, el sistema DEBE mostrarlo.

## R19
El sistema NO DEBE escribir el literal `None` en ninguna parte del HTML.

## R20
El sistema DEBE mostrar de cada unidad cuántos intentos tuvo.

## R21
El sistema DEBE mostrar de cada intento su nivel, su agente y si pasó o falló.

## R22
El sistema DEBE mostrar el log del criterio de cada unidad que tenga resultado y el log del criterio
de cada uno de sus intentos.

## R23
El sistema DEBE mostrar de cada ejecución y de cada unidad los tokens consumidos.

## R24
CUANDO haya coste estimado, el sistema DEBE mostrarlo en su ejecución y en su unidad.

## R25
CUANDO no haya coste estimado, el sistema NO DEBE mostrar ninguna cifra de coste.

## Los marcadores del HTML

## R26
El sistema DEBE marcar cada ejecución del HTML con su identificador, su estado y sus tokens en los
atributos `data-execution-id`, `data-execution-status` y `data-execution-tokens`, y con
`data-execution-cost` cuando tenga coste estimado.

## R27
El sistema DEBE marcar cada unidad del HTML con su identificador, su estado, su número de intentos y
sus tokens en los atributos `data-unit-id`, `data-unit-status`, `data-unit-attempts` y
`data-unit-tokens`, y con `data-unit-cost` cuando tenga coste estimado.

## R28
El sistema DEBE marcar cada intento del HTML con su nivel en el atributo `data-level`.

## Seguridad

## R29
El sistema DEBE escapar el motivo, el log del criterio y cualquier otro texto de la ejecución antes de
escribirlo en el HTML.

## El auto-refresco

## R30
CUANDO se sirva `GET /tablero`, el sistema DEBE incluir en la página el JavaScript que consulta
`GET /tablero/parcial` cada pocos segundos y reemplaza el contenido del tablero sin recargar la
página.

## R31
CUANDO se sirva `GET /tablero`, el sistema DEBE incluir un respaldo sin JavaScript que también
actualice el tablero (un `meta` de refresco dentro de `noscript`).

## R32
CUANDO el cliente pida `GET /tablero/parcial`, el sistema DEBE responder `200` con el mismo contenido
de tablero que `GET /tablero`, sin la página completa.

## R33
El sistema NO DEBE permitir el almacenamiento en caché de las respuestas del tablero.

## R34
CUANDO cambie el estado de una ejecución entre dos consultas, el sistema DEBE reflejar el estado nuevo
en la siguiente respuesta del tablero.

## Solo lectura y capas

## R35
El router del tablero NO DEBE declarar ningún método distinto de `GET`.

## R36
MIENTRAS se sirva el tablero, el sistema NO DEBE crear, modificar ni borrar ejecuciones, unidades ni
artefactos.

## R37
El sistema DEBE leer las ejecuciones que pinta a través de un caso de uso de la capa de aplicación.

## R38
El módulo de las rutas del tablero NO DEBE importar repositorios ni adaptadores.

## R39
El sistema DEBE exponer la lectura de las ejecuciones recientes como un método nuevo del puerto
`ExecutionRepository`.

## Los títulos de las unidades (ampliación aprobada)

## R40
El sistema DEBE mostrar de cada unidad el título que su contrato declara para ella.

## R41
SI el título de una unidad no estuviera disponible ENTONCES el sistema DEBE mostrar el identificador de
la unidad en lugar del título.

## R42
El sistema DEBE marcar el título de cada unidad del HTML en el atributo `data-unit-title`.

## R43
El sistema DEBE leer los títulos de las unidades de todos los contratos del tablero a través de un caso
de uso que los resuelva con una sola consulta al repositorio de contratos.
