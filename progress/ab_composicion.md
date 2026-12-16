# A/B de composición: ¿gana el equipo con contrato a un solo agente?

La misma tarea, el mismo modelo y **los mismos criterios** en dos modos: (a) un solo agente sin contrato y (b) un equipo con contrato.

La muestra tiene **tareas pequeñas y una grande**: seis de una a tres unidades (donde un solo agente cabe entero en una llamada) y una de ocho unidades interdependientes con un criterio de extremo a extremo (donde no cabe). El resultado se da por separado para cada tamaño, porque la comparación que importa es la de la grande.

## Cabecera

- Modelo: `openai/gpt-4o-mini`
- URL del modelo: `https://openrouter.ai/api/v1`
- Formato de respuesta: `json_schema`
- Versión de las fixtures: `1`
- Precio del millón de tokens: 0.15
- Presupuesto de reintentos por unidad: 2
- Repeticiones por tarea y modo: 2
- Marca de tiempo del experimento: 2026-12-15T21:37:28.381557+00:00
- Workspaces: `/var/folders/zn/8zdchpwd167g2qwyjbhkbtsm0000gn/T/ab-composicion-7jxzu7w4`

## Qué se mide y con qué regla

- **Modo (a) `single_agent`**: un solo agente (el que la composición asigna al nivel `hard` de la tarea) recibe la tarea entera, todos sus ficheros y ninguna interfaz. Repara solo con N1 (el mismo agente y el log del criterio) y se para donde el producto cambiaría de agente.
- **Modo (b) `team_contract`**: el equipo compuesto por afinidad, el contrato con una unidad por artefacto, la reserva y entrega de artefactos y la reparación por niveles (N1 → N2 → N3), con el presupuesto por unidad.
- **Los dos modos se juzgan igual**: los mismos comandos de criterio de la tarea, ejecutados en el workspace de cada modo con el verificador real.
- **La ruta de los ficheros es la misma regla para los dos modos**: el contexto de cada unidad —y el de la tarea entera en el modo de un solo agente— dice que los ficheros son exactamente las rutas declaradas, relativas a la raíz del workspace y sin carpetas añadidas, y que cualquier otra ruta se rechaza. No es una ventaja de ninguno de los dos: quita una ambigüedad que no tiene que ver con la composición.
- **La regla del veredicto**: gana el modo que pasa los criterios en más tareas; si los dos pasan en las mismas, empatan.
- **Intentos** son llamadas al modelo; **reintentos** son los intentos que no son el original. El modo de equipo hace una llamada por unidad y el de un solo agente una por tarea, así que la cifra comparable del retrabajo es la de reintentos.
- **El presupuesto de reintentos es 2 por unidad** en los dos modos (el modo de un solo agente se para donde el producto cambiaría de agente). El **techo global** de la ejecución del equipo escala con el tamaño de la tarea (`max(6, 2 × unidades)`): es un seguro para que una tarea grande no se corte a mitad, no la regla que manda.

## Resultado por tarea y modo

| Tarea | Dificultad | Unidades | Modo | Ejecuciones pasadas | Criterios pasados | Intentos | Reintentos | Tokens | Coste | Tiempo (s) | Motivo del fallo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| suma | trivial | 1 | single_agent | 2/2 | 1.0/1 | 1.0 | 0.0 | 373.0 | 5.6e-05 | 1.248 | — |
| suma | trivial | 1 | team_contract | 2/2 | 1.0/1 | 1.0 | 0.0 | 349.0 | 5.2e-05 | 1.207 | — |
| calculadora | facil | 3 | single_agent | 2/2 | 1.0/1 | 1.0 | 0.0 | 571.0 | 8.6e-05 | 3.034 | — |
| calculadora | facil | 3 | team_contract | 2/2 | 1.0/1 | 3.0 | 0.0 | 1386.0 | 0.000208 | 5.665 | — |
| iban | media | 1 | single_agent | 2/2 | 2.0/2 | 1.5 | 0.5 | 877.0 | 0.000131 | 3.486 | — |
| iban | media | 1 | team_contract | 0/2 | 1.0/2 | 1.0 | 0.0 | 433.5 | 6.5e-05 | 1.899 | el criterio de la tarea falló (ver el log en el detalle) |
| notas | media | 2 | single_agent | 2/2 | 1.0/1 | 1.0 | 0.0 | 550.0 | 8.2e-05 | 2.82 | — |
| notas | media | 2 | team_contract | 2/2 | 1.0/1 | 2.0 | 0.0 | 906.5 | 0.000136 | 3.779 | — |
| login | dificil | 1 | single_agent | 2/2 | 1.0/1 | 1.0 | 0.0 | 636.5 | 9.5e-05 | 3.316 | — |
| login | dificil | 1 | team_contract | 2/2 | 1.0/1 | 1.0 | 0.0 | 458.0 | 6.9e-05 | 1.959 | — |
| csv | dificil | 3 | single_agent | 2/2 | 1.0/1 | 1.0 | 0.0 | 658.0 | 9.9e-05 | 3.024 | — |
| csv | dificil | 3 | team_contract | 0/2 | 0.0/1 | 5.0 | 2.0 | 2636.5 | 0.000396 | 7.303 | la unidad agotó sus reintentos |
| gestor | dificil | 8 | single_agent | 0/2 | 0.0/1 | 2.0 | 1.0 | 4760.0 | 0.000714 | 30.18 | el modo de un solo agente no tiene un segundo agente a quien cambiar |
| gestor | dificil | 8 | team_contract | 0/2 | 0.0/1 | 9.0 | 2.5 | 6818.5 | 0.001023 | 21.855 | el criterio de la tarea falló (ver el log en el detalle) · la unidad agotó sus reintentos |

