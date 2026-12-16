"""El informe del experimento y su veredicto derivado.

El veredicto no se escribe a mano: lo deriva `verdict()` de la regla declarada, a partir de las
tareas en las que cada modo pasa los criterios. Una tarea cuenta como pasada solo si pasa en
todas sus repeticiones.
"""
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from scripts.ab_composicion.measurement import (
    SINGLE_AGENT_MODE,
    TEAM_CONTRACT_MODE,
    ArmMeasurement,
    ExperimentMeasurement,
    RunMeasurement,
    TaskMeasurement,
)

WINNER_TEAM = "team_contract"
WINNER_SINGLE = "single_agent"
WINNER_TIE = "tie"

MARKDOWN_NAME = "ab_composicion.md"
JSON_NAME = "ab_composicion.json"

VERDICT_RULE = (
    "gana el modo que pasa los criterios en más tareas; si los dos pasan en las mismas, empatan"
)

MODE_LABELS: dict[str, str] = {
    SINGLE_AGENT_MODE: "un solo agente, sin contrato",
    TEAM_CONTRACT_MODE: "equipo con contrato",
}

CRITERION_FAILED_HINT = "el criterio de la tarea falló (ver el log en el detalle)"
ZERO_TOKENS_WARNING = (
    "0 tokens con intentos: la llamada al modelo se hizo y el adaptador calcula su uso, pero lo "
    "pierde si la respuesta no se puede usar (una respuesta ilegible o un artefacto no declarado "
    "abortan la ejecución antes de contarlo). El gasto de esa llamada no está en la medida, así "
    "que un 0 de tokens no significa que no se pagara."
)
LOG_LIMIT = 400

NOT_CONCLUDED: tuple[str, ...] = (
    "La muestra es pequeña y la elegimos nosotros: seis tareas de juguete escritas por las "
    "mismas personas que creen en el producto. No son una muestra representativa de trabajo "
    "real y el sesgo de selección es inevitable. Un resultado favorable no demuestra que el "
    "producto sirva para trabajo de verdad; uno desfavorable sí es una señal en contra.",
    "Un solo modelo y una sola temperatura: todo se mide con el modelo configurado "
    "(temperature: 0). Otro modelo (más grande, más pequeño o local) puede repartirse el "
    "trabajo de otra manera: el resultado no se extrapola.",
    "Una sola ejecución por tarea por defecto: el modelo no es determinista ni a temperatura "
    "0, así que con una repetición cada celda de la tabla es una anécdota, no una distribución. "
    "Las repeticiones existen para ampliarla y el informe dice cuántas se hicieron.",
    "El experimento no mide la calidad del código, solo si pasa los criterios: un modo puede "
    "pasar con un código peor y otro fallar con un código mejor. La barra son los comandos de "
    "la tarea, no una revisión.",
    "No aísla qué parte del modo de equipo gana: el modo de equipo es composición, reparto por "
    "unidades, propiedad de artefactos, interfaces, criterios por unidad y reparación por "
    "niveles, todo junto. Si gana, este experimento no dice que lo que gana sea el grafo de "
    "afinidad; aislarlo pide una ablación que no está en esta feature.",
    "El coste del modo de equipo está subestimado: no incluye la llamada al modelo que redacta "
    "el contrato ni la del clasificador (la tarea llega ya clasificada en la fixture). En "
    "producción las dos existen y las paga el equipo.",
    "El modo de un solo agente está medido en su mejor versión: recibe al mejor agente para el "
    "nivel hard, todos los ficheros de la tarea y la barra común como contexto de reparación. "
    "Si el equipo gana aun así, la victoria es creíble; si el equipo pierde, hay que mirar si "
    "es por el reparto o por el contexto que le falta.",
    "El coste es una estimación, no una factura: son los tokens que reporta el proveedor (o su "
    "estimación conservadora) multiplicados por el precio del millón de tokens. Una llamada "
    "que falla no aporta uso y por tanto no suma gasto, ni en un modo ni en el otro.",
    "No se mide el tiempo humano (escribir la tarea, validar el borrador del contrato, leer el "
    "informe) ni el tiempo de espera percibido: el tiempo es el de pared del modo, con el "
    "modelo respondiendo en serie.",
    "El experimento mide también si el agente respeta la lista de ficheros, no solo si la "
    "composición ayuda: si el contexto deja la ruta ambigua, un modo puede fallar por escribir en "
    "una carpeta que no toca (p. ej. `src/`) en vez de por estar solo o por el reparto, y esa "
    "convención de rutas pasa a ser la variable que decide el resultado. En esta versión el "
    "contexto de LOS DOS modos dice explícitamente que los ficheros son exactamente las rutas "
    "declaradas, relativas a la raíz del workspace y sin carpetas añadidas, y que cualquier otra "
    "ruta se rechaza; aun así, mientras el agente pueda desviarse, la medida mezcla las dos cosas.",
)


