"""Pruebas del análisis léxico de una línea."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import ROUND_FLOOR, Decimal

import pytest

from calculator.errors import ExitCode, LexError
from calculator.operators import build_registry
from calculator.registry import (
    Associativity,
    OperatorKind,
    OperatorRegistry,
    OperatorSpec,
)
from calculator.tokenizer import tokenize
from calculator.tokens import Token, TokenKind

TokenSummary = tuple[TokenKind, str, int, Decimal | None]


def _add(values: Sequence[Decimal]) -> Decimal:
    """Evaluación ficticia de suma para los operadores de las pruebas."""
    return values[0] + values[1]


def _floor_divide(values: Sequence[Decimal]) -> Decimal:
    """Evaluación ficticia de división entera para los operadores de las pruebas."""
    return (values[0] / values[1]).to_integral_value(rounding=ROUND_FLOOR)


def _register_infix(
    registry: OperatorRegistry,
    symbol: str,
    evaluate: Callable[[Sequence[Decimal]], Decimal],
) -> None:
    """Registra un operador infijo de prueba con precedencia multiplicativa."""
    registry.register(
        OperatorSpec(
            symbol=symbol,
            arity=2,
            precedence=20,
            associativity=Associativity.LEFT,
            evaluate=evaluate,
            kind=OperatorKind.SYMBOLIC_INFIX,
        )
    )


def _summary(tokens: list[Token]) -> list[TokenSummary]:
    """Resume tipo, texto, posición y valor de cada token para compararlos."""
    return [(token.kind, token.text, token.start, token.value) for token in tokens]


@pytest.fixture
def registry() -> OperatorRegistry:
    """Registro con los operadores integrados de la versión 1."""
    return build_registry()


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "1+2",
            [
                (TokenKind.NUMBER, "1", 0, Decimal("1")),
                (TokenKind.OPERATOR, "+", 1, None),
                (TokenKind.NUMBER, "2", 2, Decimal("2")),
                (TokenKind.EOF, "", 3, None),
            ],
        ),
        (
            "  .5  ",
            [
                (TokenKind.NUMBER, ".5", 2, Decimal("0.5")),
                (TokenKind.EOF, "", 6, None),
            ],
        ),
        (
            "5.",
            [
                (TokenKind.NUMBER, "5.", 0, Decimal("5")),
                (TokenKind.EOF, "", 2, None),
            ],
        ),
        (
            "1 2",
            [
                (TokenKind.NUMBER, "1", 0, Decimal("1")),
                (TokenKind.NUMBER, "2", 2, Decimal("2")),
                (TokenKind.EOF, "", 3, None),
            ],
        ),
        ("", [(TokenKind.EOF, "", 0, None)]),
        ("   ", [(TokenKind.EOF, "", 3, None)]),
    ],
)
def test_tokenize_matrix(
    source: str,
    expected: list[TokenSummary],
    registry: OperatorRegistry,
) -> None:
    """La matriz de T-08 produce los tokens y posiciones esperados."""
    assert _summary(tokenize(source, registry)) == expected


@pytest.mark.parametrize(
    ("source", "position", "fragment"),
    [
        ("1.2.3", 3, "segundo punto decimal"),
        ("1.2.", 3, "segundo punto decimal"),
        (".5.", 2, "segundo punto decimal"),
        ("@", 0, "carácter inesperado"),
        ("1 & 2", 2, "carácter inesperado"),
        ("1:2", 1, "comando"),
        ("1+:", 2, "comando"),
    ],
)
def test_lex_errors(
    source: str,
    position: int,
    fragment: str,
    registry: OperatorRegistry,
) -> None:
    """Los caracteres y números inválidos fallan con la posición exacta."""
    with pytest.raises(LexError) as error_info:
        tokenize(source, registry)

    error = error_info.value
    assert error.position == position
    assert fragment in error.message


def test_second_decimal_point_reports_one_based_column(registry: OperatorRegistry) -> None:
    """El segundo punto de ``1.2.3`` se señala en la columna 4."""
    with pytest.raises(LexError) as error_info:
        tokenize("1.2.3", registry)

    rendered = error_info.value.render("1.2.3")
    assert "columna 4" in rendered
    assert rendered.count("^") == 1


def test_lex_error_uses_syntax_code_and_kind(registry: OperatorRegistry) -> None:
    """Todo error léxico lleva el código y el tipo de sintaxis."""
    with pytest.raises(LexError) as error_info:
        tokenize("@", registry)

    error = error_info.value
    assert error.code == ExitCode.SYNTAX
    assert error.kind == "sintaxis"
    assert error.position == 0


def test_command_requires_allow_command(registry: OperatorRegistry) -> None:
    """Sin ``allow_command``, un comando al inicio es un error léxico."""
    with pytest.raises(LexError) as error_info:
        tokenize(":history", registry)

    error = error_info.value
    assert error.position == 0
    assert ":" in error.message


@pytest.mark.parametrize("allow_command", [False, True])
def test_colon_inside_expression_is_lex_error(
    allow_command: bool,
    registry: OperatorRegistry,
) -> None:
    """Un ``:`` que no abre la línea sigue siendo un error léxico."""
    with pytest.raises(LexError) as error_info:
        tokenize("1:2", registry, allow_command=allow_command)

    assert error_info.value.position == 1


def test_command_with_leading_blanks_is_rejected_without_allow_command(
    registry: OperatorRegistry,
) -> None:
    """El primer carácter no blanco decide dónde se señala el ``:``."""
    with pytest.raises(LexError) as error_info:
        tokenize("  :history", registry)

    assert error_info.value.position == 2


@pytest.mark.parametrize(
    ("source", "name", "start"),
    [
        (":history", "history", 0),
        ("  :history", "history", 2),
        (":m+ 2*3", "m+", 0),
        (":m+\t2", "m+", 0),
        (":History", "History", 0),
        (":", "", 0),
    ],
)
def test_command_token(
    source: str,
    name: str,
    start: int,
    registry: OperatorRegistry,
) -> None:
    """El comando emite nombre, posición y EOF; nada más de la línea."""
    tokens = tokenize(source, registry, allow_command=True)

    assert tokens == [
        Token(TokenKind.COMMAND, name, start),
        Token(TokenKind.EOF, "", len(source)),
    ]


@pytest.mark.parametrize("source", [":m+ 1+@", ":history 1 2 3", ":q!"])
def test_command_stops_lexing_rest_of_line(
    source: str,
    registry: OperatorRegistry,
) -> None:
    """El resto de la línea no se tokeniza ni se valida como expresión."""
    tokens = tokenize(source, registry, allow_command=True)

    assert len(tokens) == 2
    assert tokens[0].kind is TokenKind.COMMAND
    assert tokens[1] == Token(TokenKind.EOF, "", len(source))


def test_allow_command_without_colon_tokenizes_normally(registry: OperatorRegistry) -> None:
    """``allow_command`` no altera las líneas que no empiezan por ``:``."""
    assert _summary(tokenize("1+2", registry, allow_command=True)) == _summary(
        tokenize("1+2", registry)
    )


@pytest.mark.parametrize("source", ["", "1", "  1 + 2 ", "max(1, 2)", "  :history "])
def test_eof_is_always_last(source: str, registry: OperatorRegistry) -> None:
    """EOF cierra siempre la lista en la longitud total de la entrada."""
    allow_command = source.strip().startswith(":")
    tokens = tokenize(source, registry, allow_command=allow_command)

    assert tokens[-1] == Token(TokenKind.EOF, "", len(source))
    assert all(token.kind is not TokenKind.EOF for token in tokens[:-1])


@pytest.mark.parametrize("symbol", ["+", "-", "*", "/", "%", "^"])
def test_builtin_symbolic_operators(symbol: str, registry: OperatorRegistry) -> None:
    """Todos los operadores integrados se reconocen con su texto exacto."""
    tokens = tokenize(f"1{symbol}2", registry)

    assert tokens[1] == Token(TokenKind.OPERATOR, symbol, 1)


def test_two_character_operator_registered_in_test(registry: OperatorRegistry) -> None:
    """Un símbolo nuevo del registro se reconoce sin tocar el tokenizador."""
    _register_infix(registry, "//", _floor_divide)

    tokens = tokenize("8 // 3", registry)

    assert _summary(tokens) == [
        (TokenKind.NUMBER, "8", 0, Decimal("8")),
        (TokenKind.OPERATOR, "//", 2, None),
        (TokenKind.NUMBER, "3", 5, Decimal("3")),
        (TokenKind.EOF, "", 6, None),
    ]


def test_longest_registered_symbol_wins(registry: OperatorRegistry) -> None:
    """Con símbolos que comparten prefijo, gana el más largo."""
    _register_infix(registry, "++", _add)

    tokens = tokenize("1++2", registry)

    assert tokens[1] == Token(TokenKind.OPERATOR, "++", 1)
    assert tokens[2] == Token(TokenKind.NUMBER, "2", 3, Decimal("2"))


def test_spaces_and_tabs_are_ignored(registry: OperatorRegistry) -> None:
    """Espacios y tabulaciones no generan tokens ni desplazan las posiciones."""
    tokens = tokenize("  1\t+\t2  ", registry)

    assert _summary(tokens) == [
        (TokenKind.NUMBER, "1", 2, Decimal("1")),
        (TokenKind.OPERATOR, "+", 4, None),
        (TokenKind.NUMBER, "2", 6, Decimal("2")),
        (TokenKind.EOF, "", 9, None),
    ]


def test_identifiers_preserve_original_text(registry: OperatorRegistry) -> None:
    """Los identificadores se conservan tal cual, sin normalizar mayúsculas."""
    tokens = tokenize("max(ANS, _x1)", registry)

    assert _summary(tokens) == [
        (TokenKind.IDENT, "max", 0, None),
        (TokenKind.LPAREN, "(", 3, None),
        (TokenKind.IDENT, "ANS", 4, None),
        (TokenKind.COMMA, ",", 7, None),
        (TokenKind.IDENT, "_x1", 9, None),
        (TokenKind.RPAREN, ")", 12, None),
        (TokenKind.EOF, "", 13, None),
    ]


def test_adjacent_identifiers_stay_separate(registry: OperatorRegistry) -> None:
    """Dos identificadores seguidos producen dos tokens; el parser decide."""
    tokens = tokenize("hola mundo", registry)

    assert [token.kind for token in tokens] == [
        TokenKind.IDENT,
        TokenKind.IDENT,
        TokenKind.EOF,
    ]
    assert [token.start for token in tokens] == [0, 5, 10]


@pytest.mark.parametrize(
    ("source", "text", "value", "exponent"),
    [
        (".5", ".5", Decimal("0.5"), -1),
        ("5.", "5.", Decimal("5"), 0),
        ("0.30", "0.30", Decimal("0.30"), -2),
        ("042", "042", Decimal("42"), 0),
    ],
)
def test_numbers_are_exact_decimals(
    source: str,
    text: str,
    value: Decimal,
    exponent: int,
    registry: OperatorRegistry,
) -> None:
    """El número conserva su texto y su valor decimal exacto."""
    token = tokenize(source, registry)[0]

    assert token.kind is TokenKind.NUMBER
    assert token.text == text
    assert token.value == value
    assert token.value is not None
    assert token.value.as_tuple().exponent == exponent