«Criterios pasados» son los criterios de la tarea que pasó **ese** modo (media por ejecución): `sin ejecutar` significa que la ejecución no llegó a juzgarse, no que fallara.

> **Nota sobre los tokens**: 0 tokens con intentos: la llamada al modelo se hizo y el adaptador calcula su uso, pero lo pierde si la respuesta no se puede usar (una respuesta ilegible o un artefacto no declarado abortan la ejecución antes de contarlo). El gasto de esa llamada no está en la medida, así que un 0 de tokens no significa que no se pagara.

## Detalle por tarea y modo

El motivo de cada fallo y —en el modo de equipo— el estado, los intentos y el motivo de cada unidad, con el log de los criterios que fallaron.

### suma — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 373 tokens · coste 5.6e-05 · 1.208 s · ficheros escritos: sumar.py
  - Criterios:
    - pasa: `python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; assert sumar(-1, 1) == 0"`
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 373 tokens · coste 5.6e-05 · 1.289 s · ficheros escritos: sumar.py
  - Criterios:
    - pasa: `python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; assert sumar(-1, 1) == 0"`

### suma — `team_contract` (equipo con contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 349 tokens · coste 5.2e-05 · 1.243 s · ficheros escritos: sumar.py
  - Criterios:
    - pasa: `python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; assert sumar(-1, 1) == 0"`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 349 tokens · coste 5.2e-05 · 1.171 s · ficheros escritos: sumar.py
  - Criterios:
    - pasa: `python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; assert sumar(-1, 1) == 0"`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo

### calculadora — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 571 tokens · coste 8.6e-05 · 2.207 s · ficheros escritos: sumar_restar.py, multiplicar_dividir.py, calculadora.py
  - Criterios:
    - pasa: `python3 -c "from calculadora import sumar, restar, multiplicar, dividir; assert sumar(2, 3) == 5; assert restar(5, 2) == 3; assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"`
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 571 tokens · coste 8.6e-05 · 3.862 s · ficheros escritos: sumar_restar.py, multiplicar_dividir.py, calculadora.py
  - Criterios:
    - pasa: `python3 -c "from calculadora import sumar, restar, multiplicar, dividir; assert sumar(2, 3) == 5; assert restar(5, 2) == 3; assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"`

### calculadora — `team_contract` (equipo con contrato)

- **Ejecución 1**: **pasa** · 3 intentos · 0 reintentos · 1386 tokens · coste 0.000208 · 5.692 s · ficheros escritos: sumar_restar.py, multiplicar_dividir.py, calculadora.py
  - Criterios:
    - pasa: `python3 -c "from calculadora import sumar, restar, multiplicar, dividir; assert sumar(2, 3) == 5; assert restar(5, 2) == 3; assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo
    - `u2` · ag-2 · entregada · 1 intento · sin motivo
    - `u3` · ag-6 · entregada · 1 intento · sin motivo
- **Ejecución 2**: **pasa** · 3 intentos · 0 reintentos · 1386 tokens · coste 0.000208 · 5.639 s · ficheros escritos: sumar_restar.py, multiplicar_dividir.py, calculadora.py
  - Criterios:
    - pasa: `python3 -c "from calculadora import sumar, restar, multiplicar, dividir; assert sumar(2, 3) == 5; assert restar(5, 2) == 3; assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo
    - `u2` · ag-2 · entregada · 1 intento · sin motivo
    - `u3` · ag-6 · entregada · 1 intento · sin motivo

