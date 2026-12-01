# Diseño técnico

## 1. Resumen

La calculadora se implementa como un pipeline de capas independientes: **entrada → tokenizador → parser → AST → evaluador → estado → presentación**. Cada capa depende solo de las anteriores y ninguna conoce detalles de la CLI salvo la capa de presentación. El evaluador no interpreta texto: solo recorre un AST tipado y consulta un **registro de operadores**. Esto permite añadir operaciones sin tocar tokenizador, parser ni evaluador.

Decisiones clave:

- Parser descendente recursivo con escalado de precedencia (precedence climbing).
- AST explícito en lugar de evaluación durante el parseo.
- `decimal.Decimal` con contexto local por evaluación.
- Registro de operadores como única fuente de verdad de símbolos, aridad, precedencia y evaluación.
- Errores tipados con posición, causa y código de salida estable.
- Estado de sesión en memoria (historial, `ANS`, memoria `M`), sin persistencia.

## 2. Arquitectura por capas

```
┌──────────┐   ┌────────────┐   ┌────────┐   ┌─────┐   ┌───────────┐   ┌────────┐
│  stdin   │──▶│ tokenizer  │──▶│ parser │──▶│ AST │──▶│ evaluator │──▶│ state  │
│ / argv   │   └────────────┘   └────────┘   └─────┘   └───────────┘   └────────┘
└──────────┘         │               │                       │               │
                     ▼               ▼                       ▼               ▼
                LexError         ParseError              EvalError      HistoryEntry
                     └───────────────┴───────────────────────┴───────────────┘
                                            │
                                      ┌─────▼─────┐
                                      │    cli    │  formato, prompts, exit codes
                                      └───────────┘
```

Reglas de dependencia:

- `errors.py` no importa nada del proyecto.
- `tokens.py` y `ast_nodes.py` solo dependen de `errors.py`.
- `tokenizer.py` depende de `tokens.py` y del registro (símbolos).
- `parser.py` depende de `tokens.py`, `ast_nodes.py` y del registro (precedencia/aridad).
- `evaluator.py` depende de `ast_nodes.py`, `registry.py` y `numeric.py`.
- `state.py` no conoce el parser; recibe expresiones y resultados ya resueltos.
- `cli.py` es el único que conoce `sys.argv`, `stdin`, `stdout`, `stderr` y códigos de salida.

Ninguna capa inferior importa `cli.py`.

## 3. Estructura del proyecto

```
pyproject.toml
src/calculator/
    __init__.py
    __main__.py          # python -m calculator
    errors.py            # jerarquía de errores y códigos
    tokens.py            # TokenKind, Token
    tokenizer.py         # análisis léxico
    ast_nodes.py         # Number, UnaryOp, BinaryOp, Call, Constant
    registry.py          # OperatorSpec, OperatorRegistry
    operators.py         # registro de operadores integrados y semántica aritmética
    parser.py            # descenso recursivo → AST
    numeric.py           # contexto decimal, redondeo y formato
    evaluator.py         # recorrido del AST
    state.py             # SessionState, HistoryEntry
    cli.py               # argparse, modos interactivo/no interactivo
tests/
    test_tokenizer.py
    test_parser.py
    test_evaluator.py
    test_numeric.py
    test_registry.py
    test_state.py
    test_cli.py
```

Se usa el layout `src/` para que las pruebas importen el paquete instalado y no archivos sueltos del directorio de trabajo. `pyproject.toml` define el paquete, el entry point `calc = calculator.cli:main` y la configuración de Ruff/pytest.

## 4. Modelo de tokens

```python
class TokenKind(StrEnum):
    NUMBER = "NUMBER"
    OPERATOR = "OPERATOR"   # símbolo registrado, p. ej. "+", "//"
    IDENT = "IDENT"         # nombre registrado, p. ej. "max", "ANS"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COMMA = "COMMA"
    COMMAND = "COMMAND"     # solo si la línea empieza por ":"
    EOF = "EOF"

@dataclass(frozen=True, slots=True)
class Token:
    kind: TokenKind
    text: str
    start: int              # offset 0-based en la línea
    value: Decimal | None = None
```

Reglas léxicas:

