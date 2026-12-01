"""Pruebas del modo no interactivo de la CLI: flags, salida y códigos."""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest

from calculator import cli
from calculator.cli import main
from calculator.errors import RegistryError


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    """Ejecuta ``main`` y devuelve código, stdout y stderr."""
    code = main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.mark.parametrize(
    ("argv", "expected_stdout"),
    [
        (["2+3"], "5\n"),
        (["0.1+0.2"], "0.3\n"),
        (["  2 + 3 * 4  "], "14\n"),
        (["2^3^2"], "512\n"),
        (["-2^2"], "-4\n"),
        (["-p", "5", "-2^2"], "-4\n"),
        (["(-2)^2"], "4\n"),
        (["2^-2"], "0.25\n"),
        (["-7 % 3"], "2\n"),
        (["max(1, 5, 3)"], "5\n"),
        (["abs(-7.5)"], "7.5\n"),
        (["MEM"], "0\n"),
        (["-5"], "-5\n"),
        (["--", "-5+2"], "-3\n"),
    ],
)
def test_non_interactive_prints_only_the_result(
    argv: list[str],
    expected_stdout: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una evaluación correcta escribe solo el resultado y devuelve 0."""
    code, out, err = _run(argv, capsys)

    assert code == 0
    assert out == expected_stdout
    assert err == ""


def test_expression_is_evaluated_with_a_clean_state(capsys: pytest.CaptureFixture[str]) -> None:
    """El modo no interactivo no arrastra ANS de una sesión anterior."""
    assert main(["2+2"]) == 0
    capsys.readouterr()

    code, out, err = _run(["ANS"], capsys)

    assert code == 4
    assert out == ""
    assert "ANS no está definido" in err


def test_precision_flag_changes_the_result(capsys: pytest.CaptureFixture[str]) -> None:
    """La precisión se aplica al contexto decimal de la evaluación."""
    code, out, _err = _run(["-p", "5", "1/3"], capsys)
    assert (code, out) == (0, "0.33333\n")

    code, out, _err = _run(["--precision", "2", "1/8"], capsys)
    assert (code, out) == (0, "0.13\n")


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("HALF_UP", "0.13\n"),
        ("HALF_EVEN", "0.12\n"),
        ("HALF_DOWN", "0.12\n"),
        ("UP", "0.13\n"),
        ("DOWN", "0.12\n"),
        ("CEILING", "0.13\n"),
        ("FLOOR", "0.12\n"),
        ("05UP", "0.12\n"),
    ],
)
def test_every_rounding_mode_is_accepted(
    mode: str,
    expected: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Cada modo documentado se admite y produce su redondeo."""
    code, out, err = _run(["-p", "2", "-r", mode, "1/8"], capsys)

    assert code == 0
    assert out == expected
    assert err == ""


def test_rounding_mode_is_case_insensitive(capsys: pytest.CaptureFixture[str]) -> None:
    """El modo de redondeo se normaliza a mayúsculas."""
    code, out, _err = _run(["-p", "2", "-r", "half_even", "1/8"], capsys)

    assert (code, out) == (0, "0.12\n")


@pytest.mark.parametrize(
    ("argv", "stderr_fragment", "expected_code"),
    [
        (["-p", "0", "1"], "precisión", 2),
        (["-p", "1001", "1"], "precisión", 2),
        (["-p", "abc", "1"], "invalid int value", 2),
        (["-r", "NOPE", "1"], "redondeo", 2),
        (["--max-length", "0", "1"], "max-length", 2),
        (["--max-length", "-3", "1"], "max-length", 2),
        (["--max-depth", "0", "1"], "max-depth", 2),
        (["--nope", "1"], "unrecognized arguments", 2),
        (["1", "2"], "unrecognized arguments", 2),
        ([":history"], "comandos", 2),
        (["  :q"], "comandos", 2),
    ],
)
def test_usage_errors_return_code_2(
    argv: list[str],
    stderr_fragment: str,
    expected_code: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Los flags y argumentos inválidos son errores de uso con código 2."""
    code, out, err = _run(argv, capsys)

    assert code == expected_code
    assert out == ""
    assert stderr_fragment in err
    assert "Traceback" not in err


def test_colon_precedes_the_length_limit(capsys: pytest.CaptureFixture[str]) -> None:
    """Un comando en modo no interactivo es uso aunque exceda la longitud."""
    code, out, err = _run(["--max-length", "1", ":history"], capsys)

    assert (code, out) == (2, "")
    assert "comandos" in err


@pytest.mark.parametrize(
    ("argv", "stderr_fragment", "expected_code"),
    [
        (["1+"], "columna", 3),
        (["(2*"], "operando", 3),
        (["1.2.3"], "número", 3),
        (["1:2"], "comando", 3),
        (["1/0"], "división entre cero", 4),
        (["1%0"], "cero", 4),
        (["0^-1"], "cero", 4),
        (["(-2)^0.5"], "base negativa", 4),
        (["hola"], "constante desconocida", 4),
        (["foo(1)"], "función desconocida", 4),
        (["12", "--max-length", "1"], "longitud", 5),
        (["((1))", "--max-depth", "2"], "profundidad", 5),
    ],
)
def test_runtime_errors_return_their_code(
    argv: list[str],
    stderr_fragment: str,
    expected_code: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Cada error controlado conserva su código y se informa en ``stderr``."""
    code, out, err = _run(argv, capsys)

    assert code == expected_code
    assert out == ""
    assert stderr_fragment in err
    assert "Traceback" not in err


def test_syntax_error_shows_the_expression_and_caret(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """El error de sintaxis incluye la columna, la expresión y el caret."""
    code, out, err = _run(["1+"], capsys)

    assert code == 3
    assert out == ""
    assert "columna 3" in err
    assert "1+" in err
    assert "^" in err


def test_max_length_boundary_is_inclusive(capsys: pytest.CaptureFixture[str]) -> None:
    """La longitud máxima admite exactamente ese número de caracteres."""
    code, out, err = _run(["1", "--max-length", "1"], capsys)
    assert (code, out, err) == (0, "1\n", "")

    code, out, _err = _run(["12", "--max-length", "1"], capsys)
    assert (code, out) == (5, "")


def test_length_is_checked_before_tokenizing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una entrada demasiado larga no llega al tokenizador."""
    called = False

    def fail_tokenize(*_args: object, **_kwargs: object) -> None:
        nonlocal called
        called = True
        raise AssertionError("no se debe tokenizar una entrada demasiado larga")

    monkeypatch.setattr(cli, "tokenize", fail_tokenize)

    code, out, _err = _run(["--max-length", "1", "12"], capsys)

    assert not called
    assert (code, out) == (5, "")


def test_registry_error_returns_code_6(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Un registro inválido al arrancar se informa como error de extensión."""

    def fail_registry() -> None:
        raise RegistryError("registro inválido")

    monkeypatch.setattr(cli, "build_registry", fail_registry)

    code, out, err = _run(["1+1"], capsys)

    assert code == 6
    assert out == ""
    assert "extensión" in err
    assert "Traceback" not in err


def test_unexpected_error_returns_code_1_without_traceback(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Una excepción inesperada no muestra traceback y devuelve 1."""

    def fail_registry() -> None:
        raise RuntimeError("fallo inesperado")

    monkeypatch.setattr(cli, "build_registry", fail_registry)

    code, out, err = _run(["1+1"], capsys)

    assert code == 1
    assert out == ""
    assert "error interno inesperado" in err
    assert "Traceback" not in err
    assert "fallo inesperado" not in err


@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_help_exits_with_zero(flag: str, capsys: pytest.CaptureFixture[str]) -> None:
    """La ayuda se imprime en ``stdout`` y termina con éxito."""
    code, out, err = _run([flag], capsys)

    assert code == 0
    assert "usage: calc" in out
    assert "--precision" in out
    assert "--max-depth" in out
    assert err == ""


def test_help_is_generated_without_side_effects(capsys: pytest.CaptureFixture[str]) -> None:
    """Pedir ayuda dos veces produce exactamente la misma salida."""
    assert main(["--help"]) == 0
    first = capsys.readouterr().out

    assert main(["-h"]) == 0
    second = capsys.readouterr().out

    assert first == second


def test_module_entry_point_uses_main() -> None:
    """``python -m calculator`` devuelve el resultado y el código correcto."""
    result = subprocess.run(
        [sys.executable, "-m", "calculator", "2+3"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout == "5\n"
    assert result.stderr == ""


def test_installed_entry_point_is_available() -> None:
    """El script ``calc`` instalado por el proyecto ejecuta la calculadora."""
    executable = shutil.which("calc")
    if executable is None:
        pytest.skip("el entry point 'calc' no está disponible en PATH")

    result = subprocess.run(
        [executable, "2+3"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout == "5\n"
    assert result.stderr == ""
