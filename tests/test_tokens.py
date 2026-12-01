"""Pruebas del modelo de tokens."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from calculator.tokens import Token, TokenKind


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("NUMBER", "NUMBER"),
        ("OPERATOR", "OPERATOR"),
        ("IDENT", "IDENT"),
        ("LPAREN", "LPAREN"),
        ("RPAREN", "RPAREN"),
        ("COMMA", "COMMA"),
        ("COMMAND", "COMMAND"),
        ("EOF", "EOF"),
    ],
)
def test_token_kind_values(name: str, value: str) -> None:
    """Cada tipo de token tiene el valor textual acordado."""
    assert TokenKind[name].value == value


@pytest.mark.parametrize(
    ("kind", "text", "start", "value"),
    [
        (TokenKind.NUMBER, "0", 0, Decimal("0")),
        (TokenKind.NUMBER, "42", 3, Decimal("42")),
        (TokenKind.NUMBER, "3.14", 1, Decimal("3.14")),
        (TokenKind.NUMBER, ".5", 2, Decimal("0.5")),
        (TokenKind.NUMBER, "5.", 5, Decimal("5")),
        (TokenKind.OPERATOR, "+", 1, None),
        (TokenKind.IDENT, "max", 4, None),
        (TokenKind.LPAREN, "(", 0, None),
        (TokenKind.RPAREN, ")", 6, None),
        (TokenKind.COMMA, ",", 7, None),
        (TokenKind.COMMAND, "history", 0, None),
        (TokenKind.EOF, "", 8, None),
    ],
)
def test_token_fields(kind: TokenKind, text: str, start: int, value: Decimal | None) -> None:
    """El token conserva tipo, texto, offset 0-based y valor."""
    token = Token(kind=kind, text=text, start=start, value=value)

    assert token.kind is kind
    assert token.text == text
    assert token.start == start
    assert token.value == value


def test_value_defaults_to_none() -> None:
    """Los tokens que no son números no necesitan valor explícito."""
    token = Token(TokenKind.OPERATOR, "-", 4)

    assert token.value is None


def test_number_values_are_exact_decimals() -> None:
    """Los literales decimales se guardan sin pasar por coma flotante."""
    half = Token(TokenKind.NUMBER, ".5", 0, Decimal("0.5"))
    whole = Token(TokenKind.NUMBER, "5.", 1, Decimal("5"))

    assert half.value == Decimal("0.5")
    assert half.value == Decimal(1) / Decimal(2)
    assert whole.value == Decimal("5")
    assert whole.value.as_tuple().exponent == 0


def test_eof_token_uses_source_length_as_start() -> None:
    """El token EOF se construye al final de la entrada con texto vacío."""
    source = "1 + 2"
    token = Token(TokenKind.EOF, "", len(source))

    assert token.kind is TokenKind.EOF
    assert token.text == ""
    assert token.start == len(source)
    assert token.value is None


def test_tokens_compare_by_fields() -> None:
    """Dos tokens con los mismos campos son iguales y comparten hash."""
    first = Token(TokenKind.NUMBER, "1", 0, Decimal("1"))
    second = Token(TokenKind.NUMBER, "1", 0, Decimal("1"))

    assert first == second
    assert hash(first) == hash(second)
    assert first != Token(TokenKind.NUMBER, "2", 0, Decimal("2"))
    assert first != Token(TokenKind.NUMBER, "1", 1, Decimal("1"))
    assert first != Token(TokenKind.IDENT, "1", 0, Decimal("1"))


def test_token_is_immutable() -> None:
    """El dataclass congelado impide modificar sus campos."""
    token = Token(TokenKind.NUMBER, "1", 0, Decimal("1"))

    with pytest.raises(FrozenInstanceError):
        token.text = "2"


def test_token_uses_slots() -> None:
    """El token no mantiene un diccionario de atributos."""
    token = Token(TokenKind.NUMBER, "1", 0, Decimal("1"))

    assert not hasattr(token, "__dict__")


def test_token_repr_is_readable() -> None:
    """La representación incluye tipo, texto, posición y valor."""
    token = Token(TokenKind.NUMBER, "3.14", 2, Decimal("3.14"))
    representation = repr(token)

    assert "kind=" in representation
    assert "TokenKind.NUMBER" in representation
    assert "text='3.14'" in representation
    assert "start=2" in representation
    assert "Decimal('3.14')" in representation