@dataclass(frozen=True)
class Verdict:
    """El veredicto derivado de los números, con la frase que lo dice."""

    winner: str
    tasks_passed: dict[str, int]
    tasks_total: int
    sentence: str


def verdict(measurement: ExperimentMeasurement) -> Verdict:
    """Deriva el veredicto de las tareas que pasan los criterios en cada modo."""
    return verdict_for(measurement.tasks)


def verdict_for(tasks: Sequence[TaskMeasurement]) -> Verdict:
    """Deriva el veredicto de un subconjunto de tareas con la misma regla declarada."""
    passed = {
        SINGLE_AGENT_MODE: sum(
            1 for task in tasks if _arm_passed(task.modes[SINGLE_AGENT_MODE])
        ),
        TEAM_CONTRACT_MODE: sum(
            1 for task in tasks if _arm_passed(task.modes[TEAM_CONTRACT_MODE])
        ),
    }
    total = len(tasks)
    team = passed[TEAM_CONTRACT_MODE]
    single = passed[SINGLE_AGENT_MODE]
    if team > single:
        winner = WINNER_TEAM
        sentence = (
            f"Gana el equipo con contrato: pasa los criterios en {team} de {total} tareas, "
            f"frente a {single} de {total} del agente solo."
        )
    elif single > team:
        winner = WINNER_SINGLE
        sentence = (
            f"Gana el agente solo: pasa los criterios en {single} de {total} tareas, "
            f"frente a {team} de {total} del equipo con contrato."
        )
    else:
        winner = WINNER_TIE
        sentence = (
            f"Empatan: los dos modos pasan los criterios en {team} de {total} tareas."
        )
    return Verdict(
        winner=winner,
        tasks_passed=passed,
        tasks_total=total,
        sentence=sentence,
    )


