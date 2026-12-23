"""Tests del render puro del tablero: sin HTTP y sin base de datos."""
from datetime import datetime, timezone

from coetus.execution.application.dtos.execution_dto import (
    ExecutionDTO,
    TokenUsageDTO,
    UnitAttemptDTO,
    UnitOutcomeDTO,
)
from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.infrastructure.presentation.tablero_view import (
    PENDING_LABEL,
    index_titles,
    parse_limit,
    render_board,
    render_page,
)


def _usage(input_tokens: int, output_tokens: int) -> TokenUsageDTO:
    """Uso de tokens tal y como lo devuelve la consulta."""
    return TokenUsageDTO(input_tokens=input_tokens, output_tokens=output_tokens)


def _attempt(
    level: str,
    passed: bool,
    log: str,
    agent_id: str = "a-u1",
) -> UnitAttemptDTO:
    """Intento de una unidad con su nivel, su agente y su log del criterio."""
    return UnitAttemptDTO(
        level=level,
        agent_id=agent_id,
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log=log,
        usage=_usage(100, 50),
    )


def _execution(
    unit_ids: list[str] | None = None,
    outcomes: list[UnitOutcomeDTO] | None = None,
    status: str = "en_curso",
    tokens: TokenUsageDTO | None = None,
    estimated_cost: float | None = None,
    finished_at: datetime | None = None,
) -> ExecutionDTO:
    """Vista de una ejecución del tablero."""
    return ExecutionDTO(
        execution_id="e1",
        contract_id="c1",
        workspace="demo",
        status=status,
        unit_ids=list(unit_ids if unit_ids is not None else ["u1"]),
        outcomes=list(outcomes or []),
        created_at=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
        finished_at=finished_at,
        tokens=tokens if tokens is not None else _usage(0, 0),
        estimated_cost=estimated_cost,
    )


class TestParseLimit:
    def test_parses_an_integer(self) -> None:
        """Un número entero válido se convierte en su entero."""
        assert parse_limit("7") == 7
        assert parse_limit("0") == 0
        assert parse_limit("-3") == -3

    def test_returns_none_without_a_valid_number(self) -> None:
        """Sin un entero válido el parseo no devuelve ningún valor."""
        for raw in ["", None, "abc", "1.5"]:
            assert parse_limit(raw) is None


class TestIndexTitles:
    def test_groups_by_contract_and_unit(self) -> None:
        """Agrupa la lista plana de títulos por contrato y por unidad."""
        titles = [
            UnitTitleDTO(contract_id="c1", unit_id="u1", title="Sumar"),
            UnitTitleDTO(contract_id="c1", unit_id="u2", title="Restar"),
            UnitTitleDTO(contract_id="c2", unit_id="u3", title="Multiplicar"),
        ]

        assert index_titles(titles) == {
            "c1": {"u1": "Sumar", "u2": "Restar"},
            "c2": {"u3": "Multiplicar"},
        }

    def test_an_empty_list_is_an_empty_map(self) -> None:
        """Sin títulos el índice está vacío."""
        assert index_titles([]) == {}

    def test_units_of_two_contracts_are_not_mixed(self) -> None:
        """Dos contratos con la misma unidad no comparten entrada."""
        titles = [
            UnitTitleDTO(contract_id="c1", unit_id="u1", title="Sumar"),
            UnitTitleDTO(contract_id="c2", unit_id="u1", title="Otra cosa"),
        ]

        assert index_titles(titles) == {"c1": {"u1": "Sumar"}, "c2": {"u1": "Otra cosa"}}


