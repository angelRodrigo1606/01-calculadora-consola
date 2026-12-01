"""Evaluador del AST: aritmética decimal y traducción de errores.

Recorre el árbol que produce el parser y devuelve un ``Decimal``. No conoce
texto, no imprime resultados y no decide códigos de salida: solo traduce las
excepciones de ``decimal`` a errores propios y completa con la posición del
nodo los errores que los operadores lanzan sin posición.
"""

from __future__ import annotations

import decimal
from collections.abc import Sequence
from decimal import Decimal

from calculator.ast_nodes import BinaryOp, Call, Constant, Node, Number, UnaryOp
from calculator.errors import (
    CalcError,
    DivisionByZeroError,
    DomainError,
    EvalError,
    NumericOverflowError,
    UndefinedConstantError,
)
from calculator.numeric import ensure_finite
from calculator.registry import OperatorKind, OperatorRegistry, OperatorSpec
from calculator.state import SessionState


def evaluate(
    node: Node,
    registry: OperatorRegistry,
    state: SessionState,
    context: decimal.Context,
) -> Decimal:
    """Evalúa un AST con el contexto decimal indicado.

    El contexto se aplica con ``decimal.localcontext`` para no mutar el
    contexto global del proceso. La evaluación es de abajo hacia arriba y de
    izquierda a derecha; cualquier error de operador se completa con la
    posición del nodo que lo origina.

    Args:
        node: raíz del AST que se quiere evaluar.
        registry: registro con operadores, funciones y sus aridades.
        state: estado de sesión del que se resuelven ``ANS`` y ``MEM``.
        context: contexto decimal configurado por la CLI.

    Returns:
        Resultado exacto o redondeado según ``context``.

    Raises:
        CalcError: si el AST referencia algo indefinido o una operación falla.
    """
    with decimal.localcontext(context):
        return _evaluate_node(node, registry, state)


def _evaluate_node(node: Node, registry: OperatorRegistry, state: SessionState) -> Decimal:
    """Despacha el nodo al evaluador de su tipo."""
    match node:
        case Number():
            return node.value
        case UnaryOp():
            return _evaluate_unary(node, registry, state)
        case BinaryOp():
            return _evaluate_binary(node, registry, state)
        case Call():
            return _evaluate_call(node, registry, state)
        case Constant():
            return _evaluate_constant(node, state)

    raise TypeError(f"nodo de AST no soportado: {type(node).__name__}")


def _evaluate_unary(node: UnaryOp, registry: OperatorRegistry, state: SessionState) -> Decimal:
    """Evalúa un operador prefijo registrado sobre su único operando."""
    spec = registry.get(node.operator, kind=OperatorKind.SYMBOLIC_PREFIX)
    operand = _evaluate_node(node.operand, registry, state)
    result = _invoke(spec, (operand,), node.position)
    return ensure_finite(result, node.position)


def _evaluate_binary(node: BinaryOp, registry: OperatorRegistry, state: SessionState) -> Decimal:
    """Evalúa un operador infijo de izquierda a derecha, sin cortocircuitos."""
    spec = registry.get(node.operator, kind=OperatorKind.SYMBOLIC_INFIX)
    left = _evaluate_node(node.left, registry, state)
    right = _evaluate_node(node.right, registry, state)
    result = _invoke(spec, (left, right), node.position)
    return ensure_finite(result, node.position)


def _evaluate_call(node: Call, registry: OperatorRegistry, state: SessionState) -> Decimal:
    """Evalúa una llamada a función registrada y revisa su aridad.

    El parser ya valida la aridad; el evaluador la vuelve a comprobar como
    defensa en profundidad ante un AST construido por otra vía.
    """
    spec = registry.named().get(node.name.upper())
    if spec is None:
        raise UndefinedConstantError(f"función desconocida: {node.name!r}", node.position)

    arguments = tuple(_evaluate_node(argument, registry, state) for argument in node.args)
    _validate_arity(node, spec, len(arguments))
    result = _invoke(spec, arguments, node.position)
    return ensure_finite(result, node.position)


def _evaluate_constant(node: Constant, state: SessionState) -> Decimal:
    """Resuelve ``ANS`` y ``MEM``; cualquier otro nombre está indefinido."""
    name = node.name.upper()

    if name == "ANS":
        if state.ans is None:
            raise UndefinedConstantError("ANS no está definido", node.position)
        return state.ans
    if name == "MEM":
        return state.memory

    raise UndefinedConstantError(f"constante desconocida: {node.name!r}", node.position)


def _validate_arity(node: Call, spec: OperatorSpec, count: int) -> None:
    """Comprueba de nuevo la aridad de una función antes de invocarla."""
    if spec.arity is None:
        if count < 1:
            raise EvalError(
                f"la función {node.name!r} espera al menos 1 argumento",
                node.position,
            )
        return

    if count != spec.arity:
        raise EvalError(
            f"la función {node.name!r} espera {spec.arity} argumento(s) y recibió {count}",
            node.position,
        )


def _invoke(spec: OperatorSpec, operands: Sequence[Decimal], position: int) -> Decimal:
    """Invoca la función del operador y traduce las excepciones de ``decimal``.

    Un ``CalcError`` conserva su tipo y su mensaje; solo se completa la
    posición cuando el operador o un helper la dejaron vacía. ``decimal.Inexact``
    no se captura: el redondeo normal no es un error.
    """
    try:
        return spec.evaluate(operands)
    except CalcError as error:
        positioned = error.with_position(position)
        if positioned is error:
            raise
        raise positioned from error
    except decimal.DivisionByZero as error:
        raise DivisionByZeroError("división entre cero", position) from error
    except decimal.Overflow as error:
        raise NumericOverflowError("desbordamiento decimal", position) from error
    except decimal.InvalidOperation as error:
        raise DomainError("operación no válida para los operandos", position) from error
