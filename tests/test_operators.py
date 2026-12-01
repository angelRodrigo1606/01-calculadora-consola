"""Pruebas de los operadores integrados y su semántica aritmética."""

from __future__ import annotations

import decimal
from collections.abc import Sequence
from decimal import Decimal, localcontext

import pytest

from calculator.errors import DivisionByZeroError, DomainError, NumericOverflowError, RegistryError
from calculator.operators import (
    MAX_POWER_EXPONENT,
    build_registry,
    decimal_modulo,
    guarded_power,
)
from calculator.registry import Associativity, OperatorKind, OperatorRegistry, OperatorSpec


@pytest.fixture()
def registry() -> OperatorRegistry:
    """Registro con los operadores integrados de la versión 1."""
    return build_registry()


def evaluate(
    registry: OperatorRegistry,
    symbol: str,
    *operands: str,
    kind: OperatorKind | None = None,
) -> Decimal:
    """Evalúa un operador registrado con operandos decimales exactos."""
    spec = registry.get(symbol, kind=kind)
    return spec.evaluate([Decimal(operand) for operand in operands])


def test_build_registry_contains_exactly_the_builtins(registry: OperatorRegistry) -> None:
    """El registro integrado tiene los seis símbolos y ninguna extensión."""
    assert registry.symbols() == ["%", "*", "+", "-", "/", "^"]
    assert set(registry.named()) == {"ABS", "MAX", "MIN"}
    assert "//" not in registry.symbols()
    assert "SQRT" not in registry.named()


@pytest.mark.parametrize(
    ("symbol", "precedence", "associativity"),
    [
        ("+", 10, Associativity.LEFT),
        ("-", 10, Associativity.LEFT),
        ("*", 20, Associativity.LEFT),
        ("/", 20, Associativity.LEFT),
        ("%", 20, Associativity.LEFT),
        ("^", 40, Associativity.RIGHT),
    ],
)
def test_infix_specs_match_design(
    registry: OperatorRegistry,
    symbol: str,
    precedence: int,
    associativity: Associativity,
) -> None:
    """Cada infijo tiene la precedencia y asociatividad documentadas."""
    spec = registry.get(symbol)

    assert spec.kind is OperatorKind.SYMBOLIC_INFIX
    assert spec.arity == 2
    assert spec.precedence == precedence
    assert spec.associativity is associativity


@pytest.mark.parametrize("symbol", ["+", "-"])
def test_prefix_specs_match_design(registry: OperatorRegistry, symbol: str) -> None:
    """Los prefijos tienen aridad uno, precedencia 30 y asocian a la derecha."""
    spec = registry.get(symbol, kind=OperatorKind.SYMBOLIC_PREFIX)

    assert spec.kind is OperatorKind.SYMBOLIC_PREFIX
    assert spec.arity == 1
    assert spec.precedence == 30
    assert spec.associativity is Associativity.RIGHT


@pytest.mark.parametrize(
    ("name", "arity"),
    [("ABS", 1), ("MAX", None), ("MIN", None)],
)
def test_named_specs_match_design(registry: OperatorRegistry, name: str, arity: int | None) -> None:
    """Las funciones tienen nombre, aridad y no son asociativas."""
    spec = registry.get(name)

    assert spec.kind is OperatorKind.NAMED
    assert spec.arity == arity
    assert spec.associativity is Associativity.NONE
    assert spec.precedence > 0


@pytest.mark.parametrize(
    ("symbol", "left", "right", "expected"),
    [
        ("+", "2", "3", "5"),
        ("-", "7", "2", "5"),
        ("*", "3", "4", "12"),
        ("/", "7", "2", "3.5"),
        ("^", "2", "10", "1024"),
    ],
)
def test_infix_evaluators(
    registry: OperatorRegistry,
    symbol: str,
    left: str,
    right: str,
    expected: str,
) -> None:
    """Cada infijo produce el valor decimal esperado."""
    result = evaluate(registry, symbol, left, right)

    assert isinstance(result, Decimal)
    assert result == Decimal(expected)


@pytest.mark.parametrize(
    ("symbol", "operand", "expected"),
    [("+", "3", "3"), ("-", "3", "-3"), ("-", "-3", "3")],
)
def test_prefix_evaluators(
    registry: OperatorRegistry, symbol: str, operand: str, expected: str
) -> None:
    """Los prefijos aplican el signo sin alterar el valor."""
    result = evaluate(
        registry,
        symbol,
        operand,
        kind=OperatorKind.SYMBOLIC_PREFIX,
    )

    assert result == Decimal(expected)


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("-7", "3", "2"),
        ("7", "-3", "-2"),
        ("7", "3", "1"),
        ("-7", "-3", "-1"),
        ("6", "3", "0"),
        ("-6", "3", "0"),
        ("6", "-3", "0"),
        ("1.5", "1", "0.5"),
        ("-1.5", "1", "0.5"),
        ("1.5", "-1", "-0.5"),
    ],
)
def test_decimal_modulo_follows_divisor_sign(left: str, right: str, expected: str) -> None:
    """El resto sigue el signo del divisor, igual que en Python."""
    assert decimal_modulo(Decimal(left), Decimal(right)) == Decimal(expected)


def test_decimal_modulo_normalizes_negative_zero() -> None:
    """Un resto cero se devuelve como Decimal(0) sin signo."""
    result = decimal_modulo(Decimal(6), Decimal(-3))

    assert result == Decimal(0)
    assert result.is_zero()
    assert not result.is_signed()


