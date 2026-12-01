"""Registro de operadores: descripción, validación y resolución."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from calculator.errors import RegistryError


class Associativity(StrEnum):
    """Forma en que se agrupan los operandos de un operador."""

    LEFT = "left"
    RIGHT = "right"
    NONE = "none"


class OperatorKind(StrEnum):
    """Naturaleza del operador dentro de una expresión."""

    SYMBOLIC_INFIX = "symbolic_infix"
    SYMBOLIC_PREFIX = "symbolic_prefix"
    NAMED = "named"


@dataclass(frozen=True, slots=True)
class OperatorSpec:
    """Definición inmutable de un operador registrado."""

    symbol: str
    arity: int | None
    precedence: int
    associativity: Associativity
    evaluate: Callable[[Sequence[Decimal]], Decimal]
    kind: OperatorKind


_IDENTIFIER_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_SYMBOLIC_KINDS = (OperatorKind.SYMBOLIC_INFIX, OperatorKind.SYMBOLIC_PREFIX)


def _is_integer(value: object) -> bool:
    """Indica si el valor es un entero real, excluyendo los booleanos."""
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_symbol(spec: OperatorSpec) -> None:
    """Comprueba que el símbolo no esté vacío ni contenga espacios."""
    if not isinstance(spec.symbol, str) or not spec.symbol:
        raise RegistryError("el símbolo del operador no puede estar vacío")
    if any(character.isspace() for character in spec.symbol):
        raise RegistryError(f"el símbolo del operador no puede contener espacios: {spec.symbol!r}")


def _validate_kind_and_symbol(spec: OperatorSpec) -> None:
    """Comprueba la coherencia entre el tipo y la forma del símbolo."""
    if not isinstance(spec.kind, OperatorKind):
        raise RegistryError(f"tipo de operador inválido: {spec.kind!r}")

    is_name = _IDENTIFIER_PATTERN.fullmatch(spec.symbol) is not None
    if spec.kind is OperatorKind.NAMED and not is_name:
        raise RegistryError(
            f"el nombre de una función debe empezar por letra o '_': {spec.symbol!r}"
        )
    if spec.kind in _SYMBOLIC_KINDS and is_name:
        raise RegistryError(
            f"un operador simbólico no puede tener forma de nombre: {spec.symbol!r}"
        )


def _validate_precedence(spec: OperatorSpec) -> None:
    """Comprueba que la precedencia sea un entero positivo."""
    if not _is_integer(spec.precedence) or spec.precedence <= 0:
        raise RegistryError(f"la precedencia debe ser un entero positivo: {spec.precedence!r}")


def _validate_arity(spec: OperatorSpec) -> None:
    """Comprueba la aridad y su relación con el tipo de operador."""
    if spec.arity is not None and (not _is_integer(spec.arity) or spec.arity < 1):
        raise RegistryError(f"la aridad debe ser un entero positivo o None: {spec.arity!r}")

    if spec.kind in _SYMBOLIC_KINDS and spec.arity not in (1, 2):
        raise RegistryError(f"un operador simbólico debe tener aridad 1 o 2: {spec.symbol!r}")


def _validate_associativity(spec: OperatorSpec) -> None:
    """Comprueba la asociatividad y rechaza NONE en operadores binarios."""
    if not isinstance(spec.associativity, Associativity):
        raise RegistryError(f"asociatividad inválida: {spec.associativity!r}")
    if spec.arity == 2 and spec.associativity is Associativity.NONE:
        raise RegistryError(
            f"un operador binario no puede tener asociatividad NONE: {spec.symbol!r}"
        )


def _validate_spec(spec: OperatorSpec) -> None:
    """Aplica todas las validaciones de una definición de operador."""
    if not isinstance(spec, OperatorSpec):
        raise RegistryError(f"se esperaba un OperatorSpec: {spec!r}")
    _validate_symbol(spec)
    _validate_kind_and_symbol(spec)
    _validate_precedence(spec)
    _validate_arity(spec)
    _validate_associativity(spec)
    if not callable(spec.evaluate):
        raise RegistryError(f"la función de evaluación no es invocable: {spec.symbol!r}")


class OperatorRegistry:
    """Almacén de operadores validados, resoluble por símbolo o por nombre.

    Se crea vacío y se puebla antes de construir el tokenizador y el parser.
    Durante la evaluación el registro no debe mutarse.
    """

    def __init__(self) -> None:
        self._symbolic: dict[tuple[str, OperatorKind], OperatorSpec] = {}
        self._named: dict[str, OperatorSpec] = {}

    def register(self, spec: OperatorSpec) -> None:
        """Valida y añade una definición al registro.

        Los símbolos se distinguen exactamente y pueden coexistir como infijo
        y prefijo, ya que son operadores distintos. Los nombres de funciones
        no distinguen mayúsculas de minúsculas.
        """
        _validate_spec(spec)

        if spec.kind is OperatorKind.NAMED:
            key = spec.symbol.upper()
            if key in self._named:
                raise RegistryError(f"función duplicada en el registro: {spec.symbol!r}")
            self._named[key] = spec
            return

        key = (spec.symbol, spec.kind)
        if key in self._symbolic:
            raise RegistryError(f"operador duplicado en el registro: {spec.symbol!r}")
        self._symbolic[key] = spec

    def get(self, symbol: str, kind: OperatorKind | None = None) -> OperatorSpec:
        """Devuelve la definición del operador indicado.

        Los nombres se resuelven sin distinguir mayúsculas y los símbolos de
        forma exacta. Si un símbolo está registrado como infijo y como prefijo,
        ``get`` devuelve el infijo salvo que se indique ``kind``.
        """
        if not isinstance(symbol, str):
            raise RegistryError(f"el símbolo debe ser una cadena: {symbol!r}")

        if kind is None:
            named = self._named.get(symbol.upper())
            if named is not None:
                return named
            for symbolic_kind in _SYMBOLIC_KINDS:
                spec = self._symbolic.get((symbol, symbolic_kind))
                if spec is not None:
                    return spec
            raise RegistryError(f"operador no registrado: {symbol!r}")

        if not isinstance(kind, OperatorKind):
            raise RegistryError(f"tipo de operador inválido: {kind!r}")

        if kind is OperatorKind.NAMED:
            spec = self._named.get(symbol.upper())
            if spec is None:
                raise RegistryError(f"función no registrada: {symbol!r}")
            return spec

        spec = self._symbolic.get((symbol, kind))
        if spec is None:
            raise RegistryError(f"operador no registrado: {symbol!r}")
        return spec

    def symbols(self) -> list[str]:
        """Devuelve los símbolos simbólicos ordenados por longitud descendente."""
        unique_symbols = {symbol for symbol, _kind in self._symbolic}
        return sorted(unique_symbols, key=lambda symbol: (-len(symbol), symbol))

    def named(self) -> dict[str, OperatorSpec]:
        """Devuelve una copia de las funciones con nombre en mayúsculas."""
        return dict(self._named)
