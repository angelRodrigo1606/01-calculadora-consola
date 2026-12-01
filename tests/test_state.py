"""Pruebas del estado de sesión: historial, ANS y memoria."""

from __future__ import annotations

from decimal import Decimal

import pytest

from calculator.state import HistoryEntry, SessionState


def test_new_session_starts_empty() -> None:
    """Una sesión nueva no tiene historial, ANS ni memoria acumulada."""
    state = SessionState()

    assert state.history == []
    assert state.ans is None
    assert state.memory == Decimal(0)
    assert state.history_view() == ()


def test_record_adds_consecutive_entries_and_updates_ans() -> None:
    """Registrar operaciones encadena índices 1-based y actualiza ANS."""
    state = SessionState()

    state.record("2+2", Decimal("4"), 28, "HALF_UP")
    state.record("5*3", Decimal("15"), 28, "HALF_UP")

    assert [entry.index for entry in state.history] == [1, 2]
    assert [entry.expression for entry in state.history] == ["2+2", "5*3"]
    assert state.ans == Decimal("15")
    assert state.history[-1] == HistoryEntry(
        index=2,
        expression="5*3",
        result=Decimal("15"),
        precision=28,
        rounding="HALF_UP",
    )


def test_record_persists_precision_and_rounding() -> None:
    """Cada entrada conserva la precisión y el redondeo usados."""
    state = SessionState()

    state.record("1/3", Decimal("0.333"), 5, "DOWN")

    entry = state.history_view()[0]
    assert entry.precision == 5
    assert entry.rounding == "DOWN"


def test_undo_restores_previous_ans() -> None:
    """Deshacer elimina la última entrada y restaura el ANS anterior."""
    state = SessionState()
    state.record("1+1", Decimal("2"), 10, "HALF_EVEN")
    state.record("2+2", Decimal("4"), 10, "HALF_EVEN")
    state.record("3+3", Decimal("6"), 10, "HALF_EVEN")

    removed = state.undo()

    assert removed is not None
    assert removed.index == 3
    assert removed.expression == "3+3"
    assert state.ans == Decimal("4")
    assert [entry.index for entry in state.history] == [1, 2]


def test_undo_until_empty_leaves_ans_none() -> None:
    """Al vaciar el historial, ANS queda indefinido."""
    state = SessionState()
    state.record("1", Decimal("1"), 28, "HALF_UP")
    state.record("2", Decimal("2"), 28, "HALF_UP")

    assert state.undo() is not None
    assert state.undo() is not None
    assert state.undo() is None
    assert state.history == []
    assert state.ans is None


def test_undo_on_empty_history_returns_none() -> None:
    """Deshacer sin historial no produce error y devuelve None."""
    state = SessionState()

    assert state.undo() is None
    assert state.ans is None


def test_undo_does_not_touch_memory() -> None:
    """Deshacer no revierte operaciones de memoria."""
    state = SessionState()
    state.memory_add(Decimal("10"))
    state.record("1+1", Decimal("2"), 28, "HALF_UP")
    state.memory_subtract(Decimal("3"))

    state.undo()

    assert state.memory == Decimal("7")


def test_indices_are_consecutive_after_undo_and_record() -> None:
    """Tras deshacer, la siguiente entrada reutiliza el índice liberado."""
    state = SessionState()
    state.record("1", Decimal("1"), 28, "HALF_UP")
    state.record("2", Decimal("2"), 28, "HALF_UP")
    state.record("3", Decimal("3"), 28, "HALF_UP")

    state.undo()
    state.record("4", Decimal("4"), 28, "HALF_UP")

    assert [entry.index for entry in state.history] == [1, 2, 3]
    assert state.history[-1].expression == "4"
    assert state.ans == Decimal("4")


def test_indices_restart_after_emptying_history() -> None:
    """Si se vacía el historial, el siguiente índice vuelve a ser 1."""
    state = SessionState()
    state.record("1", Decimal("1"), 28, "HALF_UP")
    state.undo()

    state.record("2", Decimal("2"), 28, "HALF_UP")

    assert [entry.index for entry in state.history] == [1]


def test_memory_add_and_subtract_do_not_record_history() -> None:
    """M+ y M- modifican la memoria sin generar entradas de historial."""
    state = SessionState()
    state.record("1+1", Decimal("2"), 28, "HALF_UP")
    history_before = state.history_view()

    state.memory_add(Decimal("5"))
    state.memory_subtract(Decimal("2"))

    assert state.memory == Decimal("3")
    assert state.history_view() == history_before
    assert state.ans == Decimal("2")


def test_memory_is_cumulative() -> None:
    """Varios M+ y M- seguidos se acumulan sobre la memoria inicial."""
    state = SessionState()

    state.memory_add(Decimal("1.5"))
    state.memory_add(Decimal("2.25"))
    state.memory_subtract(Decimal("0.75"))

    assert state.memory == Decimal("3.0")
    assert state.history == []


def test_session_sequence_keeps_ans_and_memory_independent() -> None:
    """La secuencia evaluar, M+, evaluar, deshacer conserva ANS y memoria."""
    state = SessionState()
    state.record("10/4", Decimal("2.5"), 28, "HALF_UP")
    state.memory_add(Decimal("2.5"))
    state.record("2^3", Decimal("8"), 28, "HALF_UP")
    state.memory_add(Decimal("1"))

    removed = state.undo()

    assert removed is not None
    assert removed.expression == "2^3"
    assert state.ans == Decimal("2.5")
    assert state.memory == Decimal("3.5")
    assert state.repeat_expression() == "10/4"


def test_repeat_expression_returns_last_without_changing_history() -> None:
    """Repetir solo devuelve la expresión; no evalúa ni registra."""
    state = SessionState()
    state.record("1+1", Decimal("2"), 28, "HALF_UP")
    state.record("2*3", Decimal("6"), 28, "HALF_UP")
    history_before = state.history_view()

    assert state.repeat_expression() == "2*3"
    assert state.history_view() == history_before
    assert state.ans == Decimal("6")


def test_repeat_expression_is_none_with_empty_history() -> None:
    """Repetir sin historial no produce error y devuelve None."""
    state = SessionState()

    assert state.repeat_expression() is None


@pytest.mark.parametrize(
    "result",
    [Decimal("-12.5"), Decimal("0"), Decimal("0.1")],
    ids=["negativo", "cero", "decimal"],
)
def test_records_negative_zero_and_decimal_results(result: Decimal) -> None:
    """Se admiten resultados negativos, cero y decimales sin alterarlos."""
    state = SessionState()

    state.record("expresion", result, 28, "HALF_UP")

    assert state.ans == result
    assert state.history[0].result == result


def test_history_view_is_a_safe_snapshot() -> None:
    """La vista no expone la lista interna y no cambia con registros posteriores."""
    state = SessionState()
    state.record("1+1", Decimal("2"), 28, "HALF_UP")

    view = state.history_view()

    assert isinstance(view, tuple)
    assert view is not state.history
    assert view == (state.history[0],)

    state.record("2+2", Decimal("4"), 28, "HALF_UP")

    assert len(view) == 1
    assert len(state.history) == 2


def test_history_entry_is_immutable() -> None:
    """Una entrada del historial no puede modificarse después de crearse."""
    entry = HistoryEntry(
        index=1,
        expression="1+1",
        result=Decimal("2"),
        precision=28,
        rounding="HALF_UP",
    )

    with pytest.raises(AttributeError):
        entry.result = Decimal("0")