- Se ignoran espacios y tabulaciones; las expresiones son de una sola línea.
- Número: `\d+(\.\d*)?|\.\d+`. Un segundo punto (`1.2.3`) es error léxico en su posición. No se admite notación científica ni separadores de miles.
- Identificador: `[A-Za-z_][A-Za-z0-9_]*`. Se normaliza a mayúsculas para constantes y nombres de funciones (búsqueda sin distinguir mayúsculas).
- Operadores simbólicos: se toman del registro y se prueban en orden de longitud descendente, para que `//` gane a `/`. Añadir un símbolo nuevo no requiere editar el tokenizador.
- Comando: si el primer carácter no blanco es `:`, se emite un único token `COMMAND` con el nombre (sin argumentos). El resto de la línea lo procesa la CLI.
- Cualquier carácter no reconocido produce `LexError` con posición y carácter.

Los offsets son 0-based internamente; todos los mensajes al usuario usan columna 1-based.

## 5. Gramática, precedencia y asociatividad

```
expression := term (("+" | "-") term)* ;
term       := factor (("*" | "/" | "%") factor)* ;
factor     := ("+" | "-") factor | power ;
power      := primary ("^" factor)? ;
primary    := NUMBER
            | IDENT "(" arguments? ")"
            | IDENT
            | "(" expression ")" ;
arguments  := expression ("," expression)* ;
```

| Nivel | Operadores | Asociatividad | Origen |
|---|---|---|---|
| 1 (mayor) | llamada a función, paréntesis | — | parser |
| 2 | `^` | derecha | registro |
| 3 | unario `+` / `-` (prefijo) | derecha | registro |
| 4 | `*`, `/`, `%` | izquierda | registro |
| 5 (menor) | `+`, `-` | izquierda | registro |

Consecuencias esperadas, alineadas con Python:

- `2^3^2 = 512` (potencia a la derecha).
- `-2^2 = -4` y `(-2)^2 = 4` (la potencia liga más que el unario).
- `2^-2 = 0.25` (el exponente admite un factor con signo).
- `--3 = 3` (unarios encadenados).
- `-7 % 3 = 2` y `7 % -3 = -2` (signo del divisor, RF-09).

El parser lleva un contador de profundidad (paréntesis, llamadas y unarios encadenados) y aborta con `InputLimitError` (código 5) si supera `--max-depth`.

## 6. Elección del parser

| Criterio | Descendente recursivo | Shunting-yard |
|---|---|---|
| Correspondencia con la gramática | Directa, una función por producción | Tablas de precedencia separadas de la gramática |
| Mensajes con posición y causa | Naturales: se sabe qué se esperaba y dónde | Requiere reconstruir contexto al vaciar la pila |
| Unarios y potencia a la derecha | Sencillo con `factor`/`power` | Necesita marcas de aridad y reglas especiales |
| Funciones con nombre y comas | Producción `primary` explícita | Hay que tratar la coma y la aridad aparte |
| Extensibilidad por registro | Precedencia y aridad se consultan al vuelo | Igual, pero la pila oculta la estructura |
| Complejidad | O(n) en tiempo | O(n) en tiempo |
| Depuración y pruebas | AST directo, fácil de inspeccionar | Salida en notación postfija, menos legible |

**Decisión: descenso recursivo con escalado de precedencia.** La gramática es pequeña y el requisito principal es informar errores precisos; el descenso recursivo da eso casi gratis. Shunting-yard sería correcto y algo más compacto, pero complica unarios, funciones y mensajes. La profundidad de recursión está acotada, así que no hay riesgo de desbordar la pila.

## 7. AST y evaluador

```python
@dataclass(frozen=True, slots=True)
class Number:     value: Decimal; position: int
class UnaryOp:    operator: str; operand: Node; position: int
class BinaryOp:   operator: str; left: Node; right: Node; position: int
class Call:       name: str; args: tuple[Node, ...]; position: int
class Constant:   name: str; position: int
```

El evaluador es un `match` sobre el nodo que devuelve `Decimal`:

