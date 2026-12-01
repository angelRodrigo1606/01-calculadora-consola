"""Pruebas del núcleo numérico: contexto, redondeo, finitud y formato."""

from __future__ import annotations

import decimal
from decimal import Decimal, localcontext

import pytest

from calculator.errors import DomainError, NumericOverflowError, UsageError
from calculator.numeric import (
    EMAX,
    EMIN,
    MAX_PRECISION,
    MIN_PRECISION,
    ROUNDING_MODES,
    SCIENTIFIC_THRESHOLD,
    build_context,
    ensure_finite,
    format_result,
    validate_precision,
    validate_rounding,
)

EXPECTED_MODES = {
    "HALF_UP": decimal.ROUND_HALF_UP,
    "HALF_EVEN": decimal.ROUND_HALF_EVEN,
    "HALF_DOWN": decimal.ROUND_HALF_DOWN,
    "UP": decimal.ROUND_UP,
    "DOWN": decimal.ROUND_DOWN,
    "CEILING": decimal.ROUND_CEILING,
    "FLOOR": decimal.ROUND_FLOOR,
    "05UP": decimal.ROUND_05UP,
}


def test_rounding_modes_map_every_supported_name() -> None:
    """El mapa contiene exactamente los ocho modos del diseño."""
    assert dict(ROUNDING_MODES) == EXPECTED_MODES


def test_rounding_modes_lookup_ignores_case() -> None:
    """La búsqueda en el mapa no distingue mayúsculas de minúsculas."""
    for name, constant in EXPECTED_MODES.items():
        assert ROUNDING_MODES[name.lower()] == constant
        assert ROUNDING_MODES[name.swapcase()] == constant
        assert name.lower() in ROUNDING_MODES
        assert ROUNDING_MODES.get(name.lower()) == constant


def test_rounding_modes_report_unknown_names() -> None:
    """Un nombre no registrado no se resuelve en el mapa."""
    with pytest.raises(KeyError):
        ROUNDING_MODES["NOPE"]
    assert "NOPE" not in ROUNDING_MODES
    assert ROUNDING_MODES.get("NOPE") is None


def test_build_context_sets_precision_limits_and_rounding() -> None:
    """El contexto respeta precisión, rango y modo solicitados."""
    context = build_context(28, "HALF_UP")

    assert context.prec == 28
    assert context.Emax == 999_999 == EMAX
    assert context.Emin == -999_999 == EMIN
    assert context.rounding == decimal.ROUND_HALF_UP


def test_build_context_accepts_rounding_with_any_case() -> None:
    """El contexto se construye igual con el nombre en minúsculas."""
    assert build_context(5, "half_even").rounding == decimal.ROUND_HALF_EVEN
    assert build_context(5, "05up").rounding == decimal.ROUND_05UP


@pytest.mark.parametrize("precision", [1, 28, 1000])
def test_build_context_accepts_boundary_precisions(precision: int) -> None:
    """Se admiten la precisión mínima, la común y la máxima."""
    assert build_context(precision, "HALF_UP").prec == precision


def test_build_context_traps_arithmetic_errors() -> None:
    """El contexto convierte en excepción los tres errores declarados."""
    context = build_context(28, "HALF_UP")

    with localcontext(context), pytest.raises(decimal.DivisionByZero):
        Decimal(1) / Decimal(0)
    with localcontext(context), pytest.raises(decimal.InvalidOperation):
        Decimal(0) / Decimal(0)
    with localcontext(context), pytest.raises(decimal.Overflow):
        Decimal("1E+999999") * Decimal(10)


