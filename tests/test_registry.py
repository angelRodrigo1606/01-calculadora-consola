"""Pruebas del registro de operadores y sus validaciones."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from calculator.errors import ExitCode, RegistryError
from calculator.registry import (
    Associativity,
    OperatorKind,
    OperatorRegistry,
    OperatorSpec,
)


def _identity(values: Sequence[Decimal]) -> Decimal:
    """Función de evaluación mínima para las pruebas del registro."""
    return values[0]


def make_spec(
    symbol: str = "+",
    *,
    arity: int | None = 2,
    precedence: int = 10,
    associativity: Associativity = Associativity.LEFT,
    evaluate: object = _identity,
    kind: OperatorKind = OperatorKind.SYMBOLIC_INFIX,
) -> OperatorSpec:
    """Construye una definición válida salvo en el campo que se quiera probar."""
    return OperatorSpec(
        symbol=symbol,
        arity=arity,
        precedence=precedence,
        associativity=associativity,
        evaluate=evaluate,  # type: ignore[arg-type]
        kind=kind,
    )


def test_enum_values_match_design() -> None:
    """Los enums usan los valores documentados en el diseño técnico."""
    assert Associativity.LEFT == "left"
    assert Associativity.RIGHT == "right"
    assert Associativity.NONE == "none"
    assert OperatorKind.SYMBOLIC_INFIX == "symbolic_infix"
    assert OperatorKind.SYMBOLIC_PREFIX == "symbolic_prefix"
    assert OperatorKind.NAMED == "named"


def test_spec_is_frozen_and_uses_slots() -> None:
    """La definición es inmutable y no expone un diccionario de atributos."""
    spec = make_spec()

    with pytest.raises(FrozenInstanceError):
        spec.symbol = "-"  # type: ignore[misc]
    assert not hasattr(spec, "__dict__")


def test_register_and_get_symbolic_operator() -> None:
    """Un operador simbólico se registra y se recupera con su símbolo exacto."""
    registry = OperatorRegistry()
    spec = make_spec()

    assert registry.register(spec) is None
    assert registry.get("+") is spec
    assert registry.get("+", kind=OperatorKind.SYMBOLIC_INFIX) is spec
    assert registry.symbols() == ["+"]
    assert registry.named() == {}


def test_register_and_get_named_function() -> None:
    """Las funciones con nombre se resuelven sin distinguir mayúsculas."""
    registry = OperatorRegistry()
    spec = make_spec(
        "max",
        arity=None,
        associativity=Associativity.NONE,
        kind=OperatorKind.NAMED,
    )

    registry.register(spec)

    assert registry.get("max") is spec
    assert registry.get("MAX") is spec
    assert registry.get("MaX", kind=OperatorKind.NAMED) is spec
    assert registry.named() == {"MAX": spec}
    assert registry.symbols() == []


def test_named_returns_a_copy() -> None:
    """Modificar el diccionario devuelto no altera el registro."""
    registry = OperatorRegistry()
    spec = make_spec("abs", arity=1, kind=OperatorKind.NAMED)
    registry.register(spec)

    named = registry.named()
    named.clear()

    assert registry.get("ABS") is spec


def test_duplicate_symbolic_operator_is_rejected() -> None:
    """No se admite dos veces el mismo símbolo con el mismo tipo."""
    registry = OperatorRegistry()
    registry.register(make_spec())

    with pytest.raises(RegistryError, match="duplicado"):
        registry.register(make_spec())


def test_duplicate_prefix_operator_is_rejected() -> None:
    """La duplicidad también se controla entre operadores prefijos."""
    registry = OperatorRegistry()
    spec = make_spec(
        arity=1,
        associativity=Associativity.RIGHT,
        kind=OperatorKind.SYMBOLIC_PREFIX,
    )
    registry.register(spec)

    with pytest.raises(RegistryError, match="duplicado"):
        registry.register(spec)


@pytest.mark.parametrize(("first_name", "second_name"), [("max", "max"), ("max", "MAX")])
def test_duplicate_named_function_is_case_insensitive(first_name: str, second_name: str) -> None:
    """Los nombres duplicados se detectan sin distinguir mayúsculas."""
    registry = OperatorRegistry()
    registry.register(make_spec(first_name, arity=1, kind=OperatorKind.NAMED))

    with pytest.raises(RegistryError, match="duplicada"):
        registry.register(make_spec(second_name, arity=1, kind=OperatorKind.NAMED))


def test_same_symbol_can_be_infix_and_prefix() -> None:
    """Un mismo símbolo puede describir un infijo y un prefijo distintos."""
    registry = OperatorRegistry()
    infix = make_spec("+", arity=2, precedence=10)
    prefix = make_spec(
        "+",
        arity=1,
        precedence=30,
        associativity=Associativity.RIGHT,
        kind=OperatorKind.SYMBOLIC_PREFIX,
    )

    registry.register(infix)
    registry.register(prefix)

    assert registry.get("+") is infix
    assert registry.get("+", kind=OperatorKind.SYMBOLIC_INFIX) is infix
    assert registry.get("+", kind=OperatorKind.SYMBOLIC_PREFIX) is prefix
    assert registry.symbols() == ["+"]


@pytest.mark.parametrize(
    ("symbol", "kind", "arity"),
    [
        ("", OperatorKind.SYMBOLIC_INFIX, 2),
        ("a b", OperatorKind.SYMBOLIC_INFIX, 2),
        ("abc", OperatorKind.SYMBOLIC_INFIX, 2),
        ("1abc", OperatorKind.NAMED, 1),
        ("a-b", OperatorKind.NAMED, 1),
        ("max!", OperatorKind.NAMED, 1),
    ],
)
def test_invalid_symbols_are_rejected(symbol: str, kind: OperatorKind, arity: int) -> None:
    """Se rechazan símbolos vacíos, con espacios o incompatibles con su tipo."""
    registry = OperatorRegistry()
    spec = make_spec(
        symbol,
        arity=arity,
        associativity=Associativity.NONE if kind is OperatorKind.NAMED else Associativity.LEFT,
        kind=kind,
    )

    with pytest.raises(RegistryError):
        registry.register(spec)


@pytest.mark.parametrize("precedence", [0, -1, 1.5, "10", True])
def test_invalid_precedence_is_rejected(precedence: object) -> None:
    """La precedencia debe ser un entero positivo y no booleano."""
    registry = OperatorRegistry()
    spec = make_spec(precedence=precedence)  # type: ignore[arg-type]

    with pytest.raises(RegistryError, match="precedencia"):
        registry.register(spec)


@pytest.mark.parametrize("arity", [0, -1, 1.5, True])
def test_invalid_arity_is_rejected(arity: object) -> None:
    """La aridad debe ser un entero positivo o None."""
    registry = OperatorRegistry()
    spec = make_spec(arity=arity)  # type: ignore[arg-type]

    with pytest.raises(RegistryError, match="aridad"):
        registry.register(spec)


def test_symbolic_variadic_arity_is_rejected() -> None:
    """Los operadores simbólicos no pueden ser variádicos."""
    registry = OperatorRegistry()

    with pytest.raises(RegistryError, match="aridad"):
        registry.register(make_spec(arity=None))


def test_symbolic_arity_above_two_is_rejected() -> None:
    """Los operadores simbólicos solo admiten uno o dos operandos."""
    registry = OperatorRegistry()

    with pytest.raises(RegistryError, match="aridad"):
        registry.register(make_spec(arity=3))


@pytest.mark.parametrize(
    ("arity", "kind"),
    [(2, OperatorKind.SYMBOLIC_INFIX), (2, OperatorKind.NAMED)],
)
def test_binary_operator_cannot_have_none_associativity(arity: int, kind: OperatorKind) -> None:
    """Un operador binario no puede declarar asociatividad NONE."""
    registry = OperatorRegistry()
    spec = make_spec(
        "max" if kind is OperatorKind.NAMED else "+",
        arity=arity,
        associativity=Associativity.NONE,
        kind=kind,
    )

    with pytest.raises(RegistryError, match="asociatividad NONE"):
        registry.register(spec)


def test_unary_and_variadic_allow_none_associativity() -> None:
    """La asociatividad NONE es válida para prefijos y funciones variádicas."""
    registry = OperatorRegistry()
    registry.register(
        make_spec(
            "~",
            arity=1,
            associativity=Associativity.NONE,
            kind=OperatorKind.SYMBOLIC_PREFIX,
        )
    )
    registry.register(
        make_spec(
            "max",
            arity=None,
            associativity=Associativity.NONE,
            kind=OperatorKind.NAMED,
        )
    )

    assert registry.get("~") is not None
    assert registry.get("MAX") is not None


def test_invalid_kind_is_rejected() -> None:
    """El tipo de operador debe pertenecer al enum correspondiente."""
    registry = OperatorRegistry()
    spec = make_spec(kind="symbolic_infix")  # type: ignore[arg-type]

    with pytest.raises(RegistryError, match="tipo"):
        registry.register(spec)


def test_invalid_associativity_is_rejected() -> None:
    """La asociatividad debe pertenecer al enum correspondiente."""
    registry = OperatorRegistry()
    spec = make_spec(associativity="left")  # type: ignore[arg-type]

    with pytest.raises(RegistryError, match="asociatividad"):
        registry.register(spec)


def test_non_callable_evaluator_is_rejected() -> None:
    """La función de evaluación debe ser invocable."""
    registry = OperatorRegistry()
    spec = make_spec(evaluate=None)

    with pytest.raises(RegistryError, match="invocable"):
        registry.register(spec)


def test_register_requires_an_operator_spec() -> None:
    """El registro no acepta objetos arbitrarios."""
    registry = OperatorRegistry()

    with pytest.raises(RegistryError, match="OperatorSpec"):
        registry.register("+")  # type: ignore[arg-type]


def test_symbols_are_ordered_by_length_descending() -> None:
    """El tokenizador recibe primero los símbolos más largos."""
    registry = OperatorRegistry()
    registry.register(make_spec("+", precedence=10))
    registry.register(make_spec("/", precedence=20))
    registry.register(make_spec("//", precedence=20))
    registry.register(
        make_spec(
            "~",
            arity=1,
            associativity=Associativity.RIGHT,
            kind=OperatorKind.SYMBOLIC_PREFIX,
        )
    )
    registry.register(make_spec("max", arity=1, kind=OperatorKind.NAMED))

    assert registry.symbols() == ["//", "+", "/", "~"]


def test_get_unknown_operator_raises_clear_error() -> None:
    """Un símbolo ausente produce un error de extensión con contexto."""
    registry = OperatorRegistry()
    registry.register(make_spec())

    with pytest.raises(RegistryError, match="no registrado") as exc_info:
        registry.get("/")
    assert exc_info.value.code == ExitCode.EXTENSION
    assert exc_info.value.position is None


def test_get_unknown_named_function_raises_clear_error() -> None:
    """Una función ausente se informa como función no registrada."""
    registry = OperatorRegistry()

    with pytest.raises(RegistryError, match="no registrada"):
        registry.get("missing", kind=OperatorKind.NAMED)


def test_get_rejects_invalid_kind() -> None:
    """La consulta por tipo también valida el enum."""
    registry = OperatorRegistry()

    with pytest.raises(RegistryError, match="tipo"):
        registry.get("+", kind="prefix")  # type: ignore[arg-type]


def test_get_rejects_non_string_symbol() -> None:
    """La consulta exige un símbolo de tipo cadena."""
    registry = OperatorRegistry()

    with pytest.raises(RegistryError, match="cadena"):
        registry.get(1)  # type: ignore[arg-type]


def test_symbols_are_case_sensitive() -> None:
    """Los símbolos se resuelven de forma exacta, sin normalizar mayúsculas."""
    registry = OperatorRegistry()
    registry.register(make_spec("//"))

    assert registry.get("//").symbol == "//"
    with pytest.raises(RegistryError, match="no registrado"):
        registry.get("/")


def test_identifier_style_named_function_is_valid() -> None:
    """Los nombres admiten guiones bajos y dígitos que no estén al inicio."""
    registry = OperatorRegistry()
    spec = make_spec("_func1", arity=1, kind=OperatorKind.NAMED)

    registry.register(spec)

    assert registry.get("_FUNC1") is spec