1. `Number` → el valor exacto del literal.
2. `BinaryOp`/`UnaryOp` → busca `OperatorSpec` en el registro y llama a `spec.evaluate(operands)` dentro del contexto decimal.
3. `Call` → busca la función registrada, evalúa los argumentos y valida la aridad.
4. `Constant` → resuelve `ANS` y `MEM` desde el estado; si no están definidos, `UndefinedConstantError`. Un identificador desconocido que no es función ni constante también se reporta como `UndefinedConstantError` (código 4), no como error de sintaxis: `hola` produce ese error, mientras que `hola mundo` produce `ParseError` en la columna de `mundo`.

La posición del operador/nombre se propaga al error para señalar la causa exacta. Las funciones de operador, incluidas `decimal_modulo` y `guarded_power`, no conocen el token: si lanzan un `CalcError` lo hacen con `position=None`; el evaluador lo captura y llama a `exc.with_position(node.position)` antes de relanzarlo. Las excepciones de `decimal` se traducen en el mismo punto. Así ningún error aritmético queda sin columna y las capas inferiores no necesitan conocer posiciones. La evaluación es de abajo hacia arriba y de izquierda a derecha, sin cortocircuitos (no hay operadores lógicos).

## 8. Registro de operadores

```python
class Associativity(StrEnum):
    LEFT = "left"
    RIGHT = "right"
    NONE = "none"

@dataclass(frozen=True, slots=True)
class OperatorSpec:
    symbol: str
    arity: int | None          # None = variádica (mínimo 1)
    precedence: int
    associativity: Associativity
    evaluate: Callable[[Sequence[Decimal]], Decimal]
    kind: OperatorKind         # SYMBOLIC_INFIX, SYMBOLIC_PREFIX, NAMED

class OperatorRegistry:
    def get(self, symbol: str, kind: OperatorKind | None = None) -> OperatorSpec: ...
```

`OperatorRegistry.register(spec)` valida y rechaza:

- símbolo duplicado en el mismo `kind` (sin distinguir mayúsculas en nombres);
- símbolo vacío o con caracteres no permitidos;
- precedencia no entera o fuera de rango;
- aridad menor que 1 (salvo `None`);
- asociatividad `NONE` en operadores binarios.

Un mismo símbolo puede registrarse como infijo y como prefijo (`+` y `-` lo hacen). Por eso el almacén interno indexa los simbólicos por `(symbol, kind)` y `get` acepta un `kind` opcional: sin él devuelve el infijo si existe; con `kind=SYMBOLIC_PREFIX` devuelve el prefijo. Los nombres de funciones se resuelven sin distinguir mayúsculas.

El registro es inmutable una vez construido el intérprete: se crea una instancia por ejecución y se registran los integrados en `operators.py`. Para añadir `//` o `max`, basta llamar a `register()` antes de construir el parser; ni tokenizador ni parser ni evaluador cambian (RF-29, RNF-20).

Integrados en v1:

- Infijos: `+`, `-`, `*`, `/`, `%`, `^`.
- Prefijos: `+`, `-`.
- Funciones: `abs(x)`, `max(a, b, ...)`, `min(a, b, ...)`.
- Constantes: `ANS`, `MEM` (resueltas por el evaluador, no por el registro).

## 9. Modelo numérico y redondeo

Toda la aritmética usa `decimal.Decimal` dentro de `decimal.localcontext()` con:

```python
Context(prec=precision, rounding=rounding, Emax=999999, Emin=-999999,
        traps=[InvalidOperation, DivisionByZero, Overflow])
```

- `--precision` por defecto **28**, rango 1–1000.
- `--rounding` por defecto **HALF_UP**; admite `HALF_UP`, `HALF_EVEN`, `HALF_DOWN`, `UP`, `DOWN`, `CEILING`, `FLOOR`, `05UP` (sin distinguir mayúsculas).
- Los literales se construyen con `Decimal(text)`, que es exacto.
- El contexto es local: no se muta el contexto global del proceso (RNF-04).

Política de exactitud:

