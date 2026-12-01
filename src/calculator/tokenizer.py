"""Análisis léxico de una línea de entrada.

El tokenizador es la primera capa del pipeline: convierte el texto en tokens
con su offset 0-based, sin interpretar la gramática. Los operadores simbólicos
se consultan al registro para que añadir uno nuevo no requiera tocar este
módulo.
"""

from __future__ import annotations

import re
from decimal import Decimal

from calculator.errors import LexError
from calculator.registry import OperatorRegistry
from calculator.tokens import Token, TokenKind

_NUMBER_PATTERN = re.compile(r"\d+(?:\.\d*)?|\.\d+")
_IDENTIFIER_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BLANK_CHARACTERS = " \t"
_SINGLE_CHARACTER_TOKENS = {
    "(": TokenKind.LPAREN,
    ")": TokenKind.RPAREN,
    ",": TokenKind.COMMA,
}


def tokenize(
    source: str,
    registry: OperatorRegistry,
    *,
    allow_command: bool = False,
) -> list[Token]:
    """Convierte una línea en tokens y siempre cierra la lista con EOF.

    Se ignoran espacios y tabulaciones. Los números se construyen con
    ``Decimal(text)`` para conservar el valor exacto. Los operadores se
    reconocen a partir de ``registry.symbols()``, que los entrega ordenados de
    más largo a más corto, de modo que ``//`` gana a ``/``.

    Si ``allow_command`` es verdadero y el primer carácter no blanco es ``:``,
    se emite un único token ``COMMAND`` con el nombre y se deja de analizar el
    resto de la línea. En caso contrario, cualquier ``:`` es un error léxico.

    Args:
        source: línea de entrada.
        registry: registro con los símbolos simbólicos admitidos.
        allow_command: permite un comando al inicio de la línea.

    Returns:
        Lista de tokens terminada en un token ``EOF`` en ``len(source)``.

    Raises:
        LexError: si aparece un número mal formado, un carácter inesperado o,
            sin ``allow_command``, un comando.
    """
    tokens: list[Token] = []
    length = len(source)
    index = _skip_blanks(source, 0)

    if allow_command and index < length and source[index] == ":":
        return _command_tokens(source, index)

    symbols = registry.symbols()

    while index < length:
        character = source[index]

        if character in _BLANK_CHARACTERS:
            index = _skip_blanks(source, index)
            continue

        if character == ":":
            raise LexError("':' solo se admite al inicio como comando", index)

        number = _NUMBER_PATTERN.match(source, index)
        if number is not None:
            text = number.group()
            end = number.end()
            if end < length and source[end] == ".":
                raise LexError("número mal formado: segundo punto decimal", end)
            tokens.append(Token(TokenKind.NUMBER, text, index, Decimal(text)))
            index = end
            continue

        identifier = _IDENTIFIER_PATTERN.match(source, index)
        if identifier is not None:
            tokens.append(Token(TokenKind.IDENT, identifier.group(), index))
            index = identifier.end()
            continue

        simple_kind = _SINGLE_CHARACTER_TOKENS.get(character)
        if simple_kind is not None:
            tokens.append(Token(simple_kind, character, index))
            index += 1
            continue

        matched_symbol = _match_symbol(source, index, symbols)
        if matched_symbol is not None:
            tokens.append(Token(TokenKind.OPERATOR, matched_symbol, index))
            index += len(matched_symbol)
            continue

        raise LexError(f"carácter inesperado {character!r}", index)

    tokens.append(Token(TokenKind.EOF, "", length))
    return tokens


def _skip_blanks(source: str, index: int) -> int:
    """Avanza sobre espacios y tabulaciones desde el índice indicado."""
    while index < len(source) and source[index] in _BLANK_CHARACTERS:
        index += 1
    return index


def _command_tokens(source: str, start: int) -> list[Token]:
    """Extrae el comando que empieza en ``start`` y cierra con EOF.

    El nombre es el texto entre ``:`` y el primer espacio o tabulación. No se
    analiza el resto de la línea: los argumentos los procesa la CLI con el
    mismo pipeline.
    """
    end = start + 1
    while end < len(source) and source[end] not in _BLANK_CHARACTERS:
        end += 1

    command = Token(TokenKind.COMMAND, source[start + 1 : end], start)
    return [command, Token(TokenKind.EOF, "", len(source))]


def _match_symbol(source: str, index: int, symbols: list[str]) -> str | None:
    """Devuelve el primer símbolo registrado que coincide en ``index``.

    Los símbolos llegan ordenados por longitud descendente, así que el primero
    que encaja es el más largo posible.
    """
    for symbol in symbols:
        if source.startswith(symbol, index):
            return symbol
    return None