class TestRenderPlan:
    def test_the_execution_header_shows_its_data(self) -> None:
        """La cabecera trae identificador, contrato, workspace, estado y fechas."""
        execution = _execution(
            status="completada",
            finished_at=datetime(2026, 1, 1, 11, 30, 0, tzinfo=timezone.utc),
        )

        html = render_board([execution], {})

        assert 'data-execution-id="e1"' in html
        assert "contrato c1" in html
        assert "workspace demo" in html
        assert 'data-execution-status="completada"' in html
        assert "2026-01-01 10:00:00" in html
        assert "2026-01-01 11:30:00" in html

    def test_the_header_shows_a_dash_without_a_finish_date(self) -> None:
        """Sin fecha de fin, la cabecera pinta un guion en su lugar."""
        html = render_board([_execution(status="en_curso")], {})

        assert "fin —" in html

    def test_the_whole_plan_is_painted_not_only_the_outcomes(self) -> None:
        """Una ejecución en curso pinta todas sus unidades, no solo las que tienen resultado."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                tokens=_usage(100, 50),
            )
        ]
        html = render_board([_execution(unit_ids=["u1", "u2"], outcomes=outcomes)], {})

        assert 'data-unit-id="u1"' in html
        assert 'data-unit-id="u2"' in html
        assert html.count('class="unidad"') == 2

    def test_a_unit_without_outcome_is_pending_and_has_no_evidence(self) -> None:
        """La unidad sin resultado sale pendiente, con 0 intentos, sin motivo y sin log."""
        html = render_board([_execution(unit_ids=["u1", "u2"])], {})

        pending = html.split('data-unit-id="u2"')[1].split("</li>")[0]
        assert f'data-unit-status="{PENDING_LABEL}"' in html
        assert 'data-unit-attempts="0"' in html
        assert 'data-unit-tokens="0"' in html
        assert "motivo" not in pending
        assert "log-criterio" not in pending

    def test_the_units_follow_the_plan_order(self) -> None:
        """Las unidades se pintan en el orden del plan."""
        html = render_board([_execution(unit_ids=["u3", "u1", "u2"])], {})

        order = [
            line.split('data-unit-id="')[1].split('"')[0]
            for line in html.splitlines()
            if 'data-unit-id="' in line
        ]
        assert order == ["u3", "u1", "u2"]

    def test_the_status_is_not_translated(self) -> None:
        """El estado se pinta con el mismo valor que devuelve la API."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="escalada",
                reason="la unidad agotó sus reintentos",
                criterion_log="1 failed",
            )
        ]
        html = render_board(
            [_execution(status="escalada", outcomes=outcomes)],
            {},
        )

        assert 'data-execution-status="escalada"' in html
        assert 'data-unit-status="escalada"' in html
        assert '<span class="estado">escalada</span>' in html

    def test_an_empty_board_announces_it(self) -> None:
        """Sin ejecuciones el fragmento avisa de que no hay ninguna."""
        html = render_board([], {})

        assert "no hay ejecuciones" in html.lower()
        assert 'class="ejecucion"' not in html


class TestRenderTitle:
    def test_the_unit_shows_the_title_of_its_contract(self) -> None:
        """Cada unidad pinta el título que le da el mapa, visible y en su marca."""
        html = render_board([_execution()], {"c1": {"u1": "Sumar y restar"}})

        assert 'data-unit-title="Sumar y restar"' in html
        assert '<span class="titulo">Sumar y restar</span>' in html

    def test_a_missing_contract_falls_back_to_the_unit_id(self) -> None:
        """Si el contrato no está en el mapa, se enseña el identificador de la unidad."""
        html = render_board([_execution()], {})

        assert 'data-unit-title="u1"' in html
        assert '<span class="titulo">u1</span>' in html

    def test_a_missing_unit_falls_back_to_the_unit_id(self) -> None:
        """Si la unidad no está en su contrato, se enseña el identificador de la unidad."""
        html = render_board([_execution()], {"c1": {"otra": "Relleno"}})

        assert 'data-unit-title="u1"' in html
        assert '<span class="titulo">u1</span>' in html

    def test_no_invented_placeholder_is_shown(self) -> None:
        """El respaldo es el identificador real, nunca un relleno inventado."""
        html = render_board([_execution()], {})

        assert "sin título" not in html
        assert "(desconocido)" not in html


