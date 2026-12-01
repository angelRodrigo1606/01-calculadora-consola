"""Interfaz de línea de comandos: modos interactivo y no interactivo.

La CLI es la única capa que conoce ``sys.argv``, los flujos estándar, los
códigos de salida y el formato de presentación. No tokeniza, no parsea ni
evalúa por su cuenta: orquesta el tokenizador, el parser, el evaluador y el
estado de sesión.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Context, Decimal
from typing import NoReturn, TextIO

from calculator.errors import (
    CalcError,
    ExitCode,
    InputLimitError,
    UndefinedConstantError,
    UsageError,
)
from calculator.evaluator import evaluate
from calculator.numeric import (
    build_context,
    format_result,
    validate_precision,
    validate_rounding,
)
from calculator.operators import build_registry
from calculator.parser import DEFAULT_MAX_DEPTH, parse
from calculator.registry import OperatorRegistry
from calculator.state import SessionState
from calculator.tokenizer import tokenize
from calculator.tokens import TokenKind

DEFAULT_PRECISION = 28
DEFAULT_ROUNDING = "HALF_UP"
DEFAULT_MAX_LENGTH = 1000
PROMPT = "calc> "

_EXIT_COMMANDS = frozenset({"quit", "exit", "q"})
_EXPRESSION_AFTER_DASH = re.compile(r"^-(?:\d|\.\d)")
_COMMANDS_HELP = """\
Comandos interactivos:
  :help             muestra esta ayuda
  :history          lista las operaciones registradas
  :repeat           reevalúa la última operación y la registra de nuevo
  :undo             deshace la última operación y restaura ANS
  :ans              muestra ANS o indica que no está definido
  :mem              muestra la memoria M
  :m+ [expresión]   suma a M la expresión indicada o ANS
  :m- [expresión]   resta de M la expresión indicada o ANS
  :quit, :exit, :q  sale de la calculadora con código 0

