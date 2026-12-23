"""Render puro del tablero: la página, su fragmento y el CSS/JS inline."""
import html
from collections.abc import Mapping, Sequence
from datetime import datetime

from coetus.execution.application.dtos.execution_dto import ExecutionDTO, UnitAttemptDTO
from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO

REFRESH_SECONDS = 3
PENDING_LABEL = "pendiente"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
COST_DECIMALS = 6

CSS = """
    :root { color-scheme: light dark; }
    body { font-family: system-ui, sans-serif; margin: 2rem; line-height: 1.4; }
    h1 { margin-bottom: 0.5rem; }
    .ejecucion { border: 1px solid currentColor; border-radius: 8px; padding: 1rem; margin: 1rem 0; }
    .ejecucion h2 { margin: 0 0 0.25rem; font-size: 1.1rem; }
    .ejecucion h2 small { opacity: 0.7; font-weight: normal; }
    .meta, .gasto { margin: 0.15rem 0; opacity: 0.8; font-size: 0.9rem; }
    .unidades { list-style: none; padding-left: 0; margin: 0.5rem 0 0; }
    .unidad { border-left: 3px solid currentColor; padding: 0.4rem 0.6rem; margin: 0.4rem 0; }
    .unidad .titulo { font-weight: bold; }
    .unidad .estado, .unidad .intentos, .unidad .motivo { margin-left: 0.5rem; font-size: 0.9rem; }
    .unidad .gasto-unidad { display: block; font-size: 0.85rem; opacity: 0.8; }
    .intentos { list-style: none; padding-left: 0.75rem; font-size: 0.9rem; }
    .intento { margin: 0.25rem 0; }
    .log-criterio { white-space: pre-wrap; background: rgba(128, 128, 128, 0.15); padding: 0.4rem;
        border-radius: 4px; font-size: 0.85rem; overflow-x: auto; }
    .vacio { opacity: 0.8; }
"""

SCRIPT = """
    const REFRESCO_MS = __REFRESH_MS__;
    async function refrescar() {
      const respuesta = await fetch("/tablero/parcial", { cache: "no-store" });
      document.getElementById("tablero").innerHTML = await respuesta.text();
    }
    setInterval(refrescar, REFRESCO_MS);
"""


def parse_limit(raw: str | None) -> int | None:
    """Convierte el parámetro `limit` de la URL en un entero; sin número válido, None."""
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def index_titles(unit_titles: Sequence[UnitTitleDTO]) -> dict[str, dict[str, str]]:
    """Agrupa los títulos por contrato y unidad: {contract_id: {unit_id: title}}."""
    index: dict[str, dict[str, str]] = {}
    for item in unit_titles:
        index.setdefault(item.contract_id, {})[item.unit_id] = item.title
    return index


def render_board(
    executions: list[ExecutionDTO],
    titles: Mapping[str, Mapping[str, str]],
) -> str:
    """Devuelve el fragmento HTML del tablero: las ejecuciones y todas sus unidades."""
    if not executions:
        return (
            '<section class="ejecuciones">\n'
            '  <p class="vacio">No hay ejecuciones todavía.</p>\n'
            "</section>"
        )
    articles = "\n".join(_render_execution(execution, titles) for execution in executions)
    return f'<section class="ejecuciones">\n{articles}\n</section>'


def render_page(
    executions: list[ExecutionDTO],
    titles: Mapping[str, Mapping[str, str]],
) -> str:
    """Devuelve la página completa: el tablero, su CSS, su JS y el respaldo sin JavaScript."""
    board = render_board(executions, titles)
    script = SCRIPT.replace("__REFRESH_MS__", str(REFRESH_SECONDS * 1000))
    return (
        "<!DOCTYPE html>\n"
        '<html lang="es">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        "  <title>Tablero — coetus</title>\n"
        f"  <style>{CSS}  </style>\n"
        "</head>\n"
        "<body>\n"
        "  <h1>Tablero</h1>\n"
        '  <div id="tablero">\n'
        f"{board}\n"
        "  </div>\n"
        f'  <noscript><meta http-equiv="refresh" content="{REFRESH_SECONDS}"></noscript>\n'
        f"  <script>{script}  </script>\n"
        "</body>\n"
        "</html>\n"
    )


