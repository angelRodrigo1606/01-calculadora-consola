"""Pruebas del bucle interactivo: prompt, EOF, Ctrl-C y continuidad."""

from __future__ import annotations

import io
import sys

import pytest

from calculator import cli
from calculator.cli import PROMPT, main


class _TtyStdin(io.StringIO):
    """Entrada simulada que se declara terminal."""

    def isatty(self) -> bool:
        return True


class _InterruptingStdin(io.StringIO):
    """Entrada que lanza ``KeyboardInterrupt`` en la primera lectura."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self._interrupted = False

    def readline(self, size: int = -1) -> str:
        if not self._interrupted:
            self._interrupted = True
            raise KeyboardInterrupt
        return super().readline(size)


class _FailingStdin(io.StringIO):
    """Entrada cuya lectura falla con un error del sistema."""

    def readline(self, size: int = -1) -> str:
        raise OSError("fallo de lectura")


def _run(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    text: str,
    argv: list[str] | None = None,
) -> tuple[int, str, str]:
    """Simula una sesión interactiva con la entrada indicada."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    code = main(argv or [])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_session_evaluates_and_quits(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una sesión con :q imprime el resultado y termina con 0."""
    code, out, err = _run(monkeypatch, capsys, "2+2\n:q\n")

    assert (code, out, err) == (0, "4\n", "")


def test_eof_exits_with_zero(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """El fin de entrada termina la sesión con 0 sin necesidad de comando."""
    code, out, err = _run(monkeypatch, capsys, "")

    assert (code, out, err) == (0, "", "")


def test_last_line_without_newline_is_evaluated(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una última línea sin salto de línea se evalúa antes del EOF."""
    code, out, _err = _run(monkeypatch, capsys, "6*7")

    assert (code, out) == (0, "42\n")


def test_empty_lines_produce_no_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Las líneas vacías o con solo espacios se ignoran."""
    code, out, err = _run(monkeypatch, capsys, "\n   \n\t\n:q\n")

    assert (code, out, err) == (0, "", "")


def test_error_then_continue(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Un error va a stderr y la sesión sigue evaluando con código final 0."""
    code, out, err = _run(monkeypatch, capsys, "1+\n2+2\n:q\n")

    assert code == 0
    assert out == "4\n"
    assert "error de sintaxis" in err
    assert "Traceback" not in err


def test_errors_do_not_lose_ans(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Un error aritmético no modifica ANS ni el historial."""
    code, out, err = _run(monkeypatch, capsys, "2+2\n1/0\nANS+1\n:q\n")

    assert code == 0
    assert out == "4\n5\n"
    assert "división entre cero" in err


def test_state_is_persistent_between_lines(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """ANS y MEM sobreviven entre evaluaciones de la misma sesión."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\nANS*2\nMEM+5\n:q\n")

    assert code == 0
    assert out == "4\n8\n5\n"


def test_no_prompt_when_stdin_is_not_a_tty(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Con una entrada que no es terminal no se imprime el prompt."""
    code, out, _err = _run(monkeypatch, capsys, "2+2\n:q\n")

    assert code == 0
    assert PROMPT not in out


def test_prompt_is_printed_when_stdin_is_a_tty(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Con un terminal se muestra el prompt antes de cada línea."""
    monkeypatch.setattr(sys, "stdin", _TtyStdin("2+2\n:q\n"))

    code = main([])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out == f"{PROMPT}4\n{PROMPT}"
    assert captured.err == ""


def test_keyboard_interrupt_returns_to_the_prompt(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ctrl-C descarta la línea actual y la sesión continúa."""
    monkeypatch.setattr(sys, "stdin", _InterruptingStdin("1+1\n:q\n"))

    code = main([])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out == "\n2\n"
    assert captured.err == ""


def test_keyboard_interrupt_during_processing_returns_to_the_prompt(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ctrl-C durante el procesamiento descarta la operación en curso."""
    original = cli._process_line
    calls = 0

    def interrupt_once(session: object, line: str) -> bool:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise KeyboardInterrupt
        return original(session, line)

    monkeypatch.setattr(cli, "_process_line", interrupt_once)

    code, out, err = _run(monkeypatch, capsys, "2+2\n1+1\n:q\n")

    assert code == 0
    assert out == "\n2\n"
    assert err == ""


def test_length_limit_reports_and_continues(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una línea demasiado larga se informa sin terminar la sesión."""
    code, out, err = _run(monkeypatch, capsys, "12345\n1+1\n:q\n", ["--max-length", "3"])

    assert code == 0
    assert out == "2\n"
    assert "longitud máxima" in err


def test_depth_limit_reports_and_continues(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una expresión demasiado anidada se informa sin terminar la sesión."""
    code, out, err = _run(monkeypatch, capsys, "((1))\n1+1\n:q\n", ["--max-depth", "2"])

    assert code == 0
    assert out == "2\n"
    assert "profundidad máxima" in err


def test_read_failure_returns_code_5(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Un fallo de lectura se informa como error de entrada con código 5."""
    monkeypatch.setattr(sys, "stdin", _FailingStdin())

    code = main([])
    captured = capsys.readouterr()

    assert code == 5
    assert captured.out == ""
    assert "error de entrada" in captured.err
    assert "Traceback" not in captured.err


def test_startup_error_in_interactive_mode_returns_usage_code(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una configuración inválida impide arrancar la sesión interactiva."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("2+2\n"))

    code = main(["-p", "0"])
    captured = capsys.readouterr()

    assert code == 2
    assert captured.out == ""
    assert "precisión" in captured.err