- Suma, resta y multiplicación de decimales finitos son exactas mientras el resultado quepa en `prec`; si no, se redondea según la política configurada.
- La división y las potencias no enteras pueden no ser finitas (`1/3`); se calculan con la precisión configurada y se redondean con la política elegida. "Exacto" significa sin artefactos binarios, no que todo cociente sea finito.
- Módulo con signo del divisor: se calcula el resto exacto sobre los coeficientes enteros de ambos operandos, sin depender de la precisión del contexto. Python 3.11 no expone `Decimal.remainder` como método de instancia, y `Context.remainder` puede fallar con operandos grandes y baja precisión; el cálculo por coeficientes evita ambos problemas. El resto entero de Python ya sigue el signo del divisor, de modo que `-7 % 3 = 2` y `7 % -3 = -2`. Un divisor cero produce `DivisionByZeroError`.
- Potencia: exponente entero → resultado exacto si cabe; `0^0 = 1`, igual que Python y `Decimal`, sin error; base negativa con exponente no entero → `DomainError`; `0` elevado a negativo → `DivisionByZeroError`; exponentes con valor absoluto mayor que `MAX_POWER_EXPONENT` (10 000) → `NumericOverflowError` para evitar cálculos desmedidos.
- `decimal_modulo` y `guarded_power` viven en `operators.py` porque son semántica de los operadores `%` y `^`, no utilidades de formato. No reciben la posición del token: lanzan `DivisionByZeroError`, `DomainError` o `NumericOverflowError` con `position=None`. El evaluador completa la posición con `with_position` al invocarlos. `ensure_finite` sí recibe la posición porque lo llama directamente el evaluador.
- Tras cada operación se comprueba `result.is_finite()`; `NaN` o `Infinity` se convierten en error, nunca se imprimen.

Formato de salida (`numeric.format_result`):

- Notación decimal plana (`format(value, "f")`), sin ceros finales ni punto sobrante: `0.30 → 0.3`, `5.00 → 5`.
- `-0` se normaliza a `0`.
- Solo si la representación plana supera 100 caracteres se usa notación científica (`format(value, "E")`), como permite RF-11.
- No se aplica `quantize` al resultado: la precisión ya la fija el contexto; `quantize` alteraría valores exactos.

## 10. Errores y códigos de salida

```python
class CalcError(Exception):
    message: str
    position: int | None
    code: int
    kind: str

    def with_position(self, position: int) -> CalcError: ...

class LexError(CalcError): ...
class ParseError(CalcError): ...
class EvalError(CalcError): ...
class DivisionByZeroError(EvalError): ...
class NumericOverflowError(EvalError): ...
class DomainError(EvalError): ...
class UndefinedConstantError(EvalError): ...
class RegistryError(CalcError): ...
class UsageError(CalcError): ...
class InputLimitError(CalcError): ...   # longitud o profundidad excedidas, código 5
```

Cada error lleva un `kind` legible (`sintaxis`, `aritmético`, `uso`, `extensión`) y una posición. `with_position` devuelve `self` si el error ya tiene posición y, si no, una copia del mismo tipo con la posición indicada; el evaluador lo usa para completar los errores de operadores y helpers sin perder su tipo ni su mensaje. La CLI imprime:

```
error de sintaxis (columna 5): se esperaba un operando después de '*'
  1 + *
      ^
```

Códigos de salida del modo no interactivo (contrato estable, RNF-19):

| Código | Significado |
|---|---|
| 0 | éxito |
| 1 | error interno inesperado (nunca por entrada del usuario) |
| 2 | error de uso: flags inválidos, falta de expresión, comando en modo no interactivo |
| 3 | error léxico o de sintaxis: token inválido, paréntesis desbalanceado, expresión incompleta |
| 4 | error aritmético: división/módulo entre cero, desbordamiento, dominio, `ANS`/`MEM` indefinidos |
| 5 | error de entrada: límite de longitud/profundidad excedido, fallo de lectura o codificación |
| 6 | error de extensión: registro inválido o función no registrada al construir el intérprete |

`argparse` ya usa 2 para errores de uso, lo que mantiene la coherencia. Frente a RF-26, el código 2 cubre la categoría de «uso» (flags y argumentos) y el 5 desglosa la de «entrada» (límites y fallos de lectura), de modo que cada categoría del requisito tiene código propio. En modo interactivo los errores no terminan el proceso: se escriben en `stderr`, se conserva el estado y se vuelve al prompt (RF-16).

