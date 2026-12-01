"""Nodos inmutables del árbol de sintaxis abstracta de una expresión.

El parser produce estos nodos y el evaluador los consume. Ninguna estructura
conoce al parser, al registro de operadores ni al evaluador: solo transporta
la forma de la expresión y la posición 0-based del token que la origina.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TypeAlias


@dataclass(frozen=True, slots=True)
class Number:
    """Literal numérico exacto y posición del token que lo representa."""

    value: Decimal
    position: int


@dataclass(frozen=True, slots=True)
class UnaryOp:
    """Aplicación de un operador prefijo a un único operando."""

    operator: str
    operand: Node
    position: int


@dataclass(frozen=True, slots=True)
class BinaryOp:
    """Aplicación de un operador infijo a dos operandos."""

    operator: str
    left: Node
    right: Node
    position: int


@dataclass(frozen=True, slots=True)
class Call:
    """Llamada a una función registrada con sus argumentos ya parseados."""

    name: str
    args: tuple[Node, ...]
    position: int


@dataclass(frozen=True, slots=True)
class Constant:
    """Identificador sin paréntesis; el evaluador decide si está definido."""

    name: str
    position: int


Node: TypeAlias = Number | UnaryOp | BinaryOp | Call | Constant
"""Unión de todos los nodos que puede devolver el parser."""
