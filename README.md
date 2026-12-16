# Coetus

**Orquestador de equipos de agentes por afinidad de arquetipos.**

Escribes qué quieres conseguir en una frase. Coetus deduce el perfil que necesita esa tarea, compone el equipo de agentes que mejor encaja y explica por qué. Todo el arranque es **programático**: el modelo solo entra a entender la frase (y, más adelante, a escribir código).

La idea viene de **eklegein**: arquetipos con tres niveles (`hard`, `medium`, `soft`), grafo de relaciones y pesos de afinidad.

## Documentación

| Documento | Qué contiene |
|---|---|
| [`docs/proyecto-coetus.md`](docs/proyecto-coetus.md) | El producto: problema, decisiones, los 6 pasos de diseño y la competencia |
| [`docs/diagramas.md`](docs/diagramas.md) | Los actores, el flujo completo, los estados y la rectificación (diagramas) |
| [`docs/architecture.md`](docs/architecture.md) | El estándar arquitectónico (Clean Architecture modular + CQRS) |
| [`docs/conventions.md`](docs/conventions.md) | Convenciones de código |
| [`docs/tech_stack.md`](docs/tech_stack.md) | Herramientas y versiones |
| [`docs/verification.md`](docs/verification.md) | Cómo se verifica |
| [`CHECKPOINTS.md`](CHECKPOINTS.md) | Criterios objetivos de cierre |

## Flujo de trabajo (SDD)

1. `./init.sh` al empezar la sesión.
2. La feature en curso vive en `feature_list.json` y su spec en `specs/<name>/`.
3. **Sin spec aprobada no se implementa.**
4. Al cerrar: tests en verde, `init.sh` limpio y evidencia en `progress/impl_<name>.md`.

## Arranque rápido

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
docker compose up -d postgres
alembic upgrade head

python -m uvicorn coetus.main:app --reload --port 8089
```