## 11. Estado, historial y memoria

```python
@dataclass(frozen=True, slots=True)
class HistoryEntry:
    index: int
    expression: str
    result: Decimal
    precision: int
    rounding: str

@dataclass(slots=True)
class SessionState:
    history: list[HistoryEntry] = field(default_factory=list)
    ans: Decimal | None = None
    memory: Decimal = Decimal(0)
```

Operaciones:

- `record(expression, result)` añade una entrada con índice consecutivo y actualiza `ans`.
- `undo()` elimina la última entrada y restaura `ans` al resultado de la entrada anterior, o a `None` si no queda ninguna. No revierte operaciones de memoria.
- `repeat()` devuelve la expresión de la última entrada; la CLI la vuelve a evaluar y registra una entrada nueva (no reutiliza el resultado).
- Con el historial vacío, `:undo` y `:repeat` producen `UsageError` con un mensaje claro (por ejemplo, «no hay operaciones en el historial»); el error se muestra en `stderr` sin perder el estado (RF-16).
- `memory_add(value)` / `memory_subtract(value)` modifican `memory`; no generan entradas de historial.
- `ANS` referencia `ans`; `MEM` referencia `memory`. Si `ans` es `None`, usar `ANS` produce `UndefinedConstantError`.

Todo vive en RAM: cerrar el proceso descarta historial y memoria (RF-23, RNF-18). No hay archivos de configuración ni de historial.

## 12. Interfaz de línea de comandos

```
calc [EXPRESIÓN] [opciones]

Opciones:
  -p, --precision N        dígitos de precisión (1-1000, por defecto 28)
  -r, --rounding MODO      HALF_UP, HALF_EVEN, HALF_DOWN, UP, DOWN,
                           CEILING, FLOOR, 05UP (por defecto HALF_UP)
      --max-length N       longitud máxima de la entrada (por defecto 1000)
      --max-depth N        profundidad máxima de anidamiento (por defecto 100)
  -h, --help               ayuda
```

Comportamiento:

- Con `EXPRESIÓN` → modo no interactivo: imprime solo el resultado en `stdout`, errores en `stderr`, y termina con el código correspondiente.
- Sin expresión → modo interactivo (RF-24). Si `stdin` no es un TTY también se acepta, leyendo línea a línea, para permitir tuberías y pruebas. Tras cada resultado se vuelve al prompt: continuar es el comportamiento por defecto y no se pregunta explícitamente tras cada operación; el usuario decide cuándo salir.
- `--help` termina con 0.

Comandos interactivos (solo en modo interactivo; empiezan por `:` para no colisionar con la aritmética):

| Comando | Efecto |
|---|---|
| `:help` | muestra operadores, comandos y flags |
| `:history` | lista índice, expresión y resultado |
| `:repeat` | reevalúa la última expresión y la registra de nuevo |
| `:undo` | deshace la última entrada y restaura `ANS` |
| `:ans` | muestra `ANS` o indica que no está definido |
| `:mem` | muestra la memoria `M` |
| `:m+ [expr]` | suma a `M` el valor de `expr`; sin argumento usa `ANS` |
| `:m- [expr]` | resta de `M` el valor de `expr`; sin argumento usa `ANS` |
| `:quit`, `:exit`, `:q` | sale con código 0 |

`Ctrl-C` cancela la línea actual y vuelve al prompt; `Ctrl-D` (EOF) sale con 0. Los comandos con argumento (`:m+ 2*3`) tokenizan y evalúan la expresión con el mismo pipeline, sin registrarla en el historial. `:m+` y `:m-` sin argumento con `ANS` indefinido producen el mismo error que usar `ANS` en una expresión (`UndefinedConstantError`), mostrado sin perder el estado (RF-16). En v1 no hay comando de borrado de memoria: `M` solo cambia con `:m+` y `:m-` y empieza en 0.

En modo no interactivo, un argumento que empiece por `:` produce `UsageError` (código 2): los comandos son exclusivos de la sesión interactiva.

## 13. Límites y rendimiento

