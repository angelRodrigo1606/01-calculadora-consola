# Calculadora por consola

Calculadora de expresiones aritméticas con tokenizador y parser propios, aritmética decimal exacta, historial de sesión y registro extensible de operadores.

## Requisitos

- Python 3.11 o superior.
- [uv](https://docs.astral.sh/uv/) para gestionar el entorno y las dependencias.

## Instalación y uso

```bash
uv sync
uv run calc "0.1 + 0.2"        # 0.3
uv run calc "2^3^2"            # 512
uv run calc "1/3" -p 5         # 0.33333
uv run python -m calculator    # modo interactivo
```

Sin expresión, `calc` abre una sesión interactiva:

```text
calc> 2 + 3 * 4
14
calc> :history
1: 2 + 3 * 4 = 14
calc> :m+ 10
M = 10
calc> :q
```

`Ctrl-D` o `:quit` terminan la sesión. `Ctrl-C` cancela la línea actual.

## Opciones

| Opción | Descripción |
|---|---|
| `-p, --precision N` | Dígitos de precisión, 1–1000 (por defecto 28). |
| `-r, --rounding MODO` | `HALF_UP`, `HALF_EVEN`, `HALF_DOWN`, `UP`, `DOWN`, `CEILING`, `FLOOR`, `05UP` (por defecto `HALF_UP`). |
| `--max-length N` | Longitud máxima de la expresión (por defecto 1000). |
| `--max-depth N` | Profundidad máxima de anidamiento (por defecto 100). |
| `-h, --help` | Ayuda. |

## Operadores y funciones

- Infijos: `+`, `-`, `*`, `/`, `%`, `^` (potencia asociativa a la derecha).
- Prefijos: `+`, `-`.
- Funciones: `abs(x)`, `max(a, b, ...)`, `min(a, b, ...)`.
- Constantes: `ANS` (último resultado) y `MEM` (memoria acumulativa).

El módulo sigue el signo del divisor, como Python: `-7 % 3 = 2` y `7 % -3 = -2`.

## Comandos interactivos

| Comando | Efecto |
|---|---|
| `:help` | Ayuda de operadores, comandos y códigos. |
| `:history` | Lista las operaciones de la sesión. |
| `:repeat` | Reevalúa la última expresión. |
| `:undo` | Deshace la última operación y restaura `ANS`. |
| `:ans` | Muestra `ANS`. |
| `:mem` | Muestra `MEM`. |
| `:m+ [expr]` / `:m- [expr]` | Suma o resta a `MEM` la expresión o `ANS`. |
| `:quit`, `:exit`, `:q` | Sale de la sesión. |

## Códigos de salida

| Código | Significado |
|---|---|
| 0 | Éxito. |
| 1 | Error interno inesperado. |
| 2 | Error de uso (flags, argumentos, comando fuera de modo interactivo). |
| 3 | Error léxico o de sintaxis. |
| 4 | Error aritmético (división entre cero, dominio, desbordamiento). |
| 5 | Error de entrada (límites, lectura). |
| 6 | Error de extensión (registro de operadores). |

## Desarrollo

```bash
uv run pytest
uv run ruff format --check .
uv run ruff check .
```

El diseño, los requerimientos y el plan de implementación están en `docs/` y `features/`.
