# Estado actual

## Feature en curso
15 — ab-composicion

## Plan
Tasks T1..T26 de specs/ab-composicion/tasks.md — **las 26 marcadas `[x]`**

## Notas
- **Cuarta vuelta (esta sesión):** el leader leyó el informe (ganaba el agente solo en todo) y pidió
  una **tarea grande** para probar su hipótesis (las seis tareas eran demasiado pequeñas). Hecho:
  - Fixture nueva `gestor`: **8 unidades interdependientes** en árbol (`modelos`, `validacion`,
    `almacen`, `filtros`, `informe`, `exportador`, `servicio`, `cli`), criterio por unidad, 11
    interfaces y **un criterio de extremo a extremo** desde la fachada. Las seis pequeñas siguen.
  - Barra validada con una **implementación de referencia** fuera del repo: los 9 criterios pasan.
  - Interfaces de la tarea grande completadas (parámetros, tipos de vuelta y valores del dominio):
    el contrato es el único canal de la unidad hacia sus vecinas.
  - **Techo global de reintentos escalado** con el tamaño (`max(6, 2 × unidades)`); el presupuesto
    por unidad sigue siendo 2 y es el que manda.
  - Informe con **resultado por tamaño** (sección en el Markdown y `by_size` en el JSON).
  - **Relanzado el experimento completo** (`--repeats 2`, 28 ejecuciones, 42 827 tokens,
    0.006425 USD, 3:01). **Resultado real: gana el agente solo 6 de 7**; por tamaño: pequeñas 6/6 vs
    4/6, y **la grande empata (0 de 1 cada uno): la hipótesis no se confirma**.
- Tercera vuelta: ambigüedad de rutas quitada en los dos modos (`WORKSPACE_PATH_RULE`).
- Segunda vuelta: los 4 cambios del reviewer (informe que explica cada fallo, celda de criterios por
  modo y con «sin ejecutar», aviso de 0 tokens, constante duplicada).
- Trazabilidad `R<n> → test`, desvíos y las cuatro vueltas: `progress/impl_ab-composicion.md`.
- Suite: 788 → 853 tests. `./init.sh` verde, `ruff check src tests alembic scripts/ab_composicion`
  limpio, `alembic check` = 0, `tests/layout/` verde, nada del producto tocado (`openapi.yaml` con
  el mismo md5 que dejó el reviewer: `13e108bb6a965b1f3962eec842da0e69`).
- Feature **no** marcada `done` y **sin** `git commit` (los cierran el leader/reviewer).
