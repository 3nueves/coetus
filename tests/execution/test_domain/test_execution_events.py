"""Tests de los eventos de dominio de la ejecución."""
from coetus.execution.domain.events.criterion_failed import CRITERION_FAILED, CriterionFailed
from coetus.execution.domain.events.execution_finished import (
    EXECUTION_FINISHED,
    ExecutionFinished,
)
from coetus.execution.domain.events.unit_escalated import UNIT_ESCALATED, UnitEscalated
from coetus.execution.domain.events.unit_repaired import UNIT_REPAIRED, UnitRepaired


class TestCriterionFailed:
    def test_carries_the_execution_the_unit_and_its_log(self) -> None:
        """El evento lleva la ejecución, el contrato, la unidad, el motivo y el log."""
        event = CriterionFailed.for_unit(
            execution_id="e1",
            contract_id="c1",
            unit_id="u1",
            reason="el criterio de la unidad falló",
            criterion_log="1 failed",
        )

        assert event.event_type == CRITERION_FAILED
        assert event.aggregate_id == "e1"
        assert event.aggregate_type == "Execution"
        assert event.payload == {
            "contract_id": "c1",
            "unit_id": "u1",
            "reason": "el criterio de la unidad falló",
            "criterion_log": "1 failed",
        }


class TestExecutionFinished:
    def test_carries_the_status_and_the_count_of_units(self) -> None:
        """El evento lleva el estado final y el recuento de unidades."""
        event = ExecutionFinished.for_execution(
            execution_id="e1",
            contract_id="c1",
            status="completada",
            delivered=2,
            failed=0,
        )

        assert event.event_type == EXECUTION_FINISHED
        assert event.aggregate_id == "e1"
        assert event.aggregate_type == "Execution"
        assert event.payload == {
            "contract_id": "c1",
            "status": "completada",
            "delivered": 2,
            "failed": 0,
        }


class TestUnitRepaired:
    def test_carries_the_level_and_the_agent_of_the_attempt(self) -> None:
        """El evento lleva la ejecución, el contrato, la unidad, el nivel y el agente."""
        event = UnitRepaired.for_unit(
            execution_id="e1",
            contract_id="c1",
            unit_id="u1",
            level="n2",
            agent_id="a2",
        )

        assert event.event_type == UNIT_REPAIRED
        assert event.aggregate_id == "e1"
        assert event.aggregate_type == "Execution"
        assert event.payload == {
            "contract_id": "c1",
            "unit_id": "u1",
            "level": "n2",
            "agent_id": "a2",
        }

    def test_the_three_repair_levels_travel_in_the_payload(self) -> None:
        """N1, N2 y N3 se publican igual, con su nivel y su agente."""
        for level in ("n1", "n2", "n3"):
            event = UnitRepaired.for_unit(
                execution_id="e1",
                contract_id="c1",
                unit_id="u1",
                level=level,
                agent_id="a1",
            )
            assert event.payload["level"] == level


class TestUnitEscalated:
    def test_carries_the_reason_of_the_escalation(self) -> None:
        """El evento lleva la ejecución, el contrato, la unidad y su motivo."""
        event = UnitEscalated.for_unit(
            execution_id="e1",
            contract_id="c1",
            unit_id="u1",
            reason="la interfaz declarada está rota",
        )

        assert event.event_type == UNIT_ESCALATED
        assert event.aggregate_id == "e1"
        assert event.aggregate_type == "Execution"
        assert event.payload == {
            "contract_id": "c1",
            "unit_id": "u1",
            "reason": "la interfaz declarada está rota",
        }