@pytest.mark.parametrize(
    ("mode", "operand", "expected"),
    [
        ("HALF_UP", "2.5", "3"),
        ("HALF_UP", "-2.5", "-3"),
        ("HALF_UP", "3.5", "4"),
        ("HALF_EVEN", "2.5", "2"),
        ("HALF_EVEN", "-2.5", "-2"),
        ("HALF_EVEN", "3.5", "4"),
        ("HALF_DOWN", "2.5", "2"),
        ("HALF_DOWN", "-2.5", "-2"),
        ("HALF_DOWN", "3.5", "3"),
        ("UP", "2.1", "3"),
        ("UP", "-2.1", "-3"),
        ("DOWN", "2.9", "2"),
        ("DOWN", "-2.9", "-2"),
        ("CEILING", "2.1", "3"),
        ("CEILING", "-2.1", "-2"),
        ("FLOOR", "2.1", "2"),
        ("FLOOR", "-2.1", "-3"),
        ("05UP", "0.55", "0.6"),
        ("05UP", "2.5", "2"),
        ("05UP", "5.5", "6"),
    ],
)
def test_build_context_applies_rounding_on_ties(mode: str, operand: str, expected: str) -> None:
    """Cada modo redondea los empates y los extremos como en ``decimal``."""
    with localcontext(build_context(1, mode)):
        assert +Decimal(operand) == Decimal(expected)


@pytest.mark.parametrize("precision", [1, 28, 1000])
def test_validate_precision_accepts_the_supported_range(precision: int) -> None:
    """La precisión dentro del rango se devuelve sin cambios."""
    assert validate_precision(precision) == precision


@pytest.mark.parametrize("precision", [0, -1, 1001, 10_000])
def test_validate_precision_rejects_out_of_range_values(precision: int) -> None:
    """La precisión fuera de rango es un error de uso con código 2."""
    with pytest.raises(UsageError) as error:
        validate_precision(precision)

    assert error.value.code == 2
    assert f"entre {MIN_PRECISION} y {MAX_PRECISION}" in error.value.message
    assert str(precision) in error.value.message


@pytest.mark.parametrize("precision", [True, 28.0, "28", None])
def test_validate_precision_rejects_non_integer_values(precision: object) -> None:
    """La precisión debe ser un entero real, no un booleano ni una cadena."""
    with pytest.raises(UsageError) as error:
        validate_precision(precision)  # type: ignore[arg-type]

    assert error.value.code == 2
    assert "entero" in error.value.message


@pytest.mark.parametrize(
    ("rounding", "expected"),
    [
        ("HALF_UP", "HALF_UP"),
        ("half_up", "HALF_UP"),
        ("Half_Down", "HALF_DOWN"),
        ("half_even", "HALF_EVEN"),
        ("ceiling", "CEILING"),
        ("05up", "05UP"),
    ],
)
def test_validate_rounding_normalizes_known_modes(rounding: str, expected: str) -> None:
    """El modo válido se devuelve con su nombre canónico en mayúsculas."""
    assert validate_rounding(rounding) == expected


@pytest.mark.parametrize("rounding", ["NOPE", "ROUND_HALF_UP", "", "half up"])
def test_validate_rounding_rejects_unknown_modes(rounding: str) -> None:
    """Un modo desconocido es un error de uso que enumera los admitidos."""
    with pytest.raises(UsageError) as error:
        validate_rounding(rounding)

    assert error.value.code == 2
    assert "desconocido" in error.value.message
    for mode in EXPECTED_MODES:
        assert mode in error.value.message


@pytest.mark.parametrize("rounding", [3, None])
def test_validate_rounding_rejects_non_text_values(rounding: object) -> None:
    """El modo de redondeo debe ser una cadena."""
    with pytest.raises(UsageError) as error:
        validate_rounding(rounding)  # type: ignore[arg-type]

    assert error.value.code == 2
    assert "texto" in error.value.message


@pytest.mark.parametrize(
    ("precision", "rounding"),
    [(0, "HALF_UP"), (1001, "HALF_UP"), (28, "NOPE"), (28, "half up")],
)
def test_build_context_rejects_invalid_configuration(precision: int, rounding: str) -> None:
    """El contexto no se construye con una configuración inválida."""
    with pytest.raises(UsageError) as error:
        build_context(precision, rounding)

    assert error.value.code == 2


def test_ensure_finite_returns_finite_values_unchanged() -> None:
    """Un valor finito se devuelve tal cual, sin copiarlo."""
    value = Decimal("0.30")
    assert ensure_finite(value, 3) is value


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("sNaN")])
def test_ensure_finite_converts_nan_to_domain_error(value: Decimal) -> None:
    """NaN no es un número real: se convierte en error de dominio."""
    with pytest.raises(DomainError) as error:
        ensure_finite(value, 7)

    assert error.value.code == 4
    assert error.value.position == 7
    assert "número real" in error.value.message