def render_markdown(measurement: ExperimentMeasurement, verdict: Verdict) -> str:
    """Compone el informe legible: cabecera, por tarea, agregado, veredicto y límites."""
    lines: list[str] = [
        "# A/B de composición: ¿gana el equipo con contrato a un solo agente?",
        "",
        "La misma tarea, el mismo modelo y **los mismos criterios** en dos modos: "
        "(a) un solo agente sin contrato y (b) un equipo con contrato.",
        "",
        "La muestra tiene **tareas pequeñas y una grande**: seis de una a tres unidades (donde un "
        "solo agente cabe entero en una llamada) y una de ocho unidades interdependientes con un "
        "criterio de extremo a extremo (donde no cabe). El resultado se da por separado para cada "
        "tamaño, porque la comparación que importa es la de la grande.",
        "",
        "## Cabecera",
        "",
        f"- Modelo: `{measurement.model}`",
        f"- URL del modelo: `{measurement.base_url}`",
        f"- Formato de respuesta: `{measurement.response_format}`",
        f"- Versión de las fixtures: `{measurement.fixtures_version}`",
        f"- Precio del millón de tokens: {measurement.price_per_million_tokens}",
        f"- Presupuesto de reintentos por unidad: {measurement.repair_budget}",
        f"- Repeticiones por tarea y modo: {measurement.repeats}",
        f"- Marca de tiempo del experimento: {measurement.generated_at.isoformat()}",
        f"- Workspaces: `{measurement.workspaces_dir}`",
        "",
        "## Qué se mide y con qué regla",
        "",
        "- **Modo (a) `single_agent`**: un solo agente (el que la composición asigna al nivel "
        "`hard` de la tarea) recibe la tarea entera, todos sus ficheros y ninguna interfaz. "
        "Repara solo con N1 (el mismo agente y el log del criterio) y se para donde el producto "
        "cambiaría de agente.",
        "- **Modo (b) `team_contract`**: el equipo compuesto por afinidad, el contrato con una "
        "unidad por artefacto, la reserva y entrega de artefactos y la reparación por niveles "
        "(N1 → N2 → N3), con el presupuesto por unidad.",
        "- **Los dos modos se juzgan igual**: los mismos comandos de criterio de la tarea, "
        "ejecutados en el workspace de cada modo con el verificador real.",
        "- **La ruta de los ficheros es la misma regla para los dos modos**: el contexto de cada "
        "unidad —y el de la tarea entera en el modo de un solo agente— dice que los ficheros son "
        "exactamente las rutas declaradas, relativas a la raíz del workspace y sin carpetas "
        "añadidas, y que cualquier otra ruta se rechaza. No es una ventaja de ninguno de los dos: "
        "quita una ambigüedad que no tiene que ver con la composición.",
        f"- **La regla del veredicto**: {VERDICT_RULE}.",
        "- **Intentos** son llamadas al modelo; **reintentos** son los intentos que no son el "
        "original. El modo de equipo hace una llamada por unidad y el de un solo agente una por "
        "tarea, así que la cifra comparable del retrabajo es la de reintentos.",
        "- **El presupuesto de reintentos es 2 por unidad** en los dos modos (el modo de un solo "
        "agente se para donde el producto cambiaría de agente). El **techo global** de la ejecución "
        "del equipo escala con el tamaño de la tarea (`max(6, 2 × unidades)`): es un seguro para "
        "que una tarea grande no se corte a mitad, no la regla que manda.",
        "",
        "## Resultado por tarea y modo",
        "",
        "| Tarea | Dificultad | Unidades | Modo | Ejecuciones pasadas | Criterios pasados | "
        "Intentos | Reintentos | Tokens | Coste | Tiempo (s) | Motivo del fallo |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for task in measurement.tasks:
        for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE):
            arm = task.modes[mode]
            aggregate = _arm_aggregate(arm)
            lines.append(
                f"| {task.task_id} | {task.difficulty} | {task.units} | {mode} "
                f"| {aggregate['runs_passed']}/{aggregate['runs']} "
                f"| {_criteria_cell(arm, len(task.criteria))} "
                f"| {aggregate['attempts']} | {aggregate['retries']} "
                f"| {aggregate['tokens']} | {aggregate['cost']} "
                f"| {aggregate['duration_seconds']} | {_reason_cell(arm)} |"
            )
    lines += [
        "",
        "«Criterios pasados» son los criterios de la tarea que pasó **ese** modo (media por "
        "ejecución): `sin ejecutar` significa que la ejecución no llegó a juzgarse, no que fallara.",
        "",
        f"> **Nota sobre los tokens**: {ZERO_TOKENS_WARNING}",
        "",
        "## Detalle por tarea y modo",
        "",
        "El motivo de cada fallo y —en el modo de equipo— el estado, los intentos y el motivo de "
        "cada unidad, con el log de los criterios que fallaron.",
        "",
    ]
    lines += _detail_lines(measurement)
    lines += [
        "## Agregado",
        "",
        "| Modo | Tareas | Tareas pasadas | Ejecuciones | Ejecuciones pasadas | "
        "Intentos (media) | Reintentos (media) | Tokens (media) | Coste (media) | "
        "Tiempo (media, s) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    totals = _totals(measurement.tasks)
    for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE):
        aggregate = totals[mode]
        lines.append(
            f"| {mode} | {aggregate['tasks']} | {aggregate['tasks_passed']} "
            f"| {aggregate['runs']} | {aggregate['runs_passed']} "
            f"| {aggregate['attempts']} | {aggregate['retries']} "
            f"| {aggregate['tokens']} | {aggregate['cost']} "
            f"| {aggregate['duration_seconds']} |"
        )
    lines += [
        "",
        "## Veredicto",
        "",
        f"**{verdict.sentence}**",
        "",
        f"(Regla: {VERDICT_RULE}.)",
        "",
        "El veredicto es sobre pasar los criterios. El coste, el retrabajo y el tiempo se leen "
        "en las tablas de arriba y no cambian el ganador: un empate no se rompe con ellos.",
        "",
    ]
    lines += _size_lines(measurement)
    lines += [
        "## Lo que este experimento NO puede concluir",
        "",
    ]
    lines += [f"{position}. {item}" for position, item in enumerate(NOT_CONCLUDED, start=1)]
    lines += [
        "",
        "## Trazabilidad",
        "",
        f"- Datos en crudo: `{JSON_NAME}`",
        f"- Workspaces: `{measurement.workspaces_dir}`",
        f"- Versión de las fixtures: `{measurement.fixtures_version}`",
        "- Criterios usados:",
    ]
    for task in measurement.tasks:
        lines.append(f"  - `{task.task_id}`:")
        lines += [f"    - `{criterion}`" for criterion in task.criteria]
    lines.append("")
    return "\n".join(lines)


