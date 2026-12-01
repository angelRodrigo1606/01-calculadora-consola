"""Pruebas de los comandos interactivos: historial, ANS, memoria y salida."""

from __future__ import annotations

import io
import sys

import pytest

from calculator.cli import main


def _run(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    text: str,
    argv: list[str] | None = None,
) -> tuple[int, str, str]:
    """Simula una sesión interactiva con los comandos indicados."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    code = main(argv or [])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_help_lists_operators_commands_and_codes(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:help muestra operadores, funciones, comandos, flags y códigos."""
    code, out, err = _run(monkeypatch, capsys, ":help\n:q\n")

    assert code == 0
    assert err == ""
    assert "usage: calc" in out
    assert "--precision" in out
    assert "Operadores:" in out
    operator_line = next(line for line in out.splitlines() if line.startswith("Operadores:"))
    assert all(symbol in operator_line for symbol in ("+", "-", "*", "/", "%", "^"))
    assert "Funciones: abs, max, min" in out
    assert "Comandos interactivos:" in out
    assert ":history" in out
    assert "Códigos de salida:" in out


def test_history_is_empty_initially(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:history informa de que no hay operaciones en lugar de fallar."""
    code, out, err = _run(monkeypatch, capsys, ":history\n:q\n")

    assert (code, out, err) == (0, "no hay operaciones en el historial\n", "")


def test_history_lists_index_expression_and_result(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:history enumera cada operación con su índice y su resultado."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\n3*3\n:history\n:q\n")

    assert code == 0
    assert out == "4\n9\n1: 2+2 = 4\n2: 3*3 = 9\n"


def test_repeat_without_history_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:repeat sin historial se informa en stderr y no termina la sesión."""
    code, out, err = _run(monkeypatch, capsys, ":repeat\n2+2\n:q\n")

    assert code == 0
    assert out == "4\n"
    assert "no hay operaciones en el historial que repetir" in err


def test_repeat_evaluates_again_and_records_a_new_entry(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:repeat vuelve a evaluar la última expresión y registra otra entrada."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\n:repeat\n:history\n:q\n")

    assert code == 0
    assert out == "4\n4\n1: 2+2 = 4\n2: 2+2 = 4\n"


def test_repeat_uses_the_new_last_entry_after_undo(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Tras deshacer, :repeat reevalúa la entrada que queda como última."""
    code, out, _err = _run(monkeypatch, capsys, "1+1\n2+2\n:undo\n:repeat\n:history\n:q\n")

    assert code == 0
    assert out == ("2\n4\ndeshecho: 2: 2+2 = 4\n2\n1: 1+1 = 2\n2: 1+1 = 2\n")


def test_undo_removes_the_last_entry_and_restores_ans(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:undo elimina la última entrada, muestra qué borró y restaura ANS."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\n3+3\n:undo\n:ans\n:history\n:q\n")

    assert code == 0
    assert out == ("4\n6\ndeshecho: 2: 3+3 = 6\nANS = 4\n1: 2+2 = 4\n")


def test_undo_without_history_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:undo sin historial se notifica sin salir de la sesión."""
    code, out, err = _run(monkeypatch, capsys, ":undo\n:q\n")

    assert code == 0
    assert out == ""
    assert "no hay operaciones en el historial que deshacer" in err


def test_undo_of_the_only_entry_clears_ans(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Deshacer la única entrada deja ANS otra vez sin definir."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\n:undo\n:ans\n:q\n")

    assert code == 0
    assert out == "4\ndeshecho: 1: 2+2 = 4\nANS no está definido\n"


def test_ans_is_undefined_initially(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:ans avisa de que ANS no existe antes de la primera evaluación."""
    code, out, err = _run(monkeypatch, capsys, ":ans\n:q\n")

    assert (code, out, err) == (0, "ANS no está definido\n", "")


def test_ans_shows_the_last_result(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:ans muestra el resultado de la última evaluación correcta."""
    code, out, _err = _run(monkeypatch, capsys, "6*7\n:ans\n:q\n")

    assert (code, out) == (0, "42\nANS = 42\n")


def test_mem_shows_zero_initially(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """La memoria M empieza en 0 y puede consultarse."""
    code, out, err = _run(monkeypatch, capsys, ":mem\n:q\n")

    assert (code, out, err) == (0, "M = 0\n", "")


def test_memory_add_with_an_expression(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:m+ evalúa su argumento y lo suma a la memoria."""
    code, out, _err = _run(monkeypatch, capsys, "10\n:m+ 2*3\n:mem\n:q\n")

    assert (code, out) == (0, "10\nM = 6\nM = 6\n")


def test_memory_subtract_with_an_expression(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:m- evalúa su argumento y lo resta de la memoria."""
    code, out, _err = _run(monkeypatch, capsys, "10\n:m- 3\n:mem\n:q\n")

    assert (code, out) == (0, "10\nM = -3\nM = -3\n")


def test_memory_add_uses_ans_without_argument(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:m+ sin argumento usa el valor actual de ANS."""
    code, out, _err = _run(monkeypatch, capsys, "10\n:m+\n:mem\n:q\n")

    assert (code, out) == (0, "10\nM = 10\nM = 10\n")


def test_memory_subtract_uses_ans_without_argument(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:m- sin argumento usa el valor actual de ANS."""
    code, out, _err = _run(monkeypatch, capsys, "10\n:m-\n:mem\n:q\n")

    assert (code, out) == (0, "10\nM = -10\nM = -10\n")


def test_memory_commands_do_not_record_history(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Las operaciones de memoria no generan entradas de historial."""
    code, out, _err = _run(monkeypatch, capsys, "10\n:m+ 2\n:history\n:q\n")

    assert (code, out) == (0, "10\nM = 2\n1: 10 = 10\n")


def test_undo_does_not_revert_memory(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Deshacer no revierte las operaciones de memoria."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\n:m+ 5\n:undo\n:mem\n:q\n")

    assert (code, out) == (0, "4\nM = 5\ndeshecho: 1: 2+2 = 4\nM = 5\n")


def test_memory_without_ans_and_argument_is_undefined(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """:m+ y :m- sin argumento y sin ANS producen un error aritmético."""
    code, out, err = _run(monkeypatch, capsys, ":m+\n:m-\n:mem\n:q\n")

    assert code == 0
    assert out == "M = 0\n"
    assert err.count("ANS no está definido") == 2
    assert "Traceback" not in err


def test_unknown_command_suggests_help(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Un comando desconocido se informa con una sugerencia de :help."""
    code, out, err = _run(monkeypatch, capsys, ":nope\n2+2\n:q\n")

    assert code == 0
    assert out == "4\n"
    assert "comando desconocido: :nope" in err
    assert ":help" in err


def test_command_names_are_case_sensitive(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Los comandos documentados en minúsculas no admiten mayúsculas."""
    code, out, err = _run(monkeypatch, capsys, ":HELP\n:q\n")

    assert code == 0
    assert out == ""
    assert "comando desconocido: :HELP" in err


def test_empty_command_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una línea con solo ':' no es un comando válido."""
    code, out, err = _run(monkeypatch, capsys, ":\n:q\n")

    assert code == 0
    assert out == ""
    assert "comando desconocido" in err


def test_colon_inside_an_expression_is_a_lexical_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """':' solo es comando al inicio; en medio es un error de sintaxis."""
    code, out, err = _run(monkeypatch, capsys, "1:2\n2+2\n:q\n")

    assert code == 0
    assert out == "4\n"
    assert "error de sintaxis" in err
    assert "1:2" in err


def test_memory_argument_error_keeps_memory_and_session(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una expresión inválida en :m+ no altera la memoria ni cierra la sesión."""
    code, out, err = _run(monkeypatch, capsys, ":m+ 1+\n:mem\n2+2\n:q\n")

    assert code == 0
    assert out == "M = 0\n4\n"
    assert "error de sintaxis" in err
    assert "columna" in err


@pytest.mark.parametrize("command", [":quit", ":exit", ":q"])
def test_exit_commands_stop_processing_the_input(
    command: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Los tres alias de salida terminan con 0 e ignoran líneas posteriores."""
    code, out, err = _run(monkeypatch, capsys, f"1+1\n{command}\n9+9\n")

    assert (code, out, err) == (0, "2\n", "")
