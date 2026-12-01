"""Errores controlados de la calculadora y códigos de salida."""

from __future__ import annotations

from enum import IntEnum

_ERROR_HEADERS: dict[str, str] = {
    "sintaxis": "error de sintaxis",
    "aritmético": "error aritmético",
    "uso": "error de uso",
    "entrada": "error de entrada",
    "extensión": "error de extensión",
    "interno": "error interno",
}


class ExitCode(IntEnum):
    """Códigos de salida estables del programa."""

    SUCCESS = 0
    INTERNAL = 1
    USAGE = 2
    SYNTAX = 3
    ARITHMETIC = 4
    INPUT = 5
    EXTENSION = 6


class CalcError(Exception):
    """Error controlado con mensaje, posición opcional y código de salida."""

    code: int = ExitCode.INTERNAL
    kind: str = "interno"

    def __init__(self, message: str, position: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.position = position

    def with_position(self, position: int) -> CalcError:
        """Devuelve una copia con la posición indicada si aún no la tiene."""
        if self.position is not None:
            return self
        return type(self)(self.message, position)

    def render(self, source: str) -> str:
        """Formatea el error con columna 1-based y una línea de caret alineada."""
        prefix = _ERROR_HEADERS.get(self.kind, f"error de {self.kind}")
        if self.position is None:
            return f"{prefix}: {self.message}"

        column = max(0, min(self.position, len(source))) + 1
        indent = "  "
        caret = " " * (len(indent) + column - 1) + "^"
        header = f"{prefix} (columna {column}): {self.message}"
        return f"{header}\n{indent}{source}\n{caret}"


class LexError(CalcError):
    """Error léxico: carácter, número u operador no reconocido."""

    code = ExitCode.SYNTAX
    kind = "sintaxis"


class ParseError(CalcError):
    """Error de sintaxis detectado al construir el AST."""

    code = ExitCode.SYNTAX
    kind = "sintaxis"


class EvalError(CalcError):
    """Error aritmético producido durante la evaluación."""

    code = ExitCode.ARITHMETIC
    kind = "aritmético"


class DivisionByZeroError(EvalError):
    """División o módulo con divisor cero."""


class NumericOverflowError(EvalError):
    """Resultado fuera del rango representable o cálculo desmedido."""


class DomainError(EvalError):
    """Operación sin resultado real en el dominio decimal."""


class UndefinedConstantError(EvalError):
    """Constante desconocida o todavía no definida."""


class RegistryError(CalcError):
    """Definición inválida en el registro de operadores."""

    code = ExitCode.EXTENSION
    kind = "extensión"


class UsageError(CalcError):
    """Error de uso de la interfaz de línea de comandos."""

    code = ExitCode.USAGE
    kind = "uso"


class InputLimitError(CalcError):
    """Entrada que excede los límites de longitud o profundidad."""

    code = ExitCode.INPUT
    kind = "entrada"