### iban — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 582 tokens · coste 8.7e-05 · 2.862 s · ficheros escritos: iban.py
  - Criterios:
    - pasa: `python3 -c "from iban import normalizar_iban; assert normalizar_iban('es91 2100 0418 4502 0005 1332') == 'ES9121000418450200051332'"`
    - pasa: `python3 -c "from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333')"`
- **Ejecución 2**: **pasa** · 2 intentos · 1 reintento · 1172 tokens · coste 0.000176 · 4.111 s · ficheros escritos: iban.py
  - Criterios:
    - pasa: `python3 -c "from iban import normalizar_iban; assert normalizar_iban('es91 2100 0418 4502 0005 1332') == 'ES9121000418450200051332'"`
    - pasa: `python3 -c "from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333')"`

### iban — `team_contract` (equipo con contrato)

- **Ejecución 1**: **fallida** · 1 intento · 0 reintentos · 433 tokens · coste 6.5e-05 · 1.931 s · ficheros escritos: iban.py
  - Criterios:
    - pasa: `python3 -c "from iban import normalizar_iban; assert normalizar_iban('es91 2100 0418 4502 0005 1332') == 'ES9121000418450200051332'"`
    - falla: `python3 -c "from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333')"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333') ^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ImportError: cannot import name 'iban_valido' from 'iban' (/private/var/folders/zn/8zdchpwd167g2qwyjbhkbtsm0000gn/T/ab-composicion-7jxzu7w4/iban/team_contract/r1/iban.py)`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo
- **Ejecución 2**: **fallida** · 1 intento · 0 reintentos · 434 tokens · coste 6.5e-05 · 1.867 s · ficheros escritos: iban.py
  - Criterios:
    - pasa: `python3 -c "from iban import normalizar_iban; assert normalizar_iban('es91 2100 0418 4502 0005 1332') == 'ES9121000418450200051332'"`
    - falla: `python3 -c "from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333')"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333') ^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ImportError: cannot import name 'iban_valido' from 'iban' (/private/var/folders/zn/8zdchpwd167g2qwyjbhkbtsm0000gn/T/ab-composicion-7jxzu7w4/iban/team_contract/r2/iban.py)`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo

### notas — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 550 tokens · coste 8.2e-05 · 2.715 s · ficheros escritos: estadisticas.py, informe.py
  - Criterios:
    - pasa: `python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); assert '7' in texto and '7.0' in texto"`
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 550 tokens · coste 8.2e-05 · 2.926 s · ficheros escritos: estadisticas.py, informe.py
  - Criterios:
    - pasa: `python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); assert '7' in texto and '7.0' in texto"`

### notas — `team_contract` (equipo con contrato)

- **Ejecución 1**: **pasa** · 2 intentos · 0 reintentos · 903 tokens · coste 0.000135 · 3.615 s · ficheros escritos: estadisticas.py, informe.py
  - Criterios:
    - pasa: `python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); assert '7' in texto and '7.0' in texto"`
  - Unidades:
    - `u1` · ag-2 · entregada · 1 intento · sin motivo
    - `u2` · ag-6 · entregada · 1 intento · sin motivo
- **Ejecución 2**: **pasa** · 2 intentos · 0 reintentos · 910 tokens · coste 0.000137 · 3.944 s · ficheros escritos: estadisticas.py, informe.py
  - Criterios:
    - pasa: `python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); assert '7' in texto and '7.0' in texto"`
  - Unidades:
    - `u1` · ag-2 · entregada · 1 intento · sin motivo
    - `u2` · ag-6 · entregada · 1 intento · sin motivo

### login — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 651 tokens · coste 9.8e-05 · 3.589 s · ficheros escritos: auth.py
  - Criterios:
    - pasa: `python3 -c "from auth import hash_password, verify_password, register; h = hash_password('secreta123'); assert h != 'secreta123'; assert verify_password('secreta123', h); assert not verify_password('otra', h); usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False"`
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 622 tokens · coste 9.3e-05 · 3.044 s · ficheros escritos: auth.py
  - Criterios:
    - pasa: `python3 -c "from auth import hash_password, verify_password, register; h = hash_password('secreta123'); assert h != 'secreta123'; assert verify_password('secreta123', h); assert not verify_password('otra', h); usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False"`

