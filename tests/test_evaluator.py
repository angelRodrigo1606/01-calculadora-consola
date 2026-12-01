"""Pruebas del evaluador: exactitud, redondeo, errores y estado."""

from __future__ import annotations

import decimal
import operator
import random
from collections.abc import Callable, Sequence
from decimal import Decimal

import pytest

from calculator.ast_nodes import BinaryOp, Call, Node, Number
from calculator.errors import (
    CalcError,
    DivisionByZeroError,
    DomainError,
    EvalError,
    NumericOverflowError,
    UndefinedConstantError,
)
from calculator.evaluator import evaluate
from calculator.numeric import build_context
from calculator.operators import build_registry
from calculator.parser import parse
from calculator.registry import (
    Associativity,
    OperatorKind,
    OperatorRegistry,
    OperatorSpec,
)
from calculator.state import SessionState
from calculator.tokenizer import tokenize


def evaluate_source(
    source: str,
    *,
    precision: int = 28,
    rounding: str = "HALF_UP",
    registry: OperatorRegistry | None = None,
    state: SessionState | None = None,
) -> Decimal:
    """Evalúa una expresión completa con el pipeline real del intérprete."""
    active_registry = registry if registry is not None else build_registry()
    active_state = state if state is not None else SessionState()
    tokens = tokenize(source, active_registry)
    node = parse(tokens, active_registry)
    return evaluate(node, active_registry, active_state, build_context(precision, rounding))


def registry_with(
    symbol: str,
    function: Callable[[Sequence[Decimal]], Decimal],
    *,
    kind: OperatorKind,
    arity: int,
    precedence: int = 10,
) -> OperatorRegistry:
    """Registro integrado con un operador adicional para pruebas directas."""
    registry = build_registry()
    registry.register(
        OperatorSpec(
            symbol=symbol,
            arity=arity,
            precedence=precedence,
            associativity=Associativity.LEFT,
            evaluate=function,
            kind=kind,
        )
    )
    return registry


def evaluate_node(
    node: Node,
    registry: OperatorRegistry | None = None,
    state: SessionState | None = None,
) -> Decimal:
    """Evalúa un nodo construido a mano con la configuración por defecto."""
    active_registry = registry if registry is not None else build_registry()
    active_state = state if state is not None else SessionState()
    return evaluate(node, active_registry, active_state, build_context(28, "HALF_UP"))


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("0.1+0.2", "0.3"),
        ("0.1*3", "0.3"),
        ("2+3*4", "14"),
        ("(2+3)*4", "20"),
        ("2^3^2", "512"),
        ("-2^2", "-4"),
        ("(-2)^2", "4"),
        ("2^-2", "0.25"),
        ("--3", "3"),
        ("7/2", "3.5"),
        ("2^10", "1024"),
        ("0^0", "1"),
        ("abs(-3)", "3"),
        ("abs(3-10)", "7"),
        ("max(1,2,3)+1", "4"),
        ("min(4,2,8)", "2"),
        ("MAX(1,2)", "2"),
        ("Abs(-5)", "5"),
    ],
)
def test_evaluate_exact_expressions(source: str, expected: str) -> None:
    """Las operaciones aritméticas devuelven el valor decimal esperado."""
    assert evaluate_source(source) == Decimal(expected)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("-7%3", "2"),
        ("7%-3", "-2"),
        ("7%3", "1"),
        ("-7%-3", "-1"),
        ("6%3", "0"),
    ],
)
def test_evaluate_modulo_follows_divisor_sign(source: str, expected: str) -> None:
    """El módulo conserva el signo del divisor, como en Python."""
    assert evaluate_source(source) == Decimal(expected)


@pytest.mark.parametrize(
    ("precision", "rounding", "source", "expected"),
    [
        (5, "HALF_UP", "1/3", "0.33333"),
        (5, "DOWN", "1/3", "0.33333"),
        (3, "HALF_UP", "1/3", "0.333"),
        (3, "HALF_EVEN", "1/3", "0.333"),
        (3, "HALF_DOWN", "1/3", "0.333"),
        (3, "UP", "1/3", "0.334"),
        (3, "CEILING", "1/3", "0.334"),
        (3, "DOWN", "1/3", "0.333"),
        (3, "FLOOR", "1/3", "0.333"),
        (3, "05UP", "1/3", "0.333"),
        (3, "CEILING", "-1/3", "-0.333"),
        (3, "FLOOR", "-1/3", "-0.334"),
    ],
)
def test_division_respects_precision_and_rounding(
    precision: int, rounding: str, source: str, expected: str
) -> None:
    """La división no finita se redondea con el modo y la precisión configurados."""
    result = evaluate_source(source, precision=precision, rounding=rounding)

    assert result == Decimal(expected)


