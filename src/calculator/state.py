"""Estado de sesión: historial, ANS y memoria acumulativa."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """Operación registrada en el historial de la sesión."""

    index: int
    expression: str
    result: Decimal
    precision: int
    rounding: str


@dataclass(slots=True)
class SessionState:
    """Estado mutable de una sesión de cálculo, sin persistencia."""

    history: list[HistoryEntry] = field(default_factory=list)
    ans: Decimal | None = None
    memory: Decimal = Decimal(0)

    def record(self, expression: str, result: Decimal, precision: int, rounding: str) -> None:
        """Registra una evaluación correcta y actualiza ANS."""
        index = self.history[-1].index + 1 if self.history else 1
        entry = HistoryEntry(
            index=index,
            expression=expression,
            result=result,
            precision=precision,
            rounding=rounding,
        )
        self.history.append(entry)
        self.ans = result

    def undo(self) -> HistoryEntry | None:
        """Elimina la última entrada y restaura ANS; no modifica la memoria."""
        if not self.history:
            return None

        removed = self.history.pop()
        self.ans = self.history[-1].result if self.history else None
        return removed

    def repeat_expression(self) -> str | None:
        """Devuelve la expresión de la última entrada sin evaluarla."""
        if not self.history:
            return None

        return self.history[-1].expression

    def memory_add(self, value: Decimal) -> None:
        """Suma un valor a la memoria acumulativa."""
        self.memory += value

    def memory_subtract(self, value: Decimal) -> None:
        """Resta un valor de la memoria acumulativa."""
        self.memory -= value

    def history_view(self) -> tuple[HistoryEntry, ...]:
        """Devuelve una copia inmutable del historial para su presentación."""
        return tuple(self.history)