### login — `team_contract` (equipo con contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 457 tokens · coste 6.9e-05 · 2.066 s · ficheros escritos: auth.py
  - Criterios:
    - pasa: `python3 -c "from auth import hash_password, verify_password, register; h = hash_password('secreta123'); assert h != 'secreta123'; assert verify_password('secreta123', h); assert not verify_password('otra', h); usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False"`
  - Unidades:
    - `u1` · ag-4 · entregada · 1 intento · sin motivo
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 459 tokens · coste 6.9e-05 · 1.852 s · ficheros escritos: auth.py
  - Criterios:
    - pasa: `python3 -c "from auth import hash_password, verify_password, register; h = hash_password('secreta123'); assert h != 'secreta123'; assert verify_password('secreta123', h); assert not verify_password('otra', h); usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False"`
  - Unidades:
    - `u1` · ag-4 · entregada · 1 intento · sin motivo

### csv — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **pasa** · 1 intento · 0 reintentos · 658 tokens · coste 9.9e-05 · 2.923 s · ficheros escritos: parser.py, agregado.py, render.py
  - Criterios:
    - pasa: `python3 -c "from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')"`
- **Ejecución 2**: **pasa** · 1 intento · 0 reintentos · 658 tokens · coste 9.9e-05 · 3.125 s · ficheros escritos: parser.py, agregado.py, render.py
  - Criterios:
    - pasa: `python3 -c "from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')"`

### csv — `team_contract` (equipo con contrato)

- **Ejecución 1**: **fallida** · 5 intentos · 2 reintentos · 2637 tokens · coste 0.000396 · 7.414 s · ficheros escritos: parser.py, agregado.py, render.py
  - Criterios:
    - falla: `python3 -c "from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17') ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~…[recortado: 441 caracteres]`
  - Unidades:
    - `u1` · ag-3 · entregada · 1 intento · sin motivo
    - `u2` · ag-5 · entregada · 1 intento · sin motivo
    - `u3` · ag-2 · escalada · 3 intentos · motivo: la unidad agotó sus reintentos
- **Ejecución 2**: **fallida** · 5 intentos · 2 reintentos · 2636 tokens · coste 0.000395 · 7.191 s · ficheros escritos: parser.py, agregado.py, render.py
  - Criterios:
    - falla: `python3 -c "from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17') ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~…[recortado: 441 caracteres]`
  - Unidades:
    - `u1` · ag-3 · entregada · 1 intento · sin motivo
    - `u2` · ag-5 · entregada · 1 intento · sin motivo
    - `u3` · ag-2 · escalada · 3 intentos · motivo: la unidad agotó sus reintentos

### gestor — `single_agent` (un solo agente, sin contrato)

- **Ejecución 1**: **fallida** · 2 intentos · 1 reintento · 4760 tokens · coste 0.000714 · 29.906 s · ficheros escritos: modelos.py, validacion.py, almacen.py, filtros.py, informe.py, exportador.py, servicio.py, cli.py
  - Motivo: `el modo de un solo agente no tiene un segundo agente a quien cambiar`
  - Criterios:
    - falla: `python3 -c "import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alta') == [a]; assert json.loads(a_json(s.pendientes()))[0]['titulo'] == 'comprar pan'; assert s.completar(a.id) is True; assert len(s.pendientes()) == 1; assert 'vencidas' in s.resumen().lower()"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alt…[recortado: 866 caracteres]`
- **Ejecución 2**: **fallida** · 2 intentos · 1 reintento · 4760 tokens · coste 0.000714 · 30.455 s · ficheros escritos: modelos.py, validacion.py, almacen.py, filtros.py, informe.py, exportador.py, servicio.py, cli.py
  - Motivo: `el modo de un solo agente no tiene un segundo agente a quien cambiar`
  - Criterios:
    - falla: `python3 -c "import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alta') == [a]; assert json.loads(a_json(s.pendientes()))[0]['titulo'] == 'comprar pan'; assert s.completar(a.id) is True; assert len(s.pendientes()) == 1; assert 'vencidas' in s.resumen().lower()"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alt…[recortado: 1110 caracteres]`

### gestor — `team_contract` (equipo con contrato)