@pytest.mark.parametrize(
    ("source", "error_type", "position"),
    [
        ("1/0", DivisionByZeroError, 1),
        ("1%0", DivisionByZeroError, 1),
        ("0^-1", DivisionByZeroError, 1),
        ("(-2)^0.5", DomainError, 4),
        ("2^10001", NumericOverflowError, 1),
    ],
)
def test_operator_errors_carry_the_operator_position(
    source: str, error_type: type[CalcError], position: int
) -> None:
    """Todo error aritmético señala el operador que lo provocó."""
    with pytest.raises(error_type) as error:
        evaluate_source(source)

    assert error.value.position == position
    assert error.value.code == 4
    assert error.value.message


@pytest.mark.parametrize("source", ["ANS+1", "ans+1"])
def test_undefined_ans_reports_the_identifier_position(source: str) -> None:
    """Usar ANS sin evaluación previa es un error aritmético posicional."""
    with pytest.raises(UndefinedConstantError) as error:
        evaluate_source(source)

    assert error.value.position == 0
    assert error.value.code == 4
    assert "ANS" in error.value.message


def test_ans_uses_the_state_value_without_mutating_it() -> None:
    """ANS resuelve el resultado de la última entrada registrada."""
    state = SessionState()
    state.record("2+2", Decimal("4"), 28, "HALF_UP")

    assert evaluate_source("ANS+1", state=state) == Decimal("5")
    assert state.ans == Decimal("4")
    assert len(state.history) == 1


def test_mem_starts_at_zero_and_reflects_the_state() -> None:
    """MEM inicia en cero y devuelve el valor actual de la memoria."""
    state = SessionState()

    assert evaluate_source("MEM", state=state) == Decimal("0")

    state.memory = Decimal("7")
    assert evaluate_source("MEM*2", state=state) == Decimal("14")
    assert state.memory == Decimal("7")


@pytest.mark.parametrize(
    ("source", "position"),
    [
        ("hola", 0),
        ("hola(1)", 0),
        ("1+hola", 2),
        ("1+foo(2)", 2),
    ],
)
def test_unknown_names_are_undefined_constants(source: str, position: int) -> None:
    """Constantes y funciones desconocidas fallan con la posición del nombre."""
    with pytest.raises(UndefinedConstantError) as error:
        evaluate_source(source)

    assert error.value.position == position
    assert error.value.code == 4


def test_number_returns_the_exact_literal() -> None:
    """Un literal numérico conserva todos sus dígitos, incluidos los ceros."""
    node = Number(Decimal("3.1400"), 5)

    result = evaluate_node(node)

    assert result == Decimal("3.1400")
    assert result.as_tuple().exponent == -4


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("abs", (Number(Decimal("1"), 0), Number(Decimal("2"), 2))),
        ("max", ()),
    ],
)
def test_call_arity_is_revalidated_in_the_evaluator(name: str, args: tuple[Number, ...]) -> None:
    """Un AST manipulado no puede invocar una función con aridad incorrecta."""
    node = Call(name, args, 4)

    with pytest.raises(EvalError) as error:
        evaluate_node(node)

    assert error.value.position == 4
    assert error.value.code == 4


def _return_infinity(_values: Sequence[Decimal]) -> Decimal:
    """Operador de prueba que devuelve un infinito."""
    return Decimal("Infinity")


def _return_nan(_values: Sequence[Decimal]) -> Decimal:
    """Operador de prueba que devuelve un NaN."""
    return Decimal("NaN")


def _raise_overflow(_values: Sequence[Decimal]) -> Decimal:
    """Operador de prueba que provoca un desbordamiento decimal real."""
    return Decimal("1E+999999") * Decimal(10)


def _raise_invalid_operation(_values: Sequence[Decimal]) -> Decimal:
    """Operador de prueba que provoca una operación inválida de decimal."""
    return Decimal(0) / Decimal(0)


def _raise_positioned_error(_values: Sequence[Decimal]) -> Decimal:
    """Operador de prueba que lanza un CalcError con posición propia."""
    raise DomainError("dominio propio", 99)