def write_report(
    measurement: ExperimentMeasurement,
    report_dir: Path,
    verdict: Verdict,
) -> tuple[Path, Path]:
    """Escribe `ab_composicion.md` y `ab_composicion.json` y devuelve sus rutas."""
    directory = Path(report_dir)
    directory.mkdir(parents=True, exist_ok=True)
    markdown_path = directory / MARKDOWN_NAME
    json_path = directory / JSON_NAME
    markdown_path.write_text(render_markdown(measurement, verdict), encoding="utf-8")
    json_path.write_text(
        json.dumps(_payload(measurement, verdict), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return markdown_path, json_path


def _arm_passed(arm: ArmMeasurement) -> bool:
    """Un modo pasa una tarea solo si pasa los criterios en todas sus repeticiones."""
    return bool(arm.runs) and all(run.passed for run in arm.runs)


def _criteria_cell(arm: ArmMeasurement, total: int) -> str:
    """Criterios pasados por ejecución de ese modo; «sin ejecutar» si no se llegó a juzgar."""
    judged = [run for run in arm.runs if run.criteria]
    if not judged:
        return "sin ejecutar"
    passed = _mean(
        [float(sum(1 for item in run.criteria if item.passed)) for run in judged]
    )
    cell = f"{passed:.1f}/{total}"
    if len(judged) < len(arm.runs):
        cell = f"{cell} (sin ejecutar en {len(arm.runs) - len(judged)} de {len(arm.runs)})"
    return cell


def _reason_cell(arm: ArmMeasurement) -> str:
    """El motivo del fallo de un modo: el de sus ejecuciones y, si no lo hay, el de sus unidades."""
    reasons: list[str] = []
    for run in arm.runs:
        candidates = [run.reason, *(unit.reason for unit in run.units)]
        if not run.passed and not any(candidates):
            candidates.append(CRITERION_FAILED_HINT)
        for candidate in candidates:
            if candidate and candidate not in reasons:
                reasons.append(candidate)
    return _cell(" · ".join(reasons)) if reasons else "—"


def _cell(text: str) -> str:
    """Prepara un texto para una celda de tabla: en una línea y sin barras."""
    return " ".join(text.split()).replace("|", "/")


def _log(text: str) -> str:
    """El log de un criterio, en una línea y acotado para que el informe se pueda leer."""
    flat = _cell(text)
    if len(flat) <= LOG_LIMIT:
        return flat
    return f"{flat[:LOG_LIMIT]}…[recortado: {len(flat)} caracteres]"


def _count(value: int, singular: str, plural: str) -> str:
    """Una cuenta con su sustantivo en singular o en plural."""
    return f"{value} {singular if value == 1 else plural}"


def _run_summary(run: RunMeasurement) -> str:
    """Una línea con el resultado y los números de una ejecución."""
    outcome = "pasa" if run.passed else "fallida"
    files = ", ".join(run.files) if run.files else "ninguno"
    return (
        f"**{outcome}** · {_count(run.attempts, 'intento', 'intentos')} · "
        f"{_count(run.retries, 'reintento', 'reintentos')} · "
        f"{_count(run.tokens.total, 'token', 'tokens')} · coste {run.cost} · "
        f"{run.duration_seconds:.3f} s · ficheros escritos: {files}"
    )


def _criteria_lines(run: RunMeasurement) -> list[str]:
    """Los criterios de una ejecución: cuáles pasaron y el log de los que fallaron."""
    if not run.criteria:
        return ["  - Criterios: sin ejecutar (la ejecución no llegó a juzgarse)"]
    lines = ["  - Criterios:"]
    for item in run.criteria:
        lines.append(f"    - {'pasa' if item.passed else 'falla'}: `{_cell(item.criterion)}`")
        if not item.passed and item.log:
            lines.append(f"      - Log: `{_log(item.log)}`")
    return lines


def _unit_lines(run: RunMeasurement) -> list[str]:
    """El estado, los intentos y el motivo de cada unidad que el producto ejecutó."""
    if not run.units:
        return []
    lines = ["  - Unidades:"]
    for unit in run.units:
        reason = f"motivo: {_cell(unit.reason)}" if unit.reason else "sin motivo"
        lines.append(
            f"    - `{unit.unit_id}` · {unit.agent_id} · {unit.status} · "
            f"{_count(unit.attempts, 'intento', 'intentos')} · {reason}"
        )
    return lines


def _detail_lines(measurement: ExperimentMeasurement) -> list[str]:
    """El detalle por tarea y modo: motivo de cada ejecución, sus criterios y sus unidades."""
    lines: list[str] = []
    for task in measurement.tasks:
        for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE):
            lines += [f"### {task.task_id} — `{mode}` ({MODE_LABELS[mode]})", ""]
            for position, run in enumerate(task.modes[mode].runs, start=1):
                lines.append(f"- **Ejecución {position}**: {_run_summary(run)}")
                if run.reason:
                    lines.append(f"  - Motivo: `{_cell(run.reason)}`")
                if run.tokens.total == 0 and run.attempts >= 1:
                    lines.append(f"  - **Aviso**: {ZERO_TOKENS_WARNING}")
                lines += _criteria_lines(run)
                lines += _unit_lines(run)
            lines.append("")
    return lines


def _units_label(tasks: Sequence[TaskMeasurement]) -> str:
    """El tamaño de las tareas de un grupo, en unidades."""
    units = sorted({task.units for task in tasks})
    if len(units) == 1:
        return f"{units[0]} unidades"
    return f"{units[0]}–{units[-1]} unidades"


def _size_lines(measurement: ExperimentMeasurement) -> list[str]:
    """El resultado separado por tamaño de tarea: la comparación que importa es la grande."""
    sizes = _sizes(measurement)
    lines = [
        "## Resultado por tamaño de tarea",
        "",
        "El tamaño lo declara cada fixture: `pequena` (una a tres unidades, donde un solo agente "
        "cabe entero en una llamada) y `grande` (ocho unidades interdependientes, donde tiene que "
        "producir todos los ficheros coherentes de una vez). **La comparación que importa para la "
        "hipótesis del producto es la de la tarea grande**; el veredicto de arriba es sobre todas "
        "las tareas juntas. Cada frase de abajo sale de la misma regla declarada, aplicada al "
        "subconjunto.",
        "",
        "| Tamaño | Modo | Tareas | Tareas pasadas | Ejecuciones pasadas | Intentos (media) | "
        "Reintentos (media) | Tokens (media) | Coste (media) | Tiempo (media, s) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for size in sizes:
        tasks = [task for task in measurement.tasks if task.size == size]
        totals = _totals(tasks)
        for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE):
            aggregate = totals[mode]
            lines.append(
                f"| {size} | {mode} | {aggregate['tasks']} | {aggregate['tasks_passed']} "
                f"| {aggregate['runs_passed']}/{aggregate['runs']} "
                f"| {aggregate['attempts']} | {aggregate['retries']} "
                f"| {aggregate['tokens']} | {aggregate['cost']} "
                f"| {aggregate['duration_seconds']} |"
            )
    lines.append("")
    for size in sizes:
        tasks = [task for task in measurement.tasks if task.size == size]
        lines.append(
            f"- **`{size}`** ({_count(len(tasks), 'tarea', 'tareas')}, "
            f"{_units_label(tasks)}): {verdict_for(tasks).sentence}"
        )
    lines.append("")
    return lines


def _mean(values: Sequence[float]) -> float:
    """Media de una lista de números; sin valores, cero."""
    if not values:
        return 0.0
    return round(sum(values) / len(values), 3)


def _mean_cost(costs: Sequence[float | None]) -> float | None:
    """Coste medio; None si falta algún coste (no se puede promediar un desconocido)."""
    if not costs or any(cost is None for cost in costs):
        return None
    return round(sum(cost for cost in costs if cost is not None) / len(costs), 6)


def _arm_aggregate(arm: ArmMeasurement) -> dict[str, object]:
    """Agregado de un modo sobre una tarea: medias de sus repeticiones."""
    runs = arm.runs
    return {
        "runs": len(runs),
        "runs_passed": sum(1 for run in runs if run.passed),
        "passed": _arm_passed(arm),
        "attempts": _mean([float(run.attempts) for run in runs]),
        "retries": _mean([float(run.retries) for run in runs]),
        "tokens": _mean([float(run.tokens.total) for run in runs]),
        "cost": _mean_cost([run.cost for run in runs]),
        "duration_seconds": _mean([run.duration_seconds for run in runs]),
    }


def _totals(tasks: Sequence[TaskMeasurement]) -> dict[str, dict[str, object]]:
    """Agregado por modo de un conjunto de tareas."""
    totals: dict[str, dict[str, object]] = {}
    for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE):
        arms = [task.modes[mode] for task in tasks if mode in task.modes]
        runs = [run for arm in arms for run in arm.runs]
        totals[mode] = {
            "tasks": len(arms),
            "tasks_passed": sum(1 for arm in arms if _arm_passed(arm)),
            "runs": len(runs),
            "runs_passed": sum(1 for run in runs if run.passed),
            "attempts": _mean([float(run.attempts) for run in runs]),
            "retries": _mean([float(run.retries) for run in runs]),
            "tokens": _mean([float(run.tokens.total) for run in runs]),
            "cost": _mean_cost([run.cost for run in runs]),
            "duration_seconds": _mean([run.duration_seconds for run in runs]),
        }
    return totals