def test_decimal_modulo_is_exact_with_large_operands() -> None:
    """El cálculo no depende de la precisión del contexto."""
    left = Decimal(10**30 + 1)
    expected = Decimal((10**30 + 1) % 7)
    right = Decimal(7)

    assert decimal_modulo(left, right) == expected
    with localcontext() as context:
        context.prec = 5
        assert decimal_modulo(left, right) == expected


@pytest.mark.parametrize("divisor", ["0", "-0"])
def test_decimal_modulo_by_zero_raises_without_position(divisor: str) -> None:
    """El módulo entre cero es un error aritmético sin posición."""
    with pytest.raises(DivisionByZeroError) as exc_info:
        decimal_modulo(Decimal(1), Decimal(divisor))

    assert exc_info.value.position is None


@pytest.mark.parametrize(
    ("base", "exponent", "expected"),
    [
        ("2", "10", "1024"),
        ("2", "-2", "0.25"),
        ("-2", "2", "4"),
        ("-2", "3", "-8"),
        ("0", "0", "1"),
        ("0", "5", "0"),
        ("9", "0.5", "3"),
        ("0.5", "2", "0.25"),
        ("-2", "2.0", "4"),
    ],
)
def test_guarded_power(base: str, exponent: str, expected: str) -> None:
    """La potencia respeta la semántica decimal documentada."""
    assert guarded_power(Decimal(base), Decimal(exponent)) == Decimal(expected)


def test_guarded_power_accepts_the_maximum_exponent() -> None:
    """El límite es inclusivo: 10 000 no desborda por sí mismo."""
    assert guarded_power(Decimal(1), Decimal(MAX_POWER_EXPONENT)) == Decimal(1)


@pytest.mark.parametrize(
    ("base", "exponent", "error_type"),
    [
        ("0", "-1", DivisionByZeroError),
        ("0", "-0.5", DivisionByZeroError),
        ("0", "-10001", DivisionByZeroError),
        ("-2", "0.5", DomainError),
        ("-2", "2.5", DomainError),
        ("2", "10001", NumericOverflowError),
        ("2", "-10001", NumericOverflowError),
        ("2", "10000.5", NumericOverflowError),
    ],
)
def test_guarded_power_errors_have_no_position(
    base: str, exponent: str, error_type: type[Exception]
) -> None:
    """Las guardas de potencia lanzan errores sin posición para el evaluador."""
    with pytest.raises(error_type) as exc_info:
        guarded_power(Decimal(base), Decimal(exponent))

    assert exc_info.value.position is None


def test_division_leaves_decimal_exception_uncaught(registry: OperatorRegistry) -> None:
    """La división no traduce las excepciones de decimal; lo hará el evaluador."""
    with pytest.raises(decimal.DivisionByZero):
        evaluate(registry, "/", "1", "0")


def test_modulo_operator_raises_controlled_error(registry: OperatorRegistry) -> None:
    """El operador % produce un DivisionByZeroError controlado."""
    with pytest.raises(DivisionByZeroError) as exc_info:
        evaluate(registry, "%", "1", "0")

    assert exc_info.value.position is None


def test_power_operator_raises_controlled_error(registry: OperatorRegistry) -> None:
    """El operador ^ propaga las guardas de potencia sin posición."""
    with pytest.raises(DomainError) as exc_info:
        evaluate(registry, "^", "-2", "0.5")

    assert exc_info.value.position is None


@pytest.mark.parametrize(
    ("name", "operands", "expected"),
    [
        ("ABS", ("-3",), "3"),
        ("ABS", ("-0.5",), "0.5"),
        ("ABS", ("0",), "0"),
        ("MAX", ("1", "5", "2"), "5"),
        ("MAX", ("5",), "5"),
        ("MIN", ("1", "5", "2"), "1"),
        ("MIN", ("5",), "5"),
    ],
)
def test_named_functions(
    registry: OperatorRegistry,
    name: str,
    operands: tuple[str, ...],
    expected: str,
) -> None:
    """Abs, max y min devuelven Decimal y aceptan el número de argumentos previsto."""
    result = evaluate(registry, name, *operands, kind=OperatorKind.NAMED)

    assert isinstance(result, Decimal)
    assert result == Decimal(expected)


def test_named_functions_keep_finite_results(registry: OperatorRegistry) -> None:
    """Con entradas finitas, las funciones no producen valores no finitos."""
    results = [
        evaluate(registry, "ABS", "-1e999", kind=OperatorKind.NAMED),
        evaluate(registry, "MAX", "1e999", "-1e999", kind=OperatorKind.NAMED),
        evaluate(registry, "MIN", "1e999", "-1e999", kind=OperatorKind.NAMED),
    ]

    assert all(result.is_finite() for result in results)


def test_builtins_do_not_include_unregistered_operators(registry: OperatorRegistry) -> None:
    """// y sqrt quedan fuera de la versión 1."""
    with pytest.raises(RegistryError, match="no registrado"):
        registry.get("//")
    with pytest.raises(RegistryError, match="no registrado"):
        registry.get("sqrt")

    assert "//" not in registry.symbols()
    assert "SQRT" not in registry.named()


def test_registry_can_be_extended_before_parsing() -> None:
    """Un símbolo nuevo se registra sin tocar el resto de capas."""
    registry = build_registry()

    def floor_divide(values: Sequence[Decimal]) -> Decimal:
        return values[0] // values[1]

    registry.register(
        OperatorSpec(
            symbol="//",
            arity=2,
            precedence=20,
            associativity=Associativity.LEFT,
            evaluate=floor_divide,
            kind=OperatorKind.SYMBOLIC_INFIX,
        )
    )

    assert registry.symbols()[0] == "//"
    assert evaluate(registry, "//", "7", "2") == Decimal(3)
    assert "//" not in build_registry().symbols()
