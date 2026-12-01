"""Parser de descenso recursivo con escalado de precedencia.

Convierte la lista de tokens que produce el tokenizador en un AST tipado.
La precedencia, la asociatividad y la aridad se consultan siempre al registro
de operadores, de modo que este módulo no contiene tablas de operadores. La
profundidad de recursión está acotada por ``max_depth`` para no desbordar la
pila con entradas muy anidadas.
"""

from __future__ import annotations

from calculator.ast_nodes import BinaryOp, Call, Constant, Node, Number, UnaryOp
from calculator.errors import InputLimitError, ParseError, RegistryError
from calculator.registry import (
    Associativity,
    OperatorKind,
    OperatorRegistry,
    OperatorSpec,
)
from calculator.tokens import Token, TokenKind

DEFAULT_MAX_DEPTH = 100


def parse(
    tokens: list[Token],
    registry: OperatorRegistry,
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> Node:
    """Construye el AST de una lista de tokens terminada en ``EOF``.

    Args:
        tokens: tokens producidos por el tokenizador, con ``EOF`` al final.
        registry: registro con precedencias, asociatividad y aridades.
        max_depth: profundidad máxima de anidamiento permitida.

    Returns:
        Nodo raíz del AST.

    Raises:
        ParseError: si la secuencia no forma una expresión válida.
        InputLimitError: si el anidamiento supera ``max_depth``.
    """
    return Parser(tokens, registry, max_depth=max_depth).parse()


class Parser:
    """Estado y reglas de un análisis sintáctico concreto."""

    def __init__(
        self,
        tokens: list[Token],
        registry: OperatorRegistry,
        *,
        max_depth: int,
    ) -> None:
        if not tokens:
            raise ParseError("no hay tokens para analizar", 0)

        self._tokens = tokens
        self._registry = registry
        self._max_depth = max_depth
        self._index = 0
        self._depth = 0

    def parse(self) -> Node:
        """Parsea la expresión completa y exige que solo quede ``EOF``."""
        if self._current.kind is TokenKind.EOF:
            raise ParseError("expresión vacía", self._current.start)

        node = self._parse_expression(0)
        if self._current.kind is not TokenKind.EOF:
            raise self._unexpected(self._current)
        return node

    @property
    def _current(self) -> Token:
        """Token que se está analizando en este momento."""
        return self._tokens[self._index]

    def _advance(self) -> Token:
        """Consume y devuelve el token actual, sin pasar del ``EOF``."""
        token = self._current
        if self._index < len(self._tokens) - 1:
            self._index += 1
        return token

    def _enter(self) -> None:
        """Incrementa la profundidad y aborta si supera el límite."""
        self._depth += 1
        if self._depth > self._max_depth:
            raise InputLimitError(
                f"profundidad máxima excedida (límite {self._max_depth})",
                self._current.start,
            )

    def _parse_expression(self, min_precedence: int) -> Node:
        """Parsea un prefijo y encadena los infijos con precedencia suficiente."""
        self._enter()
        try:
            left = self._parse_prefix()
            while True:
                token = self._current
                spec = self._infix_spec(token)
                if spec is None or spec.precedence < min_precedence:
                    break

                self._advance()
                if self._current.kind is TokenKind.EOF:
                    raise ParseError(
                        f"se esperaba un operando después de {spec.symbol!r}",
                        self._current.start,
                    )

                next_precedence = spec.precedence
                if spec.associativity is not Associativity.RIGHT:
                    next_precedence += 1
                right = self._parse_expression(next_precedence)
                left = BinaryOp(spec.symbol, left, right, token.start)
            return left
        finally:
            self._depth -= 1

    def _parse_prefix(self) -> Node:
        """Parsea el inicio de un operando: número, nombre, paréntesis o prefijo."""
        token = self._current

        if token.kind is TokenKind.NUMBER:
            self._advance()
            if token.value is None:
                raise ParseError("número sin valor decimal", token.start)
            return Number(token.value, token.start)

        if token.kind is TokenKind.IDENT:
            self._advance()
            if self._current.kind is TokenKind.LPAREN:
                return self._parse_call(token)
            if self._registry.named().get(token.text.upper()) is not None:
                raise ParseError(
                    f"falta '(' después de la función {token.text!r}",
                    token.start,
                )
            return Constant(token.text, token.start)

        if token.kind is TokenKind.LPAREN:
            return self._parse_parenthesized()

        prefix = self._prefix_spec(token)
        if prefix is not None:
            self._advance()
            if self._current.kind is TokenKind.EOF:
                raise ParseError(
                    f"se esperaba un operando después de {token.text!r}",
                    self._current.start,
                )
            operand = self._parse_expression(prefix.precedence)
            return UnaryOp(token.text, operand, token.start)

        if token.kind is TokenKind.RPAREN:
            raise ParseError("paréntesis de cierre inesperado", token.start)
        if token.kind is TokenKind.COMMA:
            raise ParseError("coma fuera de una llamada", token.start)
        if token.kind is TokenKind.EOF:
            raise ParseError(
                "se esperaba un operando antes del final de la expresión",
                token.start,
            )
        raise ParseError(f"se esperaba un operando antes de {token.text!r}", token.start)

    def _parse_parenthesized(self) -> Node:
        """Parsea un paréntesis con su expresión y su cierre obligatorio."""
        open_token = self._advance()
        if self._current.kind is TokenKind.EOF:
            raise ParseError("paréntesis sin cerrar", open_token.start)

        node = self._parse_expression(0)

        if self._current.kind is TokenKind.RPAREN:
            self._advance()
            return node
        if self._current.kind is TokenKind.EOF:
            raise ParseError("paréntesis sin cerrar", open_token.start)
        raise ParseError(
            "se esperaba ')' para cerrar el paréntesis",
            self._current.start,
        )

    def _parse_call(self, name_token: Token) -> Node:
        """Parsea los argumentos de una llamada y valida su aridad."""
        open_token = self._advance()
        self._enter()
        try:
            args = self._parse_arguments(open_token)
            self._validate_arity(name_token, len(args))
            return Call(name_token.text, tuple(args), name_token.start)
        finally:
            self._depth -= 1

    def _parse_arguments(self, open_token: Token) -> list[Node]:
        """Parsea la lista de argumentos separados por coma."""
        args: list[Node] = []

        if self._current.kind is TokenKind.RPAREN:
            self._advance()
            return args
        if self._current.kind is TokenKind.EOF:
            raise ParseError("paréntesis sin cerrar", open_token.start)

        while True:
            if self._current.kind in (TokenKind.COMMA, TokenKind.RPAREN):
                raise ParseError("argumento faltante en la llamada", self._current.start)
            if self._current.kind is TokenKind.EOF:
                raise ParseError("paréntesis sin cerrar", open_token.start)

            args.append(self._parse_expression(0))

            if self._current.kind is TokenKind.COMMA:
                self._advance()
                continue
            if self._current.kind is TokenKind.RPAREN:
                self._advance()
                return args
            if self._current.kind is TokenKind.EOF:
                raise ParseError("paréntesis sin cerrar", open_token.start)
            raise ParseError(
                "se esperaba ',' o ')' en la llamada",
                self._current.start,
            )

    def _validate_arity(self, name_token: Token, count: int) -> None:
        """Comprueba la aridad contra el registro si la función existe.

        Una función desconocida se representa como ``Call`` sin validar: el
        evaluador es quien decide cómo reportar el nombre ausente.
        """
        spec = self._registry.named().get(name_token.text.upper())
        if spec is None:
            return

        if spec.arity is None:
            if count < 1:
                raise ParseError(
                    f"la función {name_token.text!r} espera al menos 1 argumento",
                    name_token.start,
                )
            return

        if count != spec.arity:
            raise ParseError(
                f"la función {name_token.text!r} espera {spec.arity} argumento(s) "
                f"y recibió {count}",
                name_token.start,
            )

    def _prefix_spec(self, token: Token) -> OperatorSpec | None:
        """Devuelve la definición del operador prefijo, si está registrado."""
        if token.kind is not TokenKind.OPERATOR:
            return None
        try:
            return self._registry.get(token.text, kind=OperatorKind.SYMBOLIC_PREFIX)
        except RegistryError:
            return None

    def _infix_spec(self, token: Token) -> OperatorSpec | None:
        """Devuelve la definición del operador infijo, si está registrado."""
        if token.kind is not TokenKind.OPERATOR:
            return None
        try:
            return self._registry.get(token.text, kind=OperatorKind.SYMBOLIC_INFIX)
        except RegistryError:
            return None

    @staticmethod
    def _unexpected(token: Token) -> ParseError:
        """Crea el error de un token que no puede continuar la expresión."""
        if token.kind is TokenKind.COMMA:
            return ParseError("coma fuera de una llamada", token.start)
        return ParseError(
            f"token inesperado {token.text!r} después de la expresión",
            token.start,
        )