- Tokenizado por recorrido único y regex compiladas: O(n).
- Parseo por descenso recursivo: O(n), con profundidad acotada por `--max-depth`.
- Evaluación O(nodos), con operaciones `Decimal` de costo acotado por `prec`.
- `--max-length` se comprueba antes de tokenizar; `--max-depth` durante el parseo.
- Guardas adicionales: `MAX_POWER_EXPONENT = 10_000`, `Emax = 999_999`, y comprobación de finitud tras cada operación.
- Arranque no interactivo objetivo: < 50 ms para expresiones típicas (RNF-08).

## 14. Estrategia de pruebas

Pruebas unitarias con `pytest`, parametrizadas por tabla:

- **Tokenizador**: posiciones, números `.5`/`5.`, operadores de dos caracteres, comando al inicio, carácter inválido con columna exacta, `1.2.3`.
- **Parser**: precedencia y asociatividad (`2+3*4=14`, `2^3^2=512`, `-2^2=-4`, `(-2)^2=4`, `2^-2=0.25`), unarios encadenados, paréntesis anidados, llamadas variádicas, errores de expresión incompleta con posición, paréntesis desbalanceado, profundidad excedida.
- **Evaluador**: `0.1+0.2=0.3`, `0.1*3=0.3`, módulo con signo del divisor (`-7%3=2`, `7%-3=-2`, resto cero sin cambio de signo, operandos grandes), división no finita con precisión y redondeo (`1/3` con `prec=5, HALF_UP → 0.33333`), `1/0`, `1%0`, `0^0=1`, `(-2)^0.5`, `0^-1`, desbordamiento, `ANS`/`MEM`.
- **Numérico**: mapeo de modos de redondeo, formato sin ceros finales, `-0 → 0`, notación científica solo en valores extremos.
- **Registro**: alta de un operador nuevo (`//`) usada de extremo a extremo sin tocar el núcleo, duplicados, aridad inválida, precedencia inválida.
- **Estado**: registrar, consultar, deshacer con restauración de `ANS`, deshacer con historial vacío, repetir, `M+`/`M-`, independencia entre memoria e historial.
- **CLI**: `subprocess` o `capsys` para verificar salida, `stderr`, códigos 0/2/3/4/5/6, modo interactivo simulado con `stdin`, `Ctrl-D`, comandos y `--help`.
- **Generativas propias**: con `random` y semilla fija se generan expresiones válidas y se comparan contra un evaluador de referencia construido con `Decimal` y la misma gramática; no se usa `eval`.

Cobertura mínima objetivo: 90 % de líneas en `tokenizer`, `parser`, `numeric`, `registry`, `evaluator` y `state`.

## 15. Trazabilidad

| Requisitos | Componentes |
|---|---|
| RF-01 a RF-09 | `tokenizer`, `parser`, `registry`, `operators` |
| RF-10, RF-11 | `numeric`, `evaluator`, `cli` |
| RF-12 a RF-16 | `errors`, `cli` |
| RF-17 a RF-23 | `state`, `evaluator` |
| RF-24 a RF-27 | `cli` |
| RF-28 a RF-30 | `registry`, `operators` |
| RNF-01 a RNF-03 | `pyproject.toml`, revisión de código |
| RNF-04 a RNF-07 | `numeric`, `parser`, `cli` |
| RNF-08, RNF-09 | `tokenizer`, `parser` |
| RNF-10 a RNF-12 | `cli`, `numeric` |
| RNF-13 a RNF-16 | estructura de módulos, `tests/` |
| RNF-17 a RNF-19 | `cli`, `state` |
| RNF-20, RNF-21 | `registry` |

## 16. Riesgos y decisiones abiertas

- **División no finita**: se resuelve redondeando a la precisión configurada; queda documentado que "exacto" excluye cocientes infinitos.
- **Potencia no entera**: el resultado depende de `prec` y del modo de redondeo; las pruebas fijan casos con precisión explícita para evitar expectativas frágiles.
- **Formato de números extremos**: el umbral de 100 caracteres para notación científica es una decisión de presentación revisable; no afecta al valor almacenado.
- **Funciones integradas**: `abs`, `min` y `max` cubren el caso de funciones variádicas; `sqrt` u otras quedan como extensión por registro sin cambios en el núcleo.