def _render_execution(
    execution: ExecutionDTO,
    titles: Mapping[str, Mapping[str, str]],
) -> str:
    """Pinta una ejecución: su cabecera, su gasto y cada unidad de su plan."""
    attrs = [
        f'data-execution-id="{_esc(execution.execution_id)}"',
        f'data-execution-status="{_esc(execution.status)}"',
        f'data-execution-tokens="{execution.tokens.total}"',
    ]
    if execution.estimated_cost is not None:
        attrs.append(f'data-execution-cost="{_format_cost(execution.estimated_cost)}"')
    outcomes = {outcome.unit_id: outcome for outcome in execution.outcomes}
    units = "\n".join(
        _render_unit(execution, unit_id, titles, outcomes.get(unit_id))
        for unit_id in execution.unit_ids
    )
    return (
        f'  <article class="ejecucion" {" ".join(attrs)}>\n'
        f"    <h2>{_esc(execution.execution_id)} <small>{_esc(execution.status)}</small></h2>\n"
        f'    <p class="meta">contrato {_esc(execution.contract_id)} · '
        f"workspace {_esc(execution.workspace)} · "
        f"creada {_esc(_format_when(execution.created_at))} · "
        f"fin {_esc(_format_when(execution.finished_at))}</p>\n"
        f'    <p class="gasto">{_execution_spend(execution)}</p>\n'
        f'    <ol class="unidades">\n{units}\n    </ol>\n'
        f"  </article>"
    )


def _render_unit(
    execution: ExecutionDTO,
    unit_id: str,
    titles: Mapping[str, Mapping[str, str]],
    outcome,
) -> str:
    """Pinta una unidad del plan: su título, su estado y, si la tiene, su evidencia."""
    title = titles.get(execution.contract_id, {}).get(unit_id) or unit_id
    if outcome is None:
        return (
            f'      <li class="unidad" data-unit-id="{_esc(unit_id)}" '
            f'data-unit-title="{_esc(title)}" data-unit-status="{PENDING_LABEL}" '
            f'data-unit-attempts="0" data-unit-tokens="0">\n'
            f'        <span class="titulo">{_esc(title)}</span>\n'
            f'        <span class="estado">{PENDING_LABEL}</span>\n'
            f"      </li>"
        )
    attrs = [
        f'data-unit-id="{_esc(unit_id)}"',
        f'data-unit-title="{_esc(title)}"',
        f'data-unit-status="{_esc(outcome.status)}"',
        f'data-unit-attempts="{len(outcome.attempts)}"',
        f'data-unit-tokens="{outcome.tokens.total}"',
    ]
    if outcome.estimated_cost is not None:
        attrs.append(f'data-unit-cost="{_format_cost(outcome.estimated_cost)}"')
    lines = [
        f'      <li class="unidad" {" ".join(attrs)}>',
        f'        <span class="titulo">{_esc(title)}</span>',
        f'        <span class="estado">{_esc(outcome.status)}</span>',
    ]
    if outcome.reason is not None:
        lines.append(f'        <span class="motivo">{_esc(outcome.reason)}</span>')
    lines.append(f'        <span class="intentos">{_attempts_label(len(outcome.attempts))}</span>')
    lines.append(f'        <span class="gasto-unidad">{_unit_spend(outcome)}</span>')
    if outcome.attempts:
        lines.append('        <ul class="intentos">')
        lines.extend(f"    {_render_attempt(attempt)}" for attempt in outcome.attempts)
        lines.append("        </ul>")
    lines.append(f'        <pre class="log-criterio">{_esc(outcome.criterion_log)}</pre>')
    lines.append("      </li>")
    return "\n".join(lines)


def _render_attempt(attempt: UnitAttemptDTO) -> str:
    """Pinta un intento: su nivel, su agente, su veredicto y su log del criterio."""
    verdict = "pasa" if attempt.passed else "falla"
    passed = "true" if attempt.passed else "false"
    return (
        f'<li class="intento" data-level="{_esc(attempt.level)}" data-passed="{passed}">\n'
        f"          {_esc(attempt.level)} · agente {_esc(attempt.agent_id)} · {verdict}\n"
        f'          <pre class="log-criterio">{_esc(attempt.criterion_log)}</pre>\n'
        f"        </li>"
    )


def _execution_spend(execution: ExecutionDTO) -> str:
    """Gasto de la ejecución: sus tokens y, si lo hay, su coste estimado."""
    spend = f"{execution.tokens.total} tokens"
    if execution.estimated_cost is not None:
        spend += f" · {_format_cost(execution.estimated_cost)} $"
    return spend


def _unit_spend(outcome) -> str:
    """Gasto de la unidad: sus tokens y, si lo hay, su coste estimado."""
    spend = f"{outcome.tokens.total} tokens"
    if outcome.estimated_cost is not None:
        spend += f" · {_format_cost(outcome.estimated_cost)} $"
    return spend


def _attempts_label(count: int) -> str:
    """Etiqueta del número de intentos, en singular o en plural."""
    return f"{count} intento" if count == 1 else f"{count} intentos"


def _format_cost(cost: float) -> str:
    """Formatea el coste estimado con los mismos decimales que el DTO."""
    return f"{cost:.{COST_DECIMALS}f}"


def _format_when(value: datetime | None) -> str:
    """Fecha legible de un instante, o un guion cuando no lo hay."""
    if value is None:
        return "—"
    return value.strftime(DATE_FORMAT)


def _esc(value: object) -> str:
    """Escapa cualquier valor dinámico antes de escribirlo en el HTML."""
    return html.escape(str(value), quote=True)
