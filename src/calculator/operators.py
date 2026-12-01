"""Operadores integrados y semántica aritmética de la calculadora."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal

from calculator.errors import DivisionByZeroError, DomainError, NumericOverflowError
from calculator.registry import (
    Associativity,
    OperatorKind,
    OperatorRegistry,
    OperatorSpec,
)

MAX_POWER_EXPONENT = 10_000

_ADDITIVE_PRECEDENCE = 10
_MULTIPLICATIVE_PRECEDENCE = 20
_PREFIX_PRECEDENCE = 30
_POWER_PRECEDENCE = 40
_NAMED_PRECEDENCE = 100


def _split_finite(value: Decimal) -> tuple[int, int]:
    """Devuelve el coeficiente entero con signo y el exponente decimal exacto."""
    sign, digits, exponent = value.as_tuple()
    if not isinstance(exponent, int):
        raise DomainError("la operación requiere un número decimal finito")

    coefficient = 0
    for digit in digits:
        coefficient = coefficient * 10 + digit
    if sign:
        coefficient = -coefficient
    return coefficient, exponent


def _from_coefficient(coefficient: int, exponent: int) -> Decimal:
    """Construye un Decimal exacto sin aplicar el contexto de redondeo."""
    if coefficient == 0:
        return Decimal(0)

    sign = int(coefficient < 0)
    digits = tuple(int(digit) for digit in str(abs(coefficient)))
    return Decimal((sign, digits, exponent))


def decimal_modulo(a: Decimal, b: Decimal) -> Decimal:
    """Calcula ``a % b`` con el signo del divisor, como en Python.

    ``Decimal`` no expone un método de instancia ``remainder``; para mantener
    la exactitud sin depender de la precisión del contexto se calcula el resto
    sobre los coeficientes enteros y se corrige el signo para que siga al
    divisor, igual que ``remainder`` seguido de ``r += b``.
    """
    if b == 0:
        raise DivisionByZeroError("módulo entre cero")

    a_coefficient, a_exponent = _split_finite(a)
    b_coefficient, b_exponent = _split_finite(b)

    common_exponent = min(a_exponent, b_exponent)
    a_scaled = a_coefficient * 10 ** (a_exponent - common_exponent)
    b_scaled = b_coefficient * 10 ** (b_exponent - common_exponent)

    # El módulo entero de Python ya devuelve el resto con el signo del divisor.
    remainder = a_scaled % b_scaled
    return _from_coefficient(remainder, common_exponent)


def guarded_power(base: Decimal, exponent: Decimal) -> Decimal:
    """Calcula ``base ** exponent`` con las guardas del diseño."""
    if exponent == 0:
        return Decimal(1)
    if base == 0 and exponent < 0:
        raise DivisionByZeroError("potencia de cero con exponente negativo")
    if base < 0 and exponent != exponent.to_integral_value():
        raise DomainError("potencia de base negativa con exponente no entero")
    if abs(exponent) > MAX_POWER_EXPONENT:
        raise NumericOverflowError(f"el valor absoluto del exponente supera {MAX_POWER_EXPONENT}")

    return base**exponent


def _add(values: Sequence[Decimal]) -> Decimal:
    return values[0] + values[1]


def _subtract(values: Sequence[Decimal]) -> Decimal:
    return values[0] - values[1]


def _multiply(values: Sequence[Decimal]) -> Decimal:
    return values[0] * values[1]


def _divide(values: Sequence[Decimal]) -> Decimal:
    return values[0] / values[1]


def _modulo(values: Sequence[Decimal]) -> Decimal:
    return decimal_modulo(values[0], values[1])


def _power(values: Sequence[Decimal]) -> Decimal:
    return guarded_power(values[0], values[1])


def _unary_plus(values: Sequence[Decimal]) -> Decimal:
    return +values[0]


def _negate(values: Sequence[Decimal]) -> Decimal:
    return -values[0]


def _absolute(values: Sequence[Decimal]) -> Decimal:
    return values[0].copy_abs()


def _maximum(values: Sequence[Decimal]) -> Decimal:
    return max(values)


def _minimum(values: Sequence[Decimal]) -> Decimal:
    return min(values)


def build_registry() -> OperatorRegistry:
    """Crea un registro con todos los operadores integrados de la versión 1."""
    registry = OperatorRegistry()

    infix_operators: tuple[
        tuple[str, int, Associativity, Callable[[Sequence[Decimal]], Decimal]], ...
    ] = (
        ("+", _ADDITIVE_PRECEDENCE, Associativity.LEFT, _add),
        ("-", _ADDITIVE_PRECEDENCE, Associativity.LEFT, _subtract),
        ("*", _MULTIPLICATIVE_PRECEDENCE, Associativity.LEFT, _multiply),
        ("/", _MULTIPLICATIVE_PRECEDENCE, Associativity.LEFT, _divide),
        ("%", _MULTIPLICATIVE_PRECEDENCE, Associativity.LEFT, _modulo),
        ("^", _POWER_PRECEDENCE, Associativity.RIGHT, _power),
    )
    for symbol, precedence, associativity, evaluate in infix_operators:
        registry.register(
            OperatorSpec(
                symbol=symbol,
                arity=2,
                precedence=precedence,
                associativity=associativity,
                evaluate=evaluate,
                kind=OperatorKind.SYMBOLIC_INFIX,
            )
        )

    prefix_operators: tuple[tuple[str, Callable[[Sequence[Decimal]], Decimal]], ...] = (
        ("+", _unary_plus),
        ("-", _negate),
    )
    for symbol, evaluate in prefix_operators:
        registry.register(
            OperatorSpec(
                symbol=symbol,
                arity=1,
                precedence=_PREFIX_PRECEDENCE,
                associativity=Associativity.RIGHT,
                evaluate=evaluate,
                kind=OperatorKind.SYMBOLIC_PREFIX,
            )
        )

    named_functions: tuple[tuple[str, int | None, Callable[[Sequence[Decimal]], Decimal]], ...] = (
        ("abs", 1, _absolute),
        ("max", None, _maximum),
        ("min", None, _minimum),
    )
    for symbol, arity, evaluate in named_functions:
        registry.register(
            OperatorSpec(
                symbol=symbol,
                arity=arity,
                precedence=_NAMED_PRECEDENCE,
                associativity=Associativity.NONE,
                evaluate=evaluate,
                kind=OperatorKind.NAMED,
            )
        )

    return registry