@pytest.mark.parametrize(
    ("function", "error_type"),
    [
        (_return_infinity, NumericOverflowError),
        (_return_nan, DomainError),
    ],
)
def test_non_finite_results_are_rejected(
    function: Callable[[Sequence[Decimal]], Decimal], error_type: type[CalcError]
) -> None:
    """Un resultado NaN o infinito nunca sale del evaluador."""
    registry = registry_with("~", function, kind=OperatorKind.SYMBOLIC_INFIX, arity=2)
    node = BinaryOp("~", Number(Decimal("1"), 0), Number(Decimal("2"), 2), 1)

    with pytest.raises(error_type) as error:
        evaluate_node(node, registry=registry)

    assert error.value.position == 1


@pytest.mark.parametrize(
    ("function", "error_type", "message_fragment"),
    [
        (_raise_overflow, NumericOverflowError, "desbordamiento"),
        (_raise_invalid_operation, DomainError, "no válida"),
    ],
)
def test_decimal_exceptions_are_translated_with_position(
    function: Callable[[Sequence[Decimal]], Decimal],
    error_type: type[CalcError],
    message_fragment: str,
) -> None:
    """Las excepciones de decimal se traducen a errores propios posicionados."""
    registry = registry_with("~", function, kind=OperatorKind.SYMBOLIC_INFIX, arity=2)
    node = BinaryOp("~", Number(Decimal("1"), 0), Number(Decimal("2"), 2), 3)

    with pytest.raises(error_type) as error:
        evaluate_node(node, registry=registry)

    assert error.value.position == 3
    assert message_fragment in error.value.message


def test_calc_error_with_position_is_not_rewrapped() -> None:
    """Un CalcError que ya trae posición conserva la suya y su mensaje."""
    registry = registry_with(
        "~", _raise_positioned_error, kind=OperatorKind.SYMBOLIC_INFIX, arity=2
    )
    node = BinaryOp("~", Number(Decimal("1"), 0), Number(Decimal("2"), 2), 3)

    with pytest.raises(DomainError) as error:
        evaluate_node(node, registry=registry)

    assert error.value.position == 99
    assert error.value.message == "dominio propio"


def test_evaluate_does_not_mutate_the_session_state() -> None:
    """Evaluar una expresión no registra historial ni cambia ANS o MEM."""
    state = SessionState()

    assert evaluate_source("1+2", state=state) == Decimal("3")
    assert state.ans is None
    assert state.memory == Decimal(0)
    assert state.history == []


def test_evaluate_does_not_mutate_the_global_context() -> None:
    """El contexto decimal global conserva precisión, rango, traps y flags."""
    before = decimal.getcontext()
    snapshot = (
        before.prec,
        before.rounding,
        before.Emax,
        before.Emin,
        tuple(before.traps),
        tuple(before.flags),
    )

    assert evaluate_source("1/3", precision=5) == Decimal("0.33333")

    after = decimal.getcontext()
    assert (
        after.prec,
        after.rounding,
        after.Emax,
        after.Emin,
        tuple(after.traps),
        tuple(after.flags),
    ) == snapshot


_REFERENCE_OPERATORS: dict[str, Callable[[Decimal, Decimal], Decimal]] = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
}


def _random_leaf(rng: random.Random) -> tuple[str, Decimal]:
    """Genera un decimal exacto de un decimal de parte fraccionaria."""
    value = Decimal(rng.randint(-200, 200)).scaleb(-1)
    return format(value, "f"), value


def _random_expression(rng: random.Random, depth: int) -> tuple[str, Decimal]:
    """Genera una expresión parentizada y su valor de referencia exacto."""
    if depth <= 0 or rng.random() < 0.3:
        return _random_leaf(rng)

    left_text, left_value = _random_expression(rng, depth - 1)
    right_text, right_value = _random_expression(rng, depth - 1)
    symbol = rng.choice(tuple(_REFERENCE_OPERATORS))
    value = _REFERENCE_OPERATORS[symbol](left_value, right_value)
    return f"({left_text} {symbol} {right_text})", value


def test_generated_expressions_match_a_decimal_reference() -> None:
    """50 expresiones con semilla fija coinciden con una referencia con Decimal.

    La gramática generada se limita a sumas, restas y multiplicaciones
    parentizadas con operandos de un decimal exacto: así la referencia es
    exacta con la precisión por defecto y no depende del redondeo. No se usa
    ``eval`` en ningún punto.
    """
    rng = random.Random(20261201)

    for _ in range(50):
        source, expected = _random_expression(rng, 3)
        assert evaluate_source(source) == expected


def test_unsupported_node_type_is_rejected() -> None:
    """Un objeto ajeno al AST es un error de programación, no de usuario."""
    with pytest.raises(TypeError):
        evaluate(
            "1+2",  # type: ignore[arg-type]
            build_registry(),
            SessionState(),
            build_context(28, "HALF_UP"),
        )