Códigos de salida:
  0 éxito, 1 error interno, 2 error de uso, 3 error de sintaxis,
  4 error aritmético, 5 error de entrada, 6 error de extensión."""


class _ArgumentParser(argparse.ArgumentParser):
    """Parser de argparse que convierte los errores de uso en ``UsageError``.

    ``argparse`` termina el proceso con ``SystemExit`` ante una opción
    inválida. La CLI necesita poder probarse sin ``sys.exit``, así que los
    errores se elevan como ``CalcError`` y se informan en el punto único de
    captura.
    """

    def error(self, message: str) -> NoReturn:
        raise UsageError(message)

    def _parse_optional(
        self, arg_string: str
    ) -> tuple[argparse.Action | None, str, str | None] | None:
        """Trata como expresión un argumento que empieza por ``-`` y un número.

        ``argparse`` solo reconoce como posicionales los números negativos
        simples (``-5``), no expresiones como ``-2^2``. Sin este ajuste habría
        que escribir ``calc -- -2^2``; los nombres de opción y los flags
        desconocidos (``--nope``, ``-x``) conservan su tratamiento habitual.
        """
        parsed = super()._parse_optional(arg_string)
        if parsed is not None and _EXPRESSION_AFTER_DASH.match(arg_string):
            return None
        return parsed


@dataclass(frozen=True, slots=True)
class _Settings:
    """Configuración validada de una ejecución."""

    precision: int
    rounding: str
    max_length: int
    max_depth: int


@dataclass(frozen=True, slots=True)
class _Options:
    """Resultado del análisis de argumentos de la línea de comandos."""

    expression: str | None
    settings: _Settings


@dataclass(slots=True)
class _Session:
    """Pipeline configurado y estado persistente de una sesión."""

    settings: _Settings
    registry: OperatorRegistry
    state: SessionState
    context: Context

    def evaluate(self, expression: str) -> Decimal:
        """Evalúa una expresión sin registrarla en el historial.

        Comprueba la longitud antes de tokenizar, delega el análisis en el
        tokenizador y el parser, y evalúa el AST con el estado de la sesión.
        """
        if len(expression) > self.settings.max_length:
            raise InputLimitError(
                f"la expresión supera la longitud máxima de {self.settings.max_length} caracteres"
            )

        tokens = tokenize(expression, self.registry)
        node = parse(tokens, self.registry, max_depth=self.settings.max_depth)
        return evaluate(node, self.registry, self.state, self.context)

    def evaluate_and_record(self, expression: str) -> Decimal:
        """Evalúa una expresión y la registra como operación correcta."""
        result = self.evaluate(expression)
        self.state.record(
            expression,
            result,
            self.settings.precision,
            self.settings.rounding,
        )
        return result


def _build_parser() -> argparse.ArgumentParser:
    """Construye el parser de argumentos con todas las opciones públicas."""
    parser = _ArgumentParser(
        prog="calc",
        description="Calculadora de expresiones aritméticas con aritmética decimal.",
    )
    parser.add_argument(
        "expression",
        nargs="?",
        help="expresión a evaluar; sin ella se abre el modo interactivo",
    )
    parser.add_argument(
        "-p",
        "--precision",
        type=int,
        default=DEFAULT_PRECISION,
        metavar="N",
        help=f"dígitos de precisión (1-1000, por defecto {DEFAULT_PRECISION})",
    )
    parser.add_argument(
        "-r",
        "--rounding",
        default=DEFAULT_ROUNDING,
        metavar="MODO",
        help=(
            "modo de redondeo: HALF_UP, HALF_EVEN, HALF_DOWN, UP, DOWN, "
            f"CEILING, FLOOR, 05UP (por defecto {DEFAULT_ROUNDING})"
        ),
    )
    parser.add_argument(
        "--max-length",
        type=int,
        default=DEFAULT_MAX_LENGTH,
        metavar="N",
        help=f"longitud máxima de la entrada (por defecto {DEFAULT_MAX_LENGTH})",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_MAX_DEPTH,
        metavar="N",
        help=f"profundidad máxima de anidamiento (por defecto {DEFAULT_MAX_DEPTH})",
    )
    return parser


def _require_positive(name: str, value: int) -> int:
    """Exige que una opción numérica sea estrictamente positiva."""
    if value <= 0:
        raise UsageError(f"{name} debe ser un entero positivo: {value}")
    return value


def _parse_options(argv: Sequence[str] | None) -> _Options:
    """Analiza y valida los argumentos de una ejecución."""
    parser = _build_parser()
    namespace = parser.parse_args(argv)

    precision = validate_precision(namespace.precision)
    rounding = validate_rounding(namespace.rounding)
    max_length = _require_positive("--max-length", namespace.max_length)
    max_depth = _require_positive("--max-depth", namespace.max_depth)

    expression: str | None = namespace.expression
    if expression is not None and expression.lstrip().startswith(":"):
        raise UsageError(
            "los comandos solo están disponibles en el modo interactivo; "
            "ejecuta la calculadora sin expresión para usarlos"
        )

    return _Options(
        expression=expression,
        settings=_Settings(
            precision=precision,
            rounding=rounding,
            max_length=max_length,
            max_depth=max_depth,
        ),
    )


def _build_session(settings: _Settings) -> _Session:
    """Crea el registro, el contexto decimal y el estado de una sesión."""
    return _Session(
        settings=settings,
        registry=build_registry(),
        state=SessionState(),
        context=build_context(settings.precision, settings.rounding),
    )


def _help_text(registry: OperatorRegistry) -> str:
    """Compone la ayuda del modo interactivo a partir del registro real."""
    symbols = " ".join(registry.symbols())
    functions = ", ".join(name.lower() for name in sorted(registry.named()))
    usage = _build_parser().format_help().rstrip()
    return (
        f"{usage}\n\n"
        f"Operadores: {symbols}\n"
        f"Funciones: {functions}\n"
        "Constantes: ANS, MEM\n\n"
        f"{_COMMANDS_HELP}"
    )


def _write_line(stream: TextIO, text: str) -> None:
    """Escribe una línea completa en un flujo de texto."""
    stream.write(text + "\n")


def _write_error(error: CalcError, source: str) -> None:
    """Muestra un error controlado en ``stderr`` con su contexto."""
    sys.stderr.write(error.render(source) + "\n")


def _relocate_error(error: CalcError, offset: int) -> CalcError:
    """Desplaza la posición de un error del argumento a la línea completa.

    Los comandos con argumento (``:m+ 2*3``) tokenizan solo el argumento, así
    que sus columnas son relativas a él. Para señalar la causa sobre la línea
    original basta con sumar el offset del argumento.
    """
    if error.position is None or offset == 0:
        return error
    return type(error)(error.message, error.position + offset)


def _stdin_is_tty() -> bool:
    """Indica si la entrada estándar es un terminal interactivo."""
    isatty = getattr(sys.stdin, "isatty", None)
    if not callable(isatty):
        return False
    try:
        return bool(isatty())
    except (OSError, ValueError):
        return False


def _run_expression(session: _Session, expression: str) -> int:
    """Evalúa una expresión en modo no interactivo.

    El error se eleva al punto único de captura de ``main``, que conoce la
    expresión para poder dibujar la línea de caret.
    """
    result = session.evaluate(expression)
    _write_line(sys.stdout, format_result(result))
    return int(ExitCode.SUCCESS)


def _run_interactive(session: _Session) -> int:
    """Ejecuta el bucle interactivo hasta un comando de salida o EOF."""
    show_prompt = _stdin_is_tty()

    while True:
        if show_prompt:
            sys.stdout.write(PROMPT)
            sys.stdout.flush()

        try:
            line = sys.stdin.readline()
        except KeyboardInterrupt:
            sys.stdout.write("\n")
            sys.stdout.flush()
            continue
        except (OSError, UnicodeError) as error:
            _write_error(InputLimitError(f"no se pudo leer la entrada: {error}"), "")
            return int(ExitCode.INPUT)

        if line == "":
            return int(ExitCode.SUCCESS)

        try:
            should_exit = _process_line(session, line)
        except KeyboardInterrupt:
            sys.stdout.write("\n")
            sys.stdout.flush()
            continue

        if should_exit:
            return int(ExitCode.SUCCESS)


def _process_line(session: _Session, line: str) -> bool:
    """Procesa una línea interactiva y devuelve ``True`` si hay que salir.

    Este es el punto único de captura de errores controlados del modo
    interactivo: se informa del error y se conserva el estado de la sesión.
    """
    source = line.strip()
    if not source:
        return False

    try:
        if source.startswith(":"):
            return _run_command(session, source)

        result = session.evaluate_and_record(source)
    except CalcError as error:
        _write_error(error, source)
        return False

    _write_line(sys.stdout, format_result(result))
    return False


def _split_command(session: _Session, line: str) -> tuple[str, str]:
    """Separa el nombre del comando y su argumento usando el tokenizador."""
    tokens = tokenize(line, session.registry, allow_command=True)
    command = tokens[0]
    if command.kind is not TokenKind.COMMAND:
        raise UsageError("se esperaba un comando al inicio de la línea")

    name = command.text
    argument = line[command.start + len(name) + 1 :].strip()
    return name, argument


def _run_command(session: _Session, line: str) -> bool:
    """Ejecuta un comando interactivo y devuelve ``True`` si hay que salir."""
    name, argument = _split_command(session, line)

    if name in _EXIT_COMMANDS:
        return True

    if name == "help":
        _write_line(sys.stdout, _help_text(session.registry))
    elif name == "history":
        _show_history(session)
    elif name == "repeat":
        _repeat(session)
    elif name == "undo":
        _undo(session)
    elif name == "ans":
        _show_ans(session)
    elif name == "mem":
        _write_line(sys.stdout, f"M = {format_result(session.state.memory)}")
    elif name in ("m+", "m-"):
        _update_memory(session, line, argument, add=name == "m+")
    else:
        raise UsageError(f"comando desconocido: :{name}; usa :help para ver los comandos")

    return False


def _show_history(session: _Session) -> None:
    """Lista índice, expresión y resultado de cada operación registrada."""
    entries = session.state.history_view()
    if not entries:
        _write_line(sys.stdout, "no hay operaciones en el historial")
        return

    for entry in entries:
        _write_line(
            sys.stdout,
            f"{entry.index}: {entry.expression} = {format_result(entry.result)}",
        )


def _repeat(session: _Session) -> None:
    """Reevalúa la última expresión y registra una entrada nueva."""
    expression = session.state.repeat_expression()
    if expression is None:
        raise UsageError("no hay operaciones en el historial que repetir")

    result = session.evaluate_and_record(expression)
    _write_line(sys.stdout, format_result(result))


def _undo(session: _Session) -> None:
    """Deshace la última entrada, restaura ANS y muestra lo eliminado."""
    removed = session.state.undo()
    if removed is None:
        raise UsageError("no hay operaciones en el historial que deshacer")

    _write_line(
        sys.stdout,
        f"deshecho: {removed.index}: {removed.expression} = {format_result(removed.result)}",
    )


def _show_ans(session: _Session) -> None:
    """Muestra ``ANS`` o indica que todavía no está definido."""
    if session.state.ans is None:
        _write_line(sys.stdout, "ANS no está definido")
        return

    _write_line(sys.stdout, f"ANS = {format_result(session.state.ans)}")


def _update_memory(session: _Session, line: str, argument: str, *, add: bool) -> None:
    """Suma o resta a ``M`` una expresión o ``ANS``, sin tocar el historial."""
    if argument:
        offset = len(line) - len(argument)
        try:
            value = session.evaluate(argument)
        except CalcError as error:
            relocated = _relocate_error(error, offset)
            if relocated is error:
                raise
            raise relocated from error
    else:
        if session.state.ans is None:
            raise UndefinedConstantError("ANS no está definido")
        value = session.state.ans

    if add:
        session.state.memory_add(value)
    else:
        session.state.memory_subtract(value)

    _write_line(sys.stdout, f"M = {format_result(session.state.memory)}")


def _exit_code(exit_request: SystemExit) -> int:
    """Traduce el ``SystemExit`` de argparse (por ejemplo, ``--help``) a código."""
    code = exit_request.code
    return code if isinstance(code, int) else int(ExitCode.USAGE)


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta la calculadora y devuelve el código de salida del proceso.

    No llama a ``sys.exit``: es una función pura respecto al proceso para que
    las pruebas puedan invocarla directamente. ``__main__`` convierte el valor
    devuelto en el estado de salida.
    """
    expression = ""

    try:
        try:
            options = _parse_options(argv)
        except SystemExit as exit_request:
            return _exit_code(exit_request)

        # ``_process_line`` es el punto único de captura del modo interactivo;
        # este ``except`` cubre la ruta no interactiva y el arranque.
        session = _build_session(options.settings)
        if options.expression is not None:
            expression = options.expression
            return _run_expression(session, expression)

        return _run_interactive(session)
    except CalcError as error:
        _write_error(error, expression)
        return int(error.code)
    except Exception:
        _write_line(sys.stderr, "error interno inesperado")
        return int(ExitCode.INTERNAL)