@pytest.mark.parametrize("value", [Decimal("Infinity"), Decimal("-Infinity")])
def test_ensure_finite_converts_infinity_to_overflow(value: Decimal) -> None:
    """Infinity excede el rango: se convierte en error de desbordamiento."""
    with pytest.raises(NumericOverflowError) as error:
        ensure_finite(value, 4)

    assert error.value.code == 4
    assert error.value.position == 4
    assert "rango" in error.value.message


def test_ensure_finite_keeps_missing_position() -> None:
    """Si no hay posición, el error queda sin posición."""
    with pytest.raises(NumericOverflowError) as error:
        ensure_finite(Decimal("Infinity"), None)

    assert error.value.position is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.30", "0.3"),
        ("5.00", "5"),
        ("123.4500", "123.45"),
        ("-2.500", "-2.5"),
        ("0.1", "0.1"),
        ("1E+2", "100"),
        ("100", "100"),
        ("1E-7", "0.0000001"),
    ],
)
def test_format_result_removes_trailing_zeros(value: str, expected: str) -> None:
    """La notación plana no conserva ceros finales ni punto sobrante."""
    assert format_result(Decimal(value)) == expected


@pytest.mark.parametrize("value", ["0", "-0", "0.00", "-0.00", "0E-10", "-0E+5"])
def test_format_result_normalizes_zero(value: str) -> None:
    """Cualquier representación del cero, incluido ``-0``, se muestra como ``0``."""
    assert format_result(Decimal(value)) == "0"


def test_format_result_keeps_flat_notation_at_the_threshold() -> None:
    """Una representación plana de exactamente 100 caracteres sigue siendo plana."""
    value = Decimal("1E+99")
    flat = format(value, "f")

    assert len(flat) == SCIENTIFIC_THRESHOLD
    assert format_result(value) == flat


def test_format_result_uses_scientific_notation_above_the_threshold() -> None:
    """Un entero cuya representación plana tiene 101 caracteres usa notación científica."""
    value = Decimal("1E+100")

    assert len(format(value, "f")) == SCIENTIFIC_THRESHOLD + 1
    assert format_result(value) == "1E+100"


def test_format_result_uses_scientific_notation_for_tiny_values() -> None:
    """Un valor positivo extremadamente pequeño supera el umbral plano."""
    value = Decimal("1E-100")

    assert len(format(value, "f")) > SCIENTIFIC_THRESHOLD
    assert format_result(value) == "1E-100"


def test_format_result_uses_scientific_notation_for_negative_extremes() -> None:
    """El signo cuenta como carácter al decidir la notación científica."""
    value = Decimal("-1E+100")

    assert len(format(value, "f")) == SCIENTIFIC_THRESHOLD + 2
    assert format_result(value) == "-1E+100"


def test_format_result_keeps_normal_magnitudes_flat() -> None:
    """Un valor corriente nunca usa notación científica."""
    assert format_result(Decimal("123456.789")) == "123456.789"
    assert format_result(Decimal("-0.000001")) == "-0.000001"


def test_build_context_does_not_mutate_the_global_context() -> None:
    """Construir y usar un contexto local no altera el contexto global."""
    before = decimal.getcontext()
    snapshot = (before.prec, before.rounding, before.Emax, before.Emin, tuple(before.traps))

    context = build_context(3, "FLOOR")
    with localcontext(context):
        assert +Decimal("1.2345") == Decimal("1.23")

    after = decimal.getcontext()
    assert (after.prec, after.rounding, after.Emax, after.Emin, tuple(after.traps)) == snapshot


def test_rounding_modes_ignore_non_text_keys() -> None:
    """Una clave que no es texto no resuelve ningún modo de redondeo."""
    assert 5 not in ROUNDING_MODES
    assert ROUNDING_MODES.get(5) is None  # type: ignore[arg-type]