class TestRenderUnitDetail:
    def test_a_failed_unit_shows_its_reason_attempts_and_logs(self) -> None:
        """Una unidad fallida pinta su motivo, sus intentos y los dos logs del criterio."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="fallida",
                reason="el criterio de la unidad falló",
                criterion_log="todo el log",
                attempts=[
                    _attempt("original", False, "1 failed"),
                    _attempt("n1", False, "2 failed"),
                ],
                tokens=_usage(200, 100),
                estimated_cost=0.0003,
            )
        ]

        html = render_board([_execution(outcomes=outcomes)], {})

        assert '<span class="motivo">el criterio de la unidad falló</span>' in html
        assert 'data-unit-attempts="2"' in html
        assert 'data-level="original"' in html
        assert 'data-level="n1"' in html
        assert "agente a-u1" in html
        assert "falla" in html
        assert '<pre class="log-criterio">todo el log</pre>' in html
        assert '<pre class="log-criterio">1 failed</pre>' in html
        assert html.count('class="log-criterio"') == 3

    def test_a_passing_attempt_says_pasa(self) -> None:
        """Un intento que pasa se marca como «pasa»."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                attempts=[_attempt("original", True, "todo verde")],
            )
        ]

        html = render_board([_execution(status="completada", outcomes=outcomes)], {})

        assert 'data-passed="true"' in html
        assert "pasa" in html
        assert "motivo" not in html


class TestRenderSpend:
    def test_the_execution_and_the_unit_show_their_tokens_and_cost(self) -> None:
        """La ejecución y la unidad llevan sus tokens y su coste estimado."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                tokens=_usage(1200, 300),
                estimated_cost=0.00045,
            )
        ]

        html = render_board(
            [_execution(outcomes=outcomes, tokens=_usage(1200, 300), estimated_cost=0.00045)],
            {},
        )

        assert 'data-execution-tokens="1500"' in html
        assert 'data-execution-cost="0.000450"' in html
        assert 'data-unit-tokens="1500"' in html
        assert 'data-unit-cost="0.000450"' in html
        assert "1500 tokens · 0.000450 $" in html

    def test_without_a_cost_no_cost_figure_is_shown(self) -> None:
        """Sin coste estimado no se pinta ninguna cifra de coste, pero sí los tokens."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                tokens=_usage(1200, 300),
                estimated_cost=None,
            )
        ]

        html = render_board([_execution(outcomes=outcomes, tokens=_usage(1200, 300))], {})

        assert "data-execution-cost" not in html
        assert "data-unit-cost" not in html
        assert "$" not in html
        assert 'data-execution-tokens="1500"' in html
        assert 'data-unit-tokens="1500"' in html


class TestRenderEscaping:
    def test_the_reason_the_log_and_the_title_are_escaped(self) -> None:
        """El motivo, el log y el título salen escapados, nunca como etiqueta cruda."""
        payload = "<script>alert(1)</script>"
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="fallida",
                reason=payload,
                criterion_log=payload,
                attempts=[_attempt("original", False, payload)],
            )
        ]

        html = render_board([_execution(outcomes=outcomes)], {"c1": {"u1": payload}})

        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
        assert "<script>alert(1)</script>" not in html

    def test_no_literal_none_is_written(self) -> None:
        """Una ejecución sin motivo, sin coste y sin fin no escribe el literal None."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                estimated_cost=None,
            )
        ]

        html = render_board(
            [_execution(outcomes=outcomes, estimated_cost=None, finished_at=None)],
            {},
        )

        assert "None" not in html


class TestPageAndFragment:
    def test_the_fragment_is_contained_in_the_page(self) -> None:
        """El fragmento es un trozo literal de la página: no hay dos renders."""
        outcomes = [
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
            )
        ]
        executions = [_execution(outcomes=outcomes)]
        titles = {"c1": {"u1": "Sumar y restar"}}

        assert render_board(executions, titles) in render_page(executions, titles)

    def test_the_page_brings_the_polling_and_the_no_script_fallback(self) -> None:
        """La página trae el sondeo del fragmento y un meta de refresco dentro de noscript."""
        page = render_page([_execution()], {})

        assert 'fetch("/tablero/parcial"' in page
        assert "setInterval" in page
        assert "<noscript>" in page
        assert 'http-equiv="refresh"' in page
        assert 'id="tablero"' in page