- **Ejecución 1**: **fallida** · 11 intentos · 3 reintentos · 8439 tokens · coste 0.001266 · 28.016 s · ficheros escritos: modelos.py, validacion.py, almacen.py, filtros.py, informe.py, exportador.py, servicio.py, cli.py
  - Criterios:
    - falla: `python3 -c "import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alta') == [a]; assert json.loads(a_json(s.pendientes()))[0]['titulo'] == 'comprar pan'; assert s.completar(a.id) is True; assert len(s.pendientes()) == 1; assert 'vencidas' in s.resumen().lower()"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alt…[recortado: 641 caracteres]`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo
    - `u2` · ag-2 · entregada · 1 intento · sin motivo
    - `u3` · ag-1 · entregada · 1 intento · sin motivo
    - `u4` · ag-2 · entregada · 1 intento · sin motivo
    - `u5` · ag-1 · entregada · 3 intentos · sin motivo
    - `u6` · ag-6 · entregada · 1 intento · sin motivo
    - `u7` · ag-1 · entregada · 2 intentos · sin motivo
    - `u8` · ag-2 · entregada · 1 intento · sin motivo
- **Ejecución 2**: **fallida** · 7 intentos · 2 reintentos · 5198 tokens · coste 0.00078 · 15.694 s · ficheros escritos: modelos.py, validacion.py, almacen.py, filtros.py, informe.py
  - Criterios:
    - falla: `python3 -c "import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alta') == [a]; assert json.loads(a_json(s.pendientes()))[0]['titulo'] == 'comprar pan'; assert s.completar(a.id) is True; assert len(s.pendientes()) == 1; assert 'vencidas' in s.resumen().lower()"`
      - Log: `Traceback (most recent call last): File "<string>", line 1, in <module> import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alt…[recortado: 670 caracteres]`
  - Unidades:
    - `u1` · ag-1 · entregada · 1 intento · sin motivo
    - `u2` · ag-2 · entregada · 1 intento · sin motivo
    - `u3` · ag-1 · entregada · 1 intento · sin motivo
    - `u4` · ag-2 · entregada · 1 intento · sin motivo
    - `u5` · ag-1 · escalada · 3 intentos · motivo: la unidad agotó sus reintentos

## Agregado

| Modo | Tareas | Tareas pasadas | Ejecuciones | Ejecuciones pasadas | Intentos (media) | Reintentos (media) | Tokens (media) | Coste (media) | Tiempo (media, s) |
|---|---|---|---|---|---|---|---|---|---|
| single_agent | 7 | 6 | 14 | 12 | 1.214 | 0.214 | 1203.643 | 0.000181 | 6.73 |
| team_contract | 7 | 4 | 14 | 8 | 3.143 | 0.643 | 1855.429 | 0.000278 | 6.238 |

## Veredicto

**Gana el agente solo: pasa los criterios en 6 de 7 tareas, frente a 4 de 7 del equipo con contrato.**

(Regla: gana el modo que pasa los criterios en más tareas; si los dos pasan en las mismas, empatan.)

El veredicto es sobre pasar los criterios. El coste, el retrabajo y el tiempo se leen en las tablas de arriba y no cambian el ganador: un empate no se rompe con ellos.

## Resultado por tamaño de tarea

El tamaño lo declara cada fixture: `pequena` (una a tres unidades, donde un solo agente cabe entero en una llamada) y `grande` (ocho unidades interdependientes, donde tiene que producir todos los ficheros coherentes de una vez). **La comparación que importa para la hipótesis del producto es la de la tarea grande**; el veredicto de arriba es sobre todas las tareas juntas. Cada frase de abajo sale de la misma regla declarada, aplicada al subconjunto.

| Tamaño | Modo | Tareas | Tareas pasadas | Ejecuciones pasadas | Intentos (media) | Reintentos (media) | Tokens (media) | Coste (media) | Tiempo (media, s) |
|---|---|---|---|---|---|---|---|---|---|
| pequena | single_agent | 6 | 6 | 12/12 | 1.083 | 0.083 | 610.917 | 9.2e-05 | 2.822 |
| pequena | team_contract | 6 | 4 | 8/12 | 2.167 | 0.333 | 1028.25 | 0.000154 | 3.635 |
| grande | single_agent | 1 | 0 | 0/2 | 2.0 | 1.0 | 4760.0 | 0.000714 | 30.18 |
| grande | team_contract | 1 | 0 | 0/2 | 9.0 | 2.5 | 6818.5 | 0.001023 | 21.855 |

- **`pequena`** (6 tareas, 1–3 unidades): Gana el agente solo: pasa los criterios en 6 de 6 tareas, frente a 4 de 6 del equipo con contrato.
- **`grande`** (1 tarea, 8 unidades): Empatan: los dos modos pasan los criterios en 0 de 1 tareas.

## Lo que este experimento NO puede concluir

