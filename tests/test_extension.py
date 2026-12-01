"""Integración de extensibilidad: operadores nuevos sin tocar el núcleo.

Demuestra RF-29 y RNF-20 usando exclusivamente las APIs públicas del paquete:
se registran un operador simbólico y una función con nombre, y ambos recorren
el pipeline completo de tokenizador, parser y evaluador sin cambiar sus
módulos. También comprueba que el registro rechaza duplicados y que las
instancias nuevas no se contaminan entre sí.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import ROUND_FLOOR, Decimal

import pytest

from calculator.ast_nodes import BinaryOp, Call
from calculator.errors import ExitCode, RegistryError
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


def _floor_division(values: Sequence[Decimal]) -> Decimal:
    """Calcula la división entera hacia abajo, como ``//`` en Python."""
    return (values[0] / values[1]).to_integral_value(rounding=ROUND_FLOOR)


def _square(values: Sequence[Decimal]) -> Decimal:
    """Eleva al cuadrado el único argumento recibido."""
    return values[0] * values[0]


def _register_floor_division(registry: OperatorRegistry) -> None:
    """Añade ``//`` al registro como infijo izquierdo de precedencia 20."""
    registry.register(
        OperatorSpec(
            symbol="//",
            arity=2,
            precedence=20,
            associativity=Associativity.LEFT,
            evaluate=_floor_division,
            kind=OperatorKind.SYMBOLIC_INFIX,
        )
    )


def _register_square(registry: OperatorRegistry) -> None:
    """Añade la función nombrada ``pow2(x)`` al registro."""
    registry.register(
        OperatorSpec(
            symbol="pow2",
            arity=1,
            precedence=100,
            associativity=Associativity.NONE,
            evaluate=_square,
            kind=OperatorKind.NAMED,
        )
    )


def _evaluate_source(source: str, registry: OperatorRegistry) -> Decimal:
    """Ejecuta una expresión con el pipeline público y estado limpio."""
    tokens = tokenize(source, registry)
    node = parse(tokens, registry)
    return evaluate(node, registry, SessionState(), build_context(28, "HALF_UP"))


def test_floor_division_operator_runs_through_full_pipeline() -> None:
    """``7//2`` se tokeniza, parsea y evalúa como 3 sin tocar el núcleo."""
    registry = build_registry()
    _register_floor_division(registry)

    tokens = tokenize("7//2", registry)

    assert [token.text for token in tokens] == ["7", "//", "2", ""]
    assert isinstance(parse(tokens, registry), BinaryOp)
    assert _evaluate_source("7//2", registry) == Decimal(3)


def test_floor_division_rounds_towards_negative_infinity() -> None:
    """El operador nuevo conserva el redondeo hacia abajo también con negativos."""
    registry = build_registry()
    _register_floor_division(registry)

    assert _evaluate_source("-7//2", registry) == Decimal(-4)


def test_named_function_runs_through_full_pipeline() -> None:
    """``pow2(5)`` se reconoce como IDENT, se parsea como Call y da 25."""
    registry = build_registry()
    _register_square(registry)

    tokens = tokenize("pow2(5)", registry)
    node = parse(tokens, registry)

    assert tokens[0].text == "pow2"
    assert isinstance(node, Call)
    assert node.name == "pow2"
    assert len(node.args) == 1
    assert _evaluate_source("pow2(5)", registry) == Decimal(25)


def test_duplicate_operator_registration_raises_extension_error() -> None:
    """Registrar ``//`` dos veces produce RegistryError con código 6."""
    registry = build_registry()
    _register_floor_division(registry)

    with pytest.raises(RegistryError) as error:
        _register_floor_division(registry)

    assert error.value.code == ExitCode.EXTENSION
    assert error.value.code == 6
    assert "duplicado" in error.value.message


def test_new_operators_do_not_leak_into_fresh_registries() -> None:
    """Cada ``build_registry()`` parte de los integrados y no ve los añadidos."""
    extended = build_registry()
    _register_floor_division(extended)
    _register_square(extended)

    fresh = build_registry()

    assert "//" not in fresh.symbols()
    assert "POW2" not in fresh.named()
    with pytest.raises(RegistryError):
        fresh.get("//", kind=OperatorKind.SYMBOLIC_INFIX)
