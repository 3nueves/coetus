# Estado actual

## Feature en curso
16 — tablero

## Plan
Tasks T1..T37 de specs/tablero/tasks.md

## Notas
- Baseline: `./init.sh` verde, 864 tests.
- Spec aprobado (`specs/tablero/`): R1..R43, 37 tasks. Implementación en curso.
- Rutas `GET /tablero` y `GET /tablero/parcial` fuera de `/api/v1` y con
  `include_in_schema=False`: `openapi.yaml` no cambia.
- El tablero lee (dos queries) y no muta; sin migración ni dependencias nuevas.