1. La muestra es pequeña y la elegimos nosotros: seis tareas de juguete escritas por las mismas personas que creen en el producto. No son una muestra representativa de trabajo real y el sesgo de selección es inevitable. Un resultado favorable no demuestra que el producto sirva para trabajo de verdad; uno desfavorable sí es una señal en contra.
2. Un solo modelo y una sola temperatura: todo se mide con el modelo configurado (temperature: 0). Otro modelo (más grande, más pequeño o local) puede repartirse el trabajo de otra manera: el resultado no se extrapola.
3. Una sola ejecución por tarea por defecto: el modelo no es determinista ni a temperatura 0, así que con una repetición cada celda de la tabla es una anécdota, no una distribución. Las repeticiones existen para ampliarla y el informe dice cuántas se hicieron.
4. El experimento no mide la calidad del código, solo si pasa los criterios: un modo puede pasar con un código peor y otro fallar con un código mejor. La barra son los comandos de la tarea, no una revisión.
5. No aísla qué parte del modo de equipo gana: el modo de equipo es composición, reparto por unidades, propiedad de artefactos, interfaces, criterios por unidad y reparación por niveles, todo junto. Si gana, este experimento no dice que lo que gana sea el grafo de afinidad; aislarlo pide una ablación que no está en esta feature.
6. El coste del modo de equipo está subestimado: no incluye la llamada al modelo que redacta el contrato ni la del clasificador (la tarea llega ya clasificada en la fixture). En producción las dos existen y las paga el equipo.
7. El modo de un solo agente está medido en su mejor versión: recibe al mejor agente para el nivel hard, todos los ficheros de la tarea y la barra común como contexto de reparación. Si el equipo gana aun así, la victoria es creíble; si el equipo pierde, hay que mirar si es por el reparto o por el contexto que le falta.
8. El coste es una estimación, no una factura: son los tokens que reporta el proveedor (o su estimación conservadora) multiplicados por el precio del millón de tokens. Una llamada que falla no aporta uso y por tanto no suma gasto, ni en un modo ni en el otro.
9. No se mide el tiempo humano (escribir la tarea, validar el borrador del contrato, leer el informe) ni el tiempo de espera percibido: el tiempo es el de pared del modo, con el modelo respondiendo en serie.
10. El experimento mide también si el agente respeta la lista de ficheros, no solo si la composición ayuda: si el contexto deja la ruta ambigua, un modo puede fallar por escribir en una carpeta que no toca (p. ej. `src/`) en vez de por estar solo o por el reparto, y esa convención de rutas pasa a ser la variable que decide el resultado. En esta versión el contexto de LOS DOS modos dice explícitamente que los ficheros son exactamente las rutas declaradas, relativas a la raíz del workspace y sin carpetas añadidas, y que cualquier otra ruta se rechaza; aun así, mientras el agente pueda desviarse, la medida mezcla las dos cosas.

## Trazabilidad

- Datos en crudo: `ab_composicion.json`
- Workspaces: `/var/folders/zn/8zdchpwd167g2qwyjbhkbtsm0000gn/T/ab-composicion-7jxzu7w4`
- Versión de las fixtures: `1`
- Criterios usados:
  - `suma`:
    - `python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; assert sumar(-1, 1) == 0"`
  - `calculadora`:
    - `python3 -c "from calculadora import sumar, restar, multiplicar, dividir; assert sumar(2, 3) == 5; assert restar(5, 2) == 3; assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"`
  - `iban`:
    - `python3 -c "from iban import normalizar_iban; assert normalizar_iban('es91 2100 0418 4502 0005 1332') == 'ES9121000418450200051332'"`
    - `python3 -c "from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333')"`
  - `notas`:
    - `python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); assert '7' in texto and '7.0' in texto"`
  - `login`:
    - `python3 -c "from auth import hash_password, verify_password, register; h = hash_password('secreta123'); assert h != 'secreta123'; assert verify_password('secreta123', h); assert not verify_password('otra', h); usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False"`
  - `csv`:
    - `python3 -c "from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')"`
  - `gestor`:
    - `python3 -c "import json; from servicio import Servicio; from filtros import por_prioridad; from exportador import a_json; s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; assert len(s.pendientes()) == 2; assert por_prioridad(s.pendientes(), 'alta') == [a]; assert json.loads(a_json(s.pendientes()))[0]['titulo'] == 'comprar pan'; assert s.completar(a.id) is True; assert len(s.pendientes()) == 1; assert 'vencidas' in s.resumen().lower()"`