def _sizes(measurement: ExperimentMeasurement) -> list[str]:
    """Los tamaños de tarea presentes en la muestra, en orden de aparición."""
    sizes: list[str] = []
    for task in measurement.tasks:
        if task.size not in sizes:
            sizes.append(task.size)
    return sizes


def _by_size(measurement: ExperimentMeasurement) -> dict[str, dict[str, object]]:
    """El agregado y el veredicto de cada tamaño de tarea, con la misma regla."""
    by_size: dict[str, dict[str, object]] = {}
    for size in _sizes(measurement):
        tasks = [task for task in measurement.tasks if task.size == size]
        report = verdict_for(tasks)
        by_size[size] = {
            "tasks": len(tasks),
            "task_ids": [task.task_id for task in tasks],
            "units": sorted({task.units for task in tasks}),
            "verdict": {
                "rule": VERDICT_RULE,
                "winner": report.winner,
                "tasks_passed": dict(report.tasks_passed),
                "tasks_total": report.tasks_total,
                "sentence": report.sentence,
            },
            "modes": _totals(tasks),
        }
    return by_size


def _run_payload(run: RunMeasurement) -> dict[str, object]:
    """Una ejecución en crudo: criterios, retrabajo, gasto, tiempo, ficheros y unidades."""
    return {
        "passed": run.passed,
        "attempts": run.attempts,
        "retries": run.retries,
        "tokens": {
            "input": run.tokens.input_tokens,
            "output": run.tokens.output_tokens,
            "total": run.tokens.total,
        },
        "cost": run.cost,
        "duration_seconds": run.duration_seconds,
        "files": list(run.files),
        "reason": run.reason,
        "criteria": [
            {
                "criterion": item.criterion,
                "passed": item.passed,
                "log": item.log,
            }
            for item in run.criteria
        ],
        "units": [
            {
                "unit_id": unit.unit_id,
                "agent_id": unit.agent_id,
                "status": unit.status,
                "attempts": unit.attempts,
                "reason": unit.reason,
            }
            for unit in run.units
        ],
    }


