"""Núcleo numérico: contexto decimal, redondeo, finitud y formato de resultados."""

from __future__ import annotations

from decimal import (
    ROUND_05UP,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_DOWN,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    ROUND_UP,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
)

from calculator.errors import DomainError, NumericOverflowError, UsageError

MIN_PRECISION = 1
MAX_PRECISION = 1000
EMAX = 999_999
EMIN = -999_999
SCIENTIFIC_THRESHOLD = 100


class _CaseInsensitiveModes(dict[str, str]):
    """Mapa de modos de redondeo que ignora mayúsculas y minúsculas en la clave."""

    def __getitem__(self, key: str) -> str:
        return super().__getitem__(key.upper())

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        return super().__contains__(key.upper())

    def get(self, key: str, default: str | None = None) -> str | None:
        if not isinstance(key, str):
            return default
        return super().get(key.upper(), default)


ROUNDING_MODES: dict[str, str] = _CaseInsensitiveModes(
    {
        "HALF_UP": ROUND_HALF_UP,
        "HALF_EVEN": ROUND_HALF_EVEN,
        "HALF_DOWN": ROUND_HALF_DOWN,
        "UP": ROUND_UP,
        "DOWN": ROUND_DOWN,
        "CEILING": ROUND_CEILING,
        "FLOOR": ROUND_FLOOR,
        "05UP": ROUND_05UP,
    }
)


def validate_precision(precision: int) -> int:
    """Valida la precisión (1–1000) y la devuelve tal cual.

    Un valor no entero o fuera del rango admitido es un error de uso: la
    configuración la aporta la CLI, no una expresión del usuario.
    """
    if isinstance(precision, bool) or not isinstance(precision, int):
        raise UsageError(f"la precisión debe ser un entero: {precision!r}")
    if not MIN_PRECISION <= precision <= MAX_PRECISION:
        raise UsageError(
            f"la precisión debe estar entre {MIN_PRECISION} y {MAX_PRECISION}: {precision}"
        )
    return precision


def validate_rounding(rounding: str) -> str:
    """Valida el modo de redondeo y devuelve su nombre canónico en mayúsculas.

    La búsqueda no distingue mayúsculas de minúsculas. Un nombre desconocido es
    un error de uso que enumera los modos admitidos.
    """
    if not isinstance(rounding, str):
        raise UsageError(f"el modo de redondeo debe ser texto: {rounding!r}")

    mode = rounding.upper()
    if mode not in ROUNDING_MODES:
        available = ", ".join(ROUNDING_MODES)
        raise UsageError(
            f"modo de redondeo desconocido: {rounding!r}; valores admitidos: {available}"
        )
    return mode


def build_context(precision: int, rounding: str) -> Context:
    """Construye el contexto decimal local con la configuración indicada.

    El contexto no se aplica al hilo actual: el evaluador lo envuelve en
    ``decimal.localcontext`` para no mutar el contexto global del proceso.
    Los traps convierten la división por cero, la operación inválida y el
    desbordamiento en excepciones que el evaluador traduce a errores propios.
    """
    digits = validate_precision(precision)
    mode = validate_rounding(rounding)
    return Context(
        prec=digits,
        rounding=ROUNDING_MODES[mode],
        Emax=EMAX,
        Emin=EMIN,
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )


def ensure_finite(value: Decimal, position: int | None) -> Decimal:
    """Comprueba que el resultado sea finito y lo devuelve sin cambios.

    ``NaN`` no representa un número real y se convierte en ``DomainError``;
    ``Infinity`` excede el rango representable y se convierte en
    ``NumericOverflowError``. La posición recibida se conserva en el error.
    """
    if value.is_nan():
        raise DomainError("el resultado no es un número real", position)
    if value.is_infinite():
        raise NumericOverflowError("el resultado excede el rango representable", position)
    return value


def format_result(value: Decimal) -> str:
    """Formatea un resultado decimal para mostrarlo al usuario.

    Usa notación plana sin ceros finales ni punto sobrante, normaliza el cero
    (incluido ``-0``) y solo recurre a la notación científica cuando la
    representación plana supera ``SCIENTIFIC_THRESHOLD`` caracteres.
    """
    if value.is_zero():
        return "0"

    flat = format(value, "f")
    if "." in flat:
        flat = flat.rstrip("0").rstrip(".")
    if len(flat) > SCIENTIFIC_THRESHOLD:
        return format(value, "E")
    return flat
