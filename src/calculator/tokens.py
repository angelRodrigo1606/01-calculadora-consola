"""Modelo de tokens producidos por el análisis léxico."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class TokenKind(StrEnum):
    """Tipos de token reconocidos por el tokenizador."""

    NUMBER = "NUMBER"
    OPERATOR = "OPERATOR"
    IDENT = "IDENT"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COMMA = "COMMA"
    COMMAND = "COMMAND"
    EOF = "EOF"


@dataclass(frozen=True, slots=True)
class Token:
    """Token inmutable con su texto, offset 0-based y valor decimal opcional."""

    kind: TokenKind
    text: str
    start: int
    value: Decimal | None = None
