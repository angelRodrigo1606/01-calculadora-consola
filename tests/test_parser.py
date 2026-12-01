"""Pruebas de estructura, errores y límites del parser."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import ROUND_FLOOR, Decimal

import pytest

from calculator.ast_nodes import BinaryOp, Call, Constant, Node, Number, UnaryOp
from calculator.errors import ExitCode, InputLimitError, ParseError
from calculator.operators import build_registry
from calculator.parser import parse
from calculator.registry import (
    Associativity,
    OperatorKind,
    OperatorRegistry,
    OperatorSpec,
)
from calculator.tokenizer import tokenize
from calculator.tokens import Token


def _number(value: str, position: int) -> Number:
    """Construye un nodo numérico con el texto decimal y la posición dados."""
    return Number(Decimal(value), position)


def _unary(operator: str, operand: Node, position: int) -> UnaryOp:
    """Construye un nodo unario."""
    return UnaryOp(operator, operand, position)


def _binary(operator: str, left: Node, right: Node, position: int) -> BinaryOp:
    """Construye un nodo binario."""
    return BinaryOp(operator, left, right, position)


def _call(name: str, args: tuple[Node, ...], position: int) -> Call:
    """Construye un nodo de llamada."""
    return Call(name, args, position)


def _constant(name: str, position: int) -> Constant:
    """Construye un nodo constante."""
    return Constant(name, position)


def _parse(
    source: str,
    registry: OperatorRegistry,
    *,
    max_depth: int = 100,
) -> Node:
    """Tokeniza y parsea una línea con el registro indicado."""
    return parse(tokenize(source, registry), registry, max_depth=max_depth)


def _floor_divide(values: Sequence[Decimal]) -> Decimal:
    """División entera hacia abajo usada por el operador de prueba."""
    return (values[0] / values[1]).to_integral_value(rounding=ROUND_FLOOR)


def _square(values: Sequence[Decimal]) -> Decimal:
    """Cuadrado usado por la función de prueba."""
    return values[0] * values[0]


def _identity(values: Sequence[Decimal]) -> Decimal:
    """Devuelve el único operando; sirve como prefijo de prueba."""
    return values[0]


@pytest.fixture
def registry() -> OperatorRegistry:
    """Registro con los operadores integrados de la versión 1."""
    return build_registry()


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "2+3*4",
            _binary(
                "+",
                _number("2", 0),
                _binary("*", _number("3", 2), _number("4", 4), 3),
                1,
            ),
        ),
        (
            "(2+3)*4",
            _binary(
                "*",
                _binary("+", _number("2", 1), _number("3", 3), 2),
                _number("4", 6),
                5,
            ),
        ),
        (
            " 2 + 3 * 4 ",
            _binary(
                "+",
                _number("2", 1),
                _binary("*", _number("3", 5), _number("4", 9), 7),
                3,
            ),
        ),
        (
            "2^3^2",
            _binary(
                "^",
                _number("2", 0),
                _binary("^", _number("3", 2), _number("2", 4), 3),
                1,
            ),
        ),
        (
            "-2^2",
            _unary(
                "-",
                _binary("^", _number("2", 1), _number("2", 3), 2),
                0,
            ),
        ),
        (
            "(-2)^2",
            _binary(
                "^",
                _unary("-", _number("2", 2), 1),
                _number("2", 5),
                4,
            ),
        ),
        (
            "2^-2",
            _binary(
                "^",
                _number("2", 0),
                _unary("-", _number("2", 3), 2),
                1,
            ),
        ),
        (
            "--3",
            _unary("-", _unary("-", _number("3", 2), 1), 0),
        ),
        (
            "2*-3",
            _binary("*", _number("2", 0), _unary("-", _number("3", 3), 2), 1),
        ),
        (
            "max(1,2,3)",
            _call(
                "max",
                (_number("1", 4), _number("2", 6), _number("3", 8)),
                0,
            ),
        ),
        (
            "max(1)",
            _call("max", (_number("1", 4),), 0),
        ),
        (
            "abs(-3)",
            _call("abs", (_unary("-", _number("3", 5), 4),), 0),
        ),
        (
            "hola",
            _constant("hola", 0),
        ),
        (
            "1+(2*3)",
            _binary(
                "+",
                _number("1", 0),
                _binary("*", _number("2", 3), _number("3", 5), 4),
                1,
            ),
        ),
        (
            "1+2+3",
            _binary(
                "+",
                _binary("+", _number("1", 0), _number("2", 2), 1),
                _number("3", 4),
                3,
            ),
        ),
        (
            "8-3-2",
            _binary(
                "-",
                _binary("-", _number("8", 0), _number("3", 2), 1),
                _number("2", 4),
                3,
            ),
        ),
        (
            "1/2%3",
            _binary(
                "%",
                _binary("/", _number("1", 0), _number("2", 2), 1),
                _number("3", 4),
                3,
            ),
        ),
        (
            "max(min(1,2),abs(-3))",
            _call(
                "max",
                (
                    _call("min", (_number("1", 8), _number("2", 10)), 4),
                    _call("abs", (_unary("-", _number("3", 18), 17),), 13),
                ),
                0,
            ),
        ),
    ],
)
def test_structure_matrix(
    source: str,
    expected: Node,
    registry: OperatorRegistry,
) -> None:
    """La matriz de T-10 produce exactamente el AST esperado."""
    assert _parse(source, registry) == expected


@pytest.mark.parametrize("symbol", ["+", "-", "*", "/", "%", "^"])
def test_every_builtin_infix_produces_a_binary_node(
    symbol: str,
    registry: OperatorRegistry,
) -> None:
    """Cada operador infijo registrado se representa como ``BinaryOp``."""
    expected = _binary(symbol, _number("1", 0), _number("2", 2), 1)

    assert _parse(f"1{symbol}2", registry) == expected


@pytest.mark.parametrize("symbol", ["+", "-"])
def test_every_builtin_prefix_produces_a_unary_node(
    symbol: str,
    registry: OperatorRegistry,
) -> None:
    """Cada operador prefijo registrado se representa como ``UnaryOp``."""
    expected = _unary(symbol, _number("3", 1), 0)

    assert _parse(f"{symbol}3", registry) == expected


def test_operator_positions_survive_spaces(registry: OperatorRegistry) -> None:
    """Las posiciones apuntan al token original aunque haya espacios."""
    node = _parse(" 2 + 3 * 4 ", registry)

    assert isinstance(node, BinaryOp)
    assert node.position == 3
    assert isinstance(node.right, BinaryOp)
    assert node.right.position == 7


def test_names_keep_their_original_case_and_position(registry: OperatorRegistry) -> None:
    """El nombre de la llamada y de la constante conserva el texto de entrada."""
    call_node = _parse("MAX(1, 2)", registry)
    constant_node = _parse("ans", registry)

    assert call_node == _call("MAX", (_number("1", 4), _number("2", 7)), 0)
    assert constant_node == _constant("ans", 0)


def test_unknown_call_is_left_for_the_evaluator(registry: OperatorRegistry) -> None:
    """Una función desconocida se representa como ``Call`` sin validar aridad."""
    assert _parse("hola(1)", registry) == _call("hola", (_number("1", 5),), 0)


@pytest.mark.parametrize(
    ("source", "position", "fragment"),
    [
        ("1+", 2, "operando"),
        ("1 + ", 4, "operando"),
        ("-", 1, "operando"),
        ("*3", 0, "operando"),
        ("^3", 0, "operando"),
        ("1+*2", 2, "operando"),
        ("(1+2", 0, "paréntesis sin cerrar"),
        ("1+(2", 2, "paréntesis sin cerrar"),
        ("(", 0, "paréntesis sin cerrar"),
        ("max(", 3, "paréntesis sin cerrar"),
        ("max(1,2", 3, "paréntesis sin cerrar"),
        ("max(1,", 3, "paréntesis sin cerrar"),
        (")", 0, "cierre inesperado"),
        ("1+)", 2, "cierre inesperado"),
        ("1 2", 2, "inesperado"),
        ("hola mundo", 5, "inesperado"),
        ("", 0, "vacía"),
        ("   ", 3, "vacía"),
        ("1,2", 1, "coma"),
        ("1+,2", 2, "coma"),
        (",1", 0, "coma"),
        ("max()", 0, "argumento"),
        ("abs()", 0, "argumento"),
        ("abs(1,2)", 0, "argumento"),
        ("max(1,)", 6, "argumento faltante"),
        ("max(,1)", 4, "argumento faltante"),
        ("max(1,,2)", 6, "argumento faltante"),
        ("max(1 2)", 6, "','"),
        ("(1 2)", 3, "se esperaba ')'"),
        ("abs", 0, "falta '('"),
    ],
)
def test_parse_errors(
    source: str,
    position: int,
    fragment: str,
    registry: OperatorRegistry,
) -> None:
    """Cada entrada inválida falla con la posición y la causa esperadas."""
    with pytest.raises(ParseError) as error_info:
        _parse(source, registry)

    error = error_info.value
    assert error.position == position
    assert fragment in error.message
    assert error.code == ExitCode.SYNTAX


def test_missing_operand_mentions_the_operator(registry: OperatorRegistry) -> None:
    """El error de ``1+`` nombra el operador que se quedó sin operando."""
    with pytest.raises(ParseError) as error_info:
        _parse("1+", registry)

    assert "'+'" in error_info.value.message


@pytest.mark.parametrize(
    ("source", "column"),
    [
        ("1+", 3),
        (")", 1),
        ("hola mundo", 6),
        ("(1+2", 1),
    ],
)
def test_errors_render_one_based_columns(
    source: str,
    column: int,
    registry: OperatorRegistry,
) -> None:
    """El render del error usa columna 1-based y una sola marca."""
    with pytest.raises(ParseError) as error_info:
        _parse(source, registry)

    rendered = error_info.value.render(source)
    assert f"columna {column}" in rendered
    assert rendered.count("^") == 1


def test_malformed_number_token_is_reported(registry: OperatorRegistry) -> None:
    """Un ``NUMBER`` sin valor decimal no produce un fallo inesperado."""
    tokens = tokenize("1", registry)
    tokens[0] = Token(tokens[0].kind, tokens[0].text, tokens[0].start)

    with pytest.raises(ParseError, match="número sin valor"):
        parse(tokens, registry)


def test_empty_token_list_is_rejected(registry: OperatorRegistry) -> None:
    """La API pública rechaza una lista de tokens vacía."""
    with pytest.raises(ParseError, match="no hay tokens"):
        parse([], registry)


def test_deeply_nested_parentheses_exceed_the_limit(registry: OperatorRegistry) -> None:
    """Superar ``max_depth`` con paréntesis lanza ``InputLimitError`` (código 5)."""
    source = "((((1))))"

    with pytest.raises(InputLimitError) as error_info:
        _parse(source, registry, max_depth=4)

    error = error_info.value
    assert not isinstance(error, ParseError)
    assert error.code == ExitCode.INPUT
    assert error.position is not None
    assert "profundidad" in error.message


def test_parentheses_within_the_limit_are_accepted(registry: OperatorRegistry) -> None:
    """La misma expresión pasa si el límite alcanza la profundidad real."""
    assert _parse("((((1))))", registry, max_depth=5) == _number("1", 4)


def test_chained_unary_operators_count_towards_the_limit(registry: OperatorRegistry) -> None:
    """Los unarios encadenados también consumen profundidad."""
    with pytest.raises(InputLimitError):
        _parse("---3", registry, max_depth=3)

    assert _parse("---3", registry, max_depth=4) == _unary(
        "-", _unary("-", _unary("-", _number("3", 3), 2), 1), 0
    )


def test_nested_calls_count_towards_the_limit(registry: OperatorRegistry) -> None:
    """Las llamadas anidadas también consumen profundidad."""
    source = "abs(abs(abs(1)))"

    with pytest.raises(InputLimitError):
        _parse(source, registry, max_depth=6)

    assert _parse(source, registry, max_depth=7) == _call(
        "abs",
        (_call("abs", (_call("abs", (_number("1", 12),), 8),), 4),),
        0,
    )


def test_flat_chains_do_not_consume_depth(registry: OperatorRegistry) -> None:
    """Una cadena plana de operadores izquierdos no anida la recursión."""
    node = _parse("1+2+3+4+5", registry, max_depth=2)

    assert isinstance(node, BinaryOp)
    assert node.operator == "+"


def test_zero_max_depth_rejects_any_expression(registry: OperatorRegistry) -> None:
    """Un límite de cero no admite ni el nivel superior de la expresión."""
    with pytest.raises(InputLimitError):
        _parse("1", registry, max_depth=0)


def test_default_depth_allows_long_nesting(registry: OperatorRegistry) -> None:
    """El límite por defecto admite anidamientos razonables."""
    source = "(" * 50 + "1" + ")" * 50

    node = _parse(source, registry)

    assert node == _number("1", 50)


def test_registered_infix_changes_the_ast_without_touching_the_parser(
    registry: OperatorRegistry,
) -> None:
    """Un operador nuevo del registro participa en la precedencia sin código extra."""
    registry.register(
        OperatorSpec(
            symbol="//",
            arity=2,
            precedence=20,
            associativity=Associativity.LEFT,
            evaluate=_floor_divide,
            kind=OperatorKind.SYMBOLIC_INFIX,
        )
    )

    expected = _binary(
        "+",
        _number("2", 0),
        _binary("//", _number("6", 2), _number("3", 5), 3),
        1,
    )

    assert _parse("2+6//3", registry) == expected


def test_registered_precedence_is_respected(registry: OperatorRegistry) -> None:
    """Un operador con precedencia menor que ``*`` se aplica después."""
    registry.register(
        OperatorSpec(
            symbol="#",
            arity=2,
            precedence=15,
            associativity=Associativity.LEFT,
            evaluate=_floor_divide,
            kind=OperatorKind.SYMBOLIC_INFIX,
        )
    )

    expected = _binary(
        "#",
        _binary("*", _number("2", 0), _number("3", 2), 1),
        _number("4", 4),
        3,
    )

    assert _parse("2*3#4", registry) == expected


def test_registered_function_is_parsed_as_a_call(registry: OperatorRegistry) -> None:
    """Una función nueva registrada se tokeniza como nombre y se parsea como ``Call``."""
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

    assert _parse("pow2(5)", registry) == _call("pow2", (_number("5", 5),), 0)


def test_registered_right_associativity_is_respected(registry: OperatorRegistry) -> None:
    """La asociatividad derecha también la decide el registro."""
    registry.register(
        OperatorSpec(
            symbol="$",
            arity=2,
            precedence=40,
            associativity=Associativity.RIGHT,
            evaluate=_floor_divide,
            kind=OperatorKind.SYMBOLIC_INFIX,
        )
    )

    expected = _binary(
        "$",
        _number("2", 0),
        _binary("$", _number("3", 2), _number("4", 4), 3),
        1,
    )

    assert _parse("2$3$4", registry) == expected


def test_prefix_only_symbol_cannot_be_used_as_infix(registry: OperatorRegistry) -> None:
    """Un símbolo registrado solo como prefijo no se acepta como infijo."""
    registry.register(
        OperatorSpec(
            symbol="~",
            arity=1,
            precedence=30,
            associativity=Associativity.RIGHT,
            evaluate=_identity,
            kind=OperatorKind.SYMBOLIC_PREFIX,
        )
    )

    assert _parse("~3", registry) == _unary("~", _number("3", 1), 0)

    with pytest.raises(ParseError, match="inesperado") as error_info:
        _parse("1~2", registry)

    assert error_info.value.position == 1
