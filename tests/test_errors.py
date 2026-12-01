"""Pruebas de la jerarquía de errores y los códigos de salida."""

from __future__ import annotations

import pytest

from calculator.errors import (
    CalcError,
    DivisionByZeroError,
    DomainError,
    EvalError,
    ExitCode,
    InputLimitError,
    LexError,
    NumericOverflowError,
    ParseError,
    RegistryError,
    UndefinedConstantError,
    UsageError,
)


def test_exit_codes_match_contract() -> None:
    """Los códigos de salida son estables y coinciden con el diseño."""
    assert ExitCode.SUCCESS == 0
    assert ExitCode.INTERNAL == 1
    assert ExitCode.USAGE == 2
    assert ExitCode.SYNTAX == 3
    assert ExitCode.ARITHMETIC == 4
    assert ExitCode.INPUT == 5
    assert ExitCode.EXTENSION == 6


@pytest.mark.parametrize(
    ("error_type", "code", "kind"),
    [
        (CalcError, ExitCode.INTERNAL, "interno"),
        (LexError, ExitCode.SYNTAX, "sintaxis"),
        (ParseError, ExitCode.SYNTAX, "sintaxis"),
        (EvalError, ExitCode.ARITHMETIC, "aritmético"),
        (DivisionByZeroError, ExitCode.ARITHMETIC, "aritmético"),
        (NumericOverflowError, ExitCode.ARITHMETIC, "aritmético"),
        (DomainError, ExitCode.ARITHMETIC, "aritmético"),
        (UndefinedConstantError, ExitCode.ARITHMETIC, "aritmético"),
        (RegistryError, ExitCode.EXTENSION, "extensión"),
        (UsageError, ExitCode.USAGE, "uso"),
        (InputLimitError, ExitCode.INPUT, "entrada"),
    ],
)
def test_subclasses_fix_code_and_kind(
    error_type: type[CalcError], code: ExitCode, kind: str
) -> None:
    """Cada subclase fija su código y su tipo legible por defecto."""
    error = error_type("mensaje de prueba")

    assert error.code == code
    assert error.kind == kind
    assert error.message == "mensaje de prueba"
    assert error.position is None
    assert str(error) == "mensaje de prueba"


def test_constructor_accepts_position_positionally_and_by_keyword() -> None:
    """La posición se puede indicar como segundo argumento o por nombre."""
    positional = ParseError("token inesperado", 3)
    keyword = ParseError("token inesperado", position=3)

    assert positional.position == 3
    assert keyword.position == 3


@pytest.mark.parametrize(
    "error_type",
    [
        DivisionByZeroError,
        NumericOverflowError,
        DomainError,
        UndefinedConstantError,
    ],
)
def test_arithmetic_errors_are_eval_errors(error_type: type[EvalError]) -> None:
    """Los errores aritméticos concretos heredan de EvalError."""
    assert issubclass(error_type, EvalError)
    assert issubclass(error_type, CalcError)


def test_render_includes_column_source_and_caret() -> None:
    """El render usa columna 1-based y alinea el caret con el carácter señalado."""
    error = ParseError("se esperaba un operando después de '*'", 4)

    assert error.render("1 + *") == (
        "error de sintaxis (columna 5): se esperaba un operando después de '*'\n  1 + *\n      ^"
    )


def test_render_first_character_uses_column_one() -> None:
    """La posición 0 se presenta como columna 1."""
    error = LexError("carácter inesperado '@'", 0)

    assert error.render("@") == "error de sintaxis (columna 1): carácter inesperado '@'\n  @\n  ^"


def test_render_without_position_omits_caret() -> None:
    """Sin posición no se imprime ni columna ni línea de caret."""
    error = ParseError("paréntesis sin cerrar")

    assert error.render("(1+2") == "error de sintaxis: paréntesis sin cerrar"


def test_render_places_caret_at_end_when_position_is_after_last_character() -> None:
    """Una posición al final o más allá deja el caret tras el último carácter."""
    expected = "error de sintaxis (columna 3): expresión incompleta\n  1+\n    ^"

    assert ParseError("expresión incompleta", 2).render("1+") == expected
    assert ParseError("expresión incompleta", 99).render("1+") == expected


def test_render_does_not_duplicate_kind_prefix_in_message() -> None:
    """El prefijo de tipo aparece una sola vez, en la cabecera."""
    message = "se esperaba un operando después de '+'"
    error = ParseError(message, 2)

    rendered = error.render("1+")

    assert rendered.count("error de sintaxis") == 1
    assert rendered.splitlines()[0] == f"error de sintaxis (columna 3): {message}"
    assert error.message == message


def test_with_position_returns_self_when_position_already_set() -> None:
    """Si el error ya tiene posición, no se crea una copia."""
    error = EvalError("división entre cero", 3)

    returned = error.with_position(7)

    assert returned is error
    assert error.position == 3


@pytest.mark.parametrize(
    ("error_type", "code", "kind"),
    [
        (CalcError, ExitCode.INTERNAL, "interno"),
        (LexError, ExitCode.SYNTAX, "sintaxis"),
        (ParseError, ExitCode.SYNTAX, "sintaxis"),
        (EvalError, ExitCode.ARITHMETIC, "aritmético"),
        (DivisionByZeroError, ExitCode.ARITHMETIC, "aritmético"),
        (RegistryError, ExitCode.EXTENSION, "extensión"),
        (UsageError, ExitCode.USAGE, "uso"),
        (InputLimitError, ExitCode.INPUT, "entrada"),
    ],
)
def test_with_position_copies_type_message_code_and_kind(
    error_type: type[CalcError], code: ExitCode, kind: str
) -> None:
    """Sin posición, se copia el mismo tipo conservando mensaje, código y kind."""
    original = error_type("mensaje original")

    copy = original.with_position(7)

    assert copy is not original
    assert type(copy) is error_type
    assert copy.position == 7
    assert copy.message == "mensaje original"
    assert copy.code == code
    assert copy.kind == kind
    assert original.position is None
