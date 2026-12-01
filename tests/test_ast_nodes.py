"""Pruebas de estructura de los nodos del AST."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from decimal import Decimal
from typing import get_args

import pytest

from calculator.ast_nodes import BinaryOp, Call, Constant, Node, Number, UnaryOp

AST_NODES: tuple[object, ...] = (
    Number(Decimal("1"), 0),
    UnaryOp("-", Number(Decimal("1"), 1), 0),
    BinaryOp("+", Number(Decimal("1"), 0), Number(Decimal("2"), 2), 1),
    Call("max", (Number(Decimal("1"), 4),), 0),
    Constant("ANS", 0),
)


def test_node_alias_covers_the_five_node_types() -> None:
    """El alias ``Node`` es la unión de los cinco nodos documentados."""
    assert get_args(Node) == (Number, UnaryOp, BinaryOp, Call, Constant)


def test_number_keeps_exact_decimal_and_position() -> None:
    """El literal conserva el valor decimal exacto y la posición 0-based."""
    node = Number(Decimal("0.10"), 4)

    assert node.value == Decimal("0.10")
    assert node.value.as_tuple().exponent == -2
    assert node.position == 4


def test_structural_equality_and_inequality() -> None:
    """Dos árboles idénticos son iguales; cambiar la posición rompe la igualdad."""
    first = BinaryOp(
        "+",
        Number(Decimal("2"), 0),
        BinaryOp("*", Number(Decimal("3"), 2), Number(Decimal("4"), 4), 3),
        1,
    )
    same = BinaryOp(
        "+",
        Number(Decimal("2"), 0),
        BinaryOp("*", Number(Decimal("3"), 2), Number(Decimal("4"), 4), 3),
        1,
    )
    moved = BinaryOp(
        "+",
        Number(Decimal("2"), 0),
        BinaryOp("*", Number(Decimal("3"), 2), Number(Decimal("4"), 4), 3),
        5,
    )

    assert first == same
    assert first != moved
    assert hash(first) == hash(same)


def test_nested_tree_preserves_every_position() -> None:
    """Un AST anidado conserva la posición de operadores y de nombres."""
    tree = Call(
        "max",
        (
            UnaryOp("-", Number(Decimal("3"), 5), 4),
            BinaryOp("^", Number(Decimal("2"), 8), Number(Decimal("2"), 10), 9),
        ),
        0,
    )

    assert isinstance(tree, Call)
    assert tree.position == 0
    unary = tree.args[0]
    assert isinstance(unary, UnaryOp)
    assert unary.position == 4
    assert unary.operand == Number(Decimal("3"), 5)
    power = tree.args[1]
    assert isinstance(power, BinaryOp)
    assert power.position == 9
    assert power.left == Number(Decimal("2"), 8)
    assert power.right == Number(Decimal("2"), 10)


@pytest.mark.parametrize("node", AST_NODES)
def test_nodes_are_frozen(node: object) -> None:
    """Los nodos no admiten mutación después de construirse."""
    with pytest.raises(FrozenInstanceError):
        node.position = 99  # type: ignore[misc]


@pytest.mark.parametrize("node", AST_NODES)
def test_nodes_use_slots(node: object) -> None:
    """Los nodos no exponen un diccionario de atributos."""
    assert not hasattr(node, "__dict__")


def test_call_stores_args_as_immutable_tuple() -> None:
    """Los argumentos de una llamada viajan en una tupla."""
    node = Call("min", (Number(Decimal("1"), 4), Number(Decimal("2"), 6)), 0)

    assert isinstance(node.args, tuple)
    assert len(node.args) == 2


def test_constant_preserves_the_identifier_text() -> None:
    """La constante conserva el texto tal cual lo emitió el tokenizador."""
    node = Constant("ans", 2)

    assert node.name == "ans"
    assert node.position == 2