def _task_payload(task: TaskMeasurement) -> dict[str, object]:
    """Una tarea con cada modo, cada ejecución y su agregado."""
    return {
        "task_id": task.task_id,
        "title": task.title,
        "difficulty": task.difficulty,
        "size": task.size,
        "units": task.units,
        "criteria": list(task.criteria),
        "modes": {
            mode: {
                "members": list(task.modes[mode].members),
                "runs": [_run_payload(run) for run in task.modes[mode].runs],
            }
            for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE)
            if mode in task.modes
        },
        "aggregate": {
            mode: _arm_aggregate(task.modes[mode])
            for mode in (SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE)
            if mode in task.modes
        },
    }


def _payload(
    measurement: ExperimentMeasurement,
    verdict: Verdict,
) -> dict[str, object]:
    """El fichero de datos: la cabecera, cada ejecución, el agregado y el veredicto."""
    return {
        "experiment": "ab-composicion",
        "fixtures_version": measurement.fixtures_version,
        "generated_at": measurement.generated_at.isoformat(),
        "workspaces_dir": measurement.workspaces_dir,
        "model": measurement.model,
        "base_url": measurement.base_url,
        "response_format": measurement.response_format,
        "price_per_million_tokens": measurement.price_per_million_tokens,
        "repair_budget": measurement.repair_budget,
        "repeats": measurement.repeats,
        "verdict": {
            "rule": VERDICT_RULE,
            "winner": verdict.winner,
            "tasks_passed": dict(verdict.tasks_passed),
            "tasks_total": verdict.tasks_total,
            "sentence": verdict.sentence,
        },
        "tasks": [_task_payload(task) for task in measurement.tasks],
        "totals": _totals(measurement.tasks),
        "by_size": _by_size(measurement),
        "not_concluded": list(NOT_CONCLUDED),
    }
