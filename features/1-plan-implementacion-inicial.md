# Plan de implementación inicial

## 1. Propósito y alcance

Este documento desglosa la implementación de la calculadora descrita en `docs/diseno-tecnico.md` en tareas ordenadas, verificables y con dependencias explícitas. Cada tarea indica qué se construye, en qué archivos, cómo se valida y qué commit se espera.

- **Alcance:** calculadora de expresiones aritméticas por consola, con tokenizador/parser propios, decimal exacto, historial, memoria, modos interactivo y no interactivo, y registro extensible de operadores.
- **Fuera de alcance:** persistencia de historial o configuración, expresiones multilínea, notación científica de entrada, separadores de miles, variables definidas por el usuario, funciones definidas por el usuario y operadores lógicos. `sqrt` u otras funciones quedan como extensión futura vía registro.
- **Documentos de referencia:** `docs/objetivo.md`, `docs/stack.md`, `docs/requerimientos-funcionales.md`, `docs/requerimientos-no-funcionales.md`, `docs/diseno-tecnico.md` y `AGENTS.md`.
- **Estado:** implementación inicial completada. Todas las tareas T-01 a T-24 están marcadas tras superar sus criterios de validación.

## 2. Convenciones

- Los identificadores `T-XX` son estables y se usan en commits y PRs.
- Cada fase termina con pruebas en verde y un commit Conventional Commits.
- No se avanza a la fase siguiente con deuda de pruebas de la anterior.
- Antes de escribir código debe existir un commit de retorno seguro, según `AGENTS.md`.
- Las desviaciones respecto a `docs/` se resuelven primero en la documentación, no en el código.

## 3. Orden de fases

| Fase | Contenido | Tareas | Depende de |
|---|---|---|---|
| 0 | Andamiaje y herramientas | T-01 a T-03 | — |
| 1 | Errores y tokens | T-04, T-05 | Fase 0 |
| 2 | Registro y operadores | T-06, T-07 | Fase 1 |
| 3 | Tokenizador | T-08 | Fases 1 y 2 |
| 4 | AST y parser | T-09 a T-11 | Fases 1 a 3 |
| 5 | Núcleo numérico y evaluador | T-12 a T-14 | Fases 2 y 4 |
| 6 | Estado, historial y memoria | T-15, T-16 | Fase 1 |
| 7 | CLI no interactiva | T-17, T-18 | Fases 5 y 6 |
| 8 | CLI interactiva | T-19 a T-21 | Fase 7 |
| 9 | Extensibilidad de extremo a extremo | T-22 | Fases 3 a 5 |
| 10 | Calidad, humo y cierre | T-23, T-24 | Todas |

Dependencias resumidas:

```
T-01 → T-02 → T-03
          ├── T-04 → T-05 → T-08
          ├── T-06 → T-07 ──┘
          └── T-09 → T-10 → T-11 → T-12 → T-13 → T-14
                                                   ├── T-17 → T-18
T-15 → T-16 ───────────────────────────────────────┘
                                                   └── T-19 → T-20 → T-21
T-22 (tras T-14)
T-23, T-24 (tras todo)
```

---

## 4. Fase 0 — Andamiaje y herramientas

### [x] T-01 · Inicializar el proyecto con uv

**Descripción.** Inicializar el proyecto con `uv init` y completar solo la configuración que uv no genera. Los archivos que uv crea (`pyproject.toml`, `.python-version`, `README.md`, `src/calculator/__init__.py`, `src/calculator/py.typed`, `uv.lock`) no deben crearse a mano; el contenido de ejemplo de `__init__.py` se ajusta en T-02.

**Detalle.**

- Desde la raíz del repositorio: `uv init --lib --name calculator --vcs none --no-workspace --python 3.11 --description "Calculadora de expresiones aritméticas por consola" .`
- uv genera el layout `src/` con `src/calculator/__init__.py`, `src/calculator/py.typed`, `pyproject.toml`, `.python-version` y `README.md`. No volver a crear esos archivos ni sobrescribirlos con plantillas propias.
- Añadir las herramientas de desarrollo con `uv add --dev pytest ruff`. uv actualiza `pyproject.toml`, crea `uv.lock` y sincroniza `.venv`; no editar esas secciones ni el lock a mano.
- Completar en `pyproject.toml` solo lo que uv no genera:
  - `[project.scripts]` con `calc = "calculator.cli:main"`.
  - `[tool.ruff]` con `line-length = 100`, `target-version = "py311"`, `src = ["src", "tests"]`.
  - `[tool.ruff.lint]` con al menos `E`, `F`, `I`, `UP`, `B`, `SIM`.
  - `[tool.pytest.ini_options]` con `testpaths = ["tests"]` y `addopts = "-q"`.
- Mantener el nombre `calculator` y el backend `uv_build` generados por uv; no sustituirlos por setuptools.
- `.gitignore` ya existe en el repositorio; no recrearlo.

**Archivos.** `pyproject.toml`, `.python-version`, `README.md`, `src/calculator/__init__.py`, `src/calculator/py.typed` y `uv.lock` (generados por uv), más los ajustes de configuración añadidos a `pyproject.toml`.

**Depende de.** Nada.

**Validación.** `uv sync` termina sin errores; `uv run ruff --version` y `uv run pytest --version` funcionan; `uv run python -c "import calculator"` funciona tras T-02.

**Commit sugerido.** `chore: inicializa el proyecto con uv`

---

### [x] T-02 · Completar el esqueleto del paquete

**Descripción.** Completar el paquete que uv ya generó, añadiendo solo los archivos que uv no crea.

**Detalle.**

- `src/calculator/__init__.py` ya existe: sustituir la función de ejemplo `hello()` por `__version__ = "0.1.0"`. No volver a crear el archivo.
- `src/calculator/__main__.py` (uv no lo crea): delegar en `calculator.cli.main` y propagar el código de salida con `raise SystemExit(main())`.
- `src/calculator/cli.py` (uv no lo crea): `main(argv: Sequence[str] | None = None) -> int` que de momento devuelva 0. Se completará en T-17; no debe contener lógica aritmética.
- No tocar `src/calculator/py.typed`, `README.md` ni `.python-version`: son artefactos de uv.
- `tests/` (uv no lo crea): no usar `tests/__init__.py` con pytest; crear `tests/conftest.py` vacío solo si se necesita configuración compartida.
- Verificar que `uv run python -m calculator` arranca y termina con 0.

**Archivos.** `src/calculator/__init__.py` (editar el generado), `src/calculator/__main__.py` y `src/calculator/cli.py`.

**Depende de.** T-01.

**Validación.** `uv run python -m calculator` no lanza excepción; `uv run calc` tampoco, aunque la ayuda real llegue en T-17.

**Commit sugerido.** `chore: completa el esqueleto del paquete calculator`

---

### [x] T-03 · Verificar el entorno con uv

**Descripción.** Comprobar que el entorno gestionado por uv, el descubrimiento de tests y el formateo funcionan antes de escribir lógica.

**Detalle.**

- Ejecutar `uv sync` para sincronizar el entorno desde `uv.lock`.
- Ejecutar `uv run ruff format --check .` y `uv run ruff check .`.
- Ejecutar `uv run pytest --collect-only` (o `uv run pytest` cuando exista la primera prueba real).
- Ejecutar `uv run python -m calculator`.
- No usar `pip`, `python -m venv` ni un entorno virtual externo: uv es la única vía de instalación y ejecución.
- Documentar en el commit cualquier ajuste de configuración necesario.
- No dejar pruebas temporales en el árbol.

**Archivos.** Ninguno nuevo (posibles ajustes en `pyproject.toml`).

**Depende de.** T-01, T-02.

**Validación.** `uv sync`, `uv run ruff format --check`, `uv run ruff check` y `uv run python -m calculator` terminan con código 0. `uv run pytest --collect-only` puede devolver 5 si aún no hay pruebas; en ese caso se acepta como verificación de descubrimiento y se resuelve en T-04.

**Commit sugerido.** `chore: verifica el entorno con uv`

---

## 5. Fase 1 — Errores y tokens

### [x] T-04 · Implementar la jerarquía de errores y códigos de salida

**Descripción.** Crear `errors.py` con la excepción base, las subclases del diseño y el enum de códigos de salida. Debe permitir construir mensajes con posición y renderizarlos con señalización de columna.

**Detalle.**

- `ExitCode(IntEnum)`: `SUCCESS = 0`, `INTERNAL = 1`, `USAGE = 2`, `SYNTAX = 3`, `ARITHMETIC = 4`, `INPUT = 5`, `EXTENSION = 6`.
- `CalcError(Exception)` con `message: str`, `position: int | None`, `code: int`, `kind: str`. El constructor acepta `message` y `position`; cada subclase fija su `code` y `kind` por defecto.
- `with_position(position: int) -> CalcError`: devuelve `self` si ya tiene posición; si no, devuelve una copia del mismo tipo con la posición indicada. Lo usa el evaluador para completar los errores que llegan de helpers y operadores.
- Subclases: `LexError`, `ParseError`, `EvalError`, `DivisionByZeroError`, `NumericOverflowError`, `DomainError`, `UndefinedConstantError`, `RegistryError`, `UsageError`, `InputLimitError`.
- Valores por defecto coherentes: léxico/sintaxis → 3, aritmético → 4, uso → 2, entrada → 5, extensión → 6.
- Método `render(source: str) -> str` que produzca el mensaje con columna 1-based y la línea de caret, por ejemplo:

```
error de sintaxis (columna 5): se esperaba un operando después de '*'
  1 + *
      ^
```

- Si `position` es `None`, no imprimir caret. Si la posición cae al final de la línea, el caret se coloca tras el último carácter.
- No capturar ni silenciar excepciones; solo formatear.

**Archivos.** `src/calculator/errors.py`, `tests/test_errors.py`.

**Depende de.** T-02.

**Validación.** Pruebas parametrizadas de: código por subclase, columna 1-based, caret en posición correcta, posición al final, `position=None`, mensaje sin duplicar el prefijo de tipo y `with_position` (conserva la posición existente y crea una copia del mismo tipo cuando falta).

**Commit sugerido.** `feat(errors): define errores tipados y códigos de salida`

---

### [x] T-05 · Implementar el modelo de tokens

**Descripción.** Crear `tokens.py` con el enum de tipos de token y el dataclass inmutable que transporta texto, posición y valor decimal.

**Detalle.**

- `TokenKind(StrEnum)` con `NUMBER`, `OPERATOR`, `IDENT`, `LPAREN`, `RPAREN`, `COMMA`, `COMMAND`, `EOF`.
- `Token` con `kind`, `text`, `start` (0-based), `value: Decimal | None`.
- Para `NUMBER`, `value` es el `Decimal` exacto del literal; para el resto, `None`.
- Para `EOF`, `text = ""` y `start = len(source)`.
- Igualdad y representación legibles para depuración.
- No incluir lógica de análisis; solo estructura.

**Archivos.** `src/calculator/tokens.py`, `tests/test_tokens.py`.

**Depende de.** T-04 (por el tipo de error, aunque este módulo no lo use todavía).

**Validación.** Construcción de tokens de cada tipo, igualdad, inmutabilidad y valor decimal exacto (`.5` → `Decimal("0.5")`, `5.` → `Decimal("5")`).

**Commit sugerido.** `feat(tokens): añade el modelo de tokens`

---

## 6. Fase 2 — Registro y operadores

### [x] T-06 · Implementar el registro de operadores

**Descripción.** Crear `registry.py` con las estructuras que describen operadores y la clase que los valida, almacena y resuelve. Es la pieza que hace extensible el núcleo.

**Detalle.**

- `Associativity(StrEnum)`: `LEFT`, `RIGHT`, `NONE`.
- `OperatorKind(StrEnum)`: `SYMBOLIC_INFIX`, `SYMBOLIC_PREFIX`, `NAMED`.
- `OperatorSpec` inmutable con `symbol`, `arity: int | None`, `precedence: int`, `associativity`, `evaluate`, `kind`.
- `OperatorRegistry`:
  - `register(spec)` valida y añade.
  - `get(symbol, kind=None)` devuelve la especificación o lanza `RegistryError` con mensaje claro; sin `kind` devuelve el infijo si existe y con `kind=SYMBOLIC_PREFIX` devuelve el prefijo.
  - `symbols()` devuelve los símbolos simbólicos únicos ordenados por longitud descendente (para el tokenizador).
  - `named()` devuelve las funciones con nombre.
- Validaciones: símbolo no vacío, sin espacios, sin duplicados en el mismo `kind` (nombres sin distinguir mayúsculas), precedencia entera positiva, `arity` mayor o igual que 1 o `None`, `associativity != NONE` para operadores binarios, `kind == NAMED` para nombres alfanuméricos y `SYMBOLIC_*` para símbolos.
- Un mismo símbolo puede coexistir como infijo y prefijo; el registro indexa por `(symbol, kind)`.
- Un registro se construye vacío y se puebla antes de crear el parser; no se permite mutar mientras se evalúa.
- Errores de registro usan `RegistryError` (código 6).

**Archivos.** `src/calculator/registry.py`, `tests/test_registry.py`.

**Depende de.** T-04.

**Validación.** Alta correcta de un operador; duplicado exacto y con distinta capitalización; símbolo vacío o con espacios; precedencia cero/negativa/no entera; aridad 0; asociatividad `NONE` en binario; `get` de símbolo inexistente; orden por longitud de `symbols()`.

**Commit sugerido.** `feat(registry): implementa el registro de operadores`

---

### [x] T-07 · Registrar los operadores integrados

**Descripción.** Crear `operators.py` con las funciones de evaluación y una fábrica `build_registry()` que registre todos los operadores del diseño.

**Detalle.**

- Precedencias: suma/resta 10, multiplicación/división/módulo 20, unario 30, potencia 40. La llamada a función se resuelve en el parser y no necesita precedencia de infijo.
- Infijos: `+`, `-`, `*`, `/`, `%`, `^`, todos izquierdos salvo `^` derecho.
- Prefijos: `+`, `-`, derechos.
- Funciones: `abs(x)`, `max(a, b, ...)`, `min(a, b, ...)`; variádicas con al menos un argumento.
- Las funciones de evaluación reciben `Sequence[Decimal]` y devuelven `Decimal`; no capturan excepciones de `Decimal` (las traducirá el evaluador con la posición correcta).
- La división deja propagar `decimal.DivisionByZero`. El módulo se implementa en este módulo como `decimal_modulo(a, b)` con resto exacto sobre coeficientes enteros (Python 3.11 no tiene `Decimal.remainder`) y signo del divisor; la potencia usa `guarded_power(base, exponent)`. Ambos lanzan `DivisionByZeroError`, `DomainError` o `NumericOverflowError` con `position=None`; el evaluador completa la posición con `with_position`.
- `abs`/`max`/`min` no deben producir resultados no finitos con entradas finitas.
- No registrar `sqrt` en v1; queda como extensión.

**Archivos.** `src/calculator/operators.py`, `tests/test_operators.py`.

**Depende de.** T-06.

**Validación.** Cada operador devuelve el valor esperado con `Decimal`: `2+3=5`, `7/2=3.5`, `2^10=1024`, `-7%3=2`, `7%-3=-2`, `abs(-3)=3`, `max(1,5,2)=5`, `min(1,5,2)=1`; `0^0=1`; `0^-1` y `(-2)^0.5` producen errores sin posición; `build_registry()` no lanza y contiene exactamente los símbolos esperados.

**Commit sugerido.** `feat(operators): registra los operadores integrados`

---

## 7. Fase 3 — Tokenizador

### [x] T-08 · Implementar el tokenizador

**Descripción.** Crear `tokenizer.py` con una función pura `tokenize(source, registry, *, allow_command=False) -> list[Token]` que convierta la línea en tokens y señale errores léxicos con posición exacta.

**Detalle.**

- Ignorar espacios y tabulaciones; no hay saltos de línea dentro de la entrada.
- Números con `re.compile(r"\d+(?:\.\d*)?|\.\d+")`; construir `Decimal(text)` y conservar el texto. Detectar un segundo punto como `LexError` en su posición (`1.2.3` falla en el índice 3).
- Identificadores con `[A-Za-z_][A-Za-z0-9_]*`; conservar el texto tal cual en el token (la normalización a mayúsculas se hace al resolver).
- Operadores simbólicos desde `registry.symbols()`, probando primero los más largos; si un símbolo no está registrado se emite `LexError` en su posición.
- Paréntesis y coma con tokens propios.
- Si `allow_command` es verdadero y el primer carácter no blanco es `:`, emitir un único `COMMAND` con el nombre (hasta el primer espacio) y terminar; no tokenizar el resto. Si `allow_command` es falso, `:` en cualquier posición es error léxico.
- Añadir siempre un `EOF` con `start = len(source)`.
- Comprobar `max_length` antes de tokenizar (lo hará la CLI; el tokenizador puede asumirlo) y no usar recursión.
- Mensajes concretos: «carácter inesperado '@'», «número mal formado: segundo punto decimal», «operador desconocido».

**Archivos.** `src/calculator/tokenizer.py`, `tests/test_tokenizer.py`.

**Depende de.** T-05, T-06 (símbolos).

**Validación.** Matriz de pruebas:

| Entrada | Resultado esperado |
|---|---|
| `1+2` | NUMBER(0), OPERATOR(1), NUMBER(2), EOF(3) |
| `  .5  ` | NUMBER con `Decimal("0.5")` en 2 |
| `5.` | NUMBER con `Decimal("5")` |
| `1.2.3` | LexError en columna 4 (1-based) |
| `@` | LexError en columna 1 |
| `:history` con `allow_command=True` | COMMAND «history» |
| `:history` sin `allow_command` | LexError |
| `8 // 3` con `//` registrado en la prueba | OPERATOR «//» |
| `1 2` | Dos NUMBER y EOF (el error lo da el parser) |

**Commit sugerido.** `feat(tokenizer): implementa el análisis léxico`

---

## 8. Fase 4 — AST y parser

### [x] T-09 · Definir el AST

**Descripción.** Crear `ast_nodes.py` con los nodos inmutables que produce el parser y consume el evaluador.

**Detalle.**

- `Number(value: Decimal, position: int)`.
- `UnaryOp(operator: str, operand: Node, position: int)`.
- `BinaryOp(operator: str, left: Node, right: Node, position: int)`.
- `Call(name: str, args: tuple[Node, ...], position: int)`.
- `Constant(name: str, position: int)`.
- Alias `Node` como unión de los cinco tipos.
- Posiciones 0-based del token del operador o del nombre.
- Sin dependencias del parser ni del evaluador.

**Archivos.** `src/calculator/ast_nodes.py`, `tests/test_ast_nodes.py`.

**Depende de.** T-05.

**Validación.** Construcción, igualdad estructural e inmutabilidad de cada nodo; un AST anidado conserva posiciones.

**Commit sugerido.** `feat(ast): define los nodos del árbol de expresión`

---

### [x] T-10 · Implementar el parser por descenso recursivo

**Descripción.** Crear `parser.py` con una clase `Parser` que convierta tokens en AST usando precedence climbing dirigido por el registro. Debe producir errores con posición y causa y respetar el límite de profundidad.

**Detalle.**

- Interfaz pública: `parse(tokens, registry, *, max_depth) -> Node`.
- Núcleo: `parse_expression(min_precedence)`:
  1. Parsear un prefijo (`NUMBER`, `IDENT`, `(` o unario registrado).
  2. Mientras el token actual sea un operador infijo registrado con precedencia `>= min_precedence`, consumirlo y parsear el lado derecho con `precedence + 1` (izquierdo) o `precedence` (derecho).
- Prefijo: si el token es un operador prefijo registrado, consumirlo y parsear su operando con la precedencia del prefijo; si no, `primary`.
- `primary`: número; paréntesis con expresión y cierre obligatorio; identificador:
  - seguido de `(` → `Call` con lista de argumentos separados por coma; validar aridad contra el registro (exacta o variádica ≥ 1);
  - sin `(` → si está registrado como constante o función de aridad 0, `Constant`; si no, `Constant` igualmente (el evaluador lo reportará como `UndefinedConstantError`), salvo que sea una función registrada, que produce `ParseError` por falta de paréntesis.
- Al terminar, exigir `EOF`; si hay tokens sobrantes, `ParseError` en el primero sobrante («token inesperado»).
- Errores: operador sin operando («se esperaba un operando después de '+'»), paréntesis sin cerrar (posición del `(`), paréntesis de cierre inesperado, coma fuera de llamada, llamada sin argumentos para función no variádica, exceso/déficit de argumentos.
- Límite de profundidad: incrementar en paréntesis, llamada, unario encadenado y recursión de operandos; al superar `max_depth` lanzar `InputLimitError` (código 5), no `ParseError`.
- No usar `eval`/`exec`/`compile`; no construir cadenas para evaluar.
- La asociatividad y precedencia se consultan al registro, no se codifican en el parser.

**Archivos.** `src/calculator/parser.py`, `tests/test_parser.py`.

**Depende de.** T-09, T-08, T-07.

**Validación.** Matriz de pruebas:

| Expresión | Resultado / error |
|---|---|
| `2+3*4` | AST con `*(3,4)` antes de `+` |
| `(2+3)*4` | AST con `+(2,3)` dentro del paréntesis |
| `2^3^2` | `^(2, ^(3,2))` |
| `-2^2` | `-(^(2,2))` |
| `(-2)^2` | `^( -(2), 2)` |
| `2^-2` | `^(2, -(2))` |
| `--3` | `-(-(3))` |
| `2*-3` | `*(2, -(3))` |
| `1+` | ParseError en columna 3 |
| `(1+2` | ParseError en columna 1 o al final, con causa «paréntesis sin cerrar» |
| `)` | ParseError en columna 1 |
| `1 2` | ParseError en columna 3 |
| `max(1,2,3)` | Call con 3 argumentos |
| `max()` | ParseError por aridad |
| `max(1,2` | ParseError por paréntesis/coma |
| `hola` | Constant «hola» |
| `hola mundo` | ParseError en columna 6 |

Además: profundidad por encima de `--max-depth` lanza `InputLimitError`; un registro con un infijo nuevo de precedencia intermedia altera el AST correctamente sin tocar `parser.py`.

**Commit sugerido.** `feat(parser): construye el AST con precedencia y errores posicionales`

---

### [x] T-11 · Completar la suite del parser

**Descripción.** Consolidar las pruebas del parser en casos parametrizados y añadir las de errores, profundidad y extensibilidad que no se hayan cubierto en T-10.

**Detalle.**

- Separar pruebas de estructura (forma del AST) de pruebas de evaluación (fase 5).
- Cubrir todos los operadores integrados y todas las producciones de la gramática.
- Añadir pruebas de límites: expresión vacía, solo espacios, solo `(`, comas sueltas, llamadas anidadas.
- Verificar que los mensajes incluyen columna 1-based y texto útil.
- No duplicar la matriz de evaluación decimal; aquí solo estructura y errores.

**Archivos.** `tests/test_parser.py`.

**Depende de.** T-10.

**Validación.** `uv run pytest tests/test_parser.py` en verde y cobertura de `parser.py` ≥ 90 %.

**Commit sugerido.** `test(parser): cubre precedencia, errores y límites`

---

## 9. Fase 5 — Núcleo numérico y evaluador

### [x] T-12 · Implementar utilidades numéricas

**Descripción.** Crear `numeric.py` con la construcción del contexto decimal, el mapeo de modos de redondeo, la validación de configuración, la comprobación de finitud y el formateo de resultados. La semántica de módulo y potencia vive en `operators.py` (T-07).

**Detalle.**

- `ROUNDING_MODES: dict[str, str]` que mapea nombres de CLI (`HALF_UP`, `HALF_EVEN`, `HALF_DOWN`, `UP`, `DOWN`, `CEILING`, `FLOOR`, `05UP`) a constantes de `decimal`; búsqueda sin distinguir mayúsculas.
- `build_context(precision: int, rounding: str) -> decimal.Context` con `Emax=999_999`, `Emin=-999_999` y traps `InvalidOperation`, `DivisionByZero`, `Overflow`.
- `validate_precision` (1–1000) y `validate_rounding` con mensajes de uso claros.
- `ensure_finite(value, position)` que convierta `NaN`/`Infinity` en `NumericOverflowError` o `DomainError` con la posición recibida.
- `format_result(value) -> str`: notación plana, sin ceros finales ni punto sobrante, `-0 → 0`, y notación científica solo si la representación plana supera 100 caracteres.
- No duplicar en `numeric.py` la lógica de módulo ni de potencia: esas funciones pertenecen a `operators.py` y reciben la posición del evaluador.

**Archivos.** `src/calculator/numeric.py`, `tests/test_numeric.py`.

**Depende de.** T-04.

**Validación.** Pruebas de: cada modo de redondeo, precisión fuera de rango, redondeo en empates, `ensure_finite` con `NaN`/`Infinity` y posición, `0.30 → 0.3`, `-0.00 → 0`, valores extremos con notación científica. Los casos de módulo y potencia se prueban en T-07 y T-14.

**Commit sugerido.** `feat(numeric): añade contexto decimal y formato`

---

### [x] T-13 · Implementar el evaluador

**Descripción.** Crear `evaluator.py` con una función `evaluate(node, registry, state, context) -> Decimal` que recorra el AST y traduzca excepciones de `decimal` a errores propios con posición.

**Detalle.**

- Recorrido recursivo con `match` sobre los nodos.
- `Number` → valor tal cual.
- `UnaryOp`/`BinaryOp` → resolver `OperatorSpec` por símbolo; evaluar operandos; invocar `spec.evaluate([...])`; comprobar finitud.
- `Call` → resolver por nombre, evaluar argumentos y validar aridad de nuevo (defensa en profundidad); invocar.
- `Constant` → `ANS` y `MEM` desde `state`; `ANS` indefinido y cualquier otro nombre → `UndefinedConstantError` con la posición del identificador. `MEM` siempre está definido (inicia en 0).
- Envolver la invocación de `spec.evaluate` y de los helpers numéricos en un `try`:
  - capturar `CalcError` y relanzarla con `exc.with_position(node.position)` para completar la columna si llegó sin posición;
  - capturar `decimal.DivisionByZero` → `DivisionByZeroError`; `decimal.Overflow` → `NumericOverflowError`; `decimal.InvalidOperation` → `DomainError`; `decimal.Inexact` no se captura (no está en traps).
- No convertir un `CalcError` en otro tipo ni descartar su mensaje; solo se completa la posición cuando falta.
- El contexto se usa con `decimal.localcontext(context)` para no mutar el hilo.
- Las operaciones se evalúan de izquierda a derecha; sin cortocircuitos.

**Archivos.** `src/calculator/evaluator.py`, `tests/test_evaluator.py`.

**Depende de.** T-12, T-10, T-07, T-15 (solo la interfaz de estado; puede usarse un doble de prueba si T-15 aún no existe).

**Validación.** Matriz de evaluación:

| Expresión | Esperado |
|---|---|
| `0.1+0.2` | `0.3` |
| `0.1*3` | `0.3` |
| `1/3` con `prec=5, HALF_UP` | `0.33333` |
| `1/0` | `DivisionByZeroError` con posición del `/` |
| `1%0` | `DivisionByZeroError` con posición del `%` |
| `-7%3` | `2` |
| `7%-3` | `-2` |
| `0^0` | `1` |
| `0^-1` | `DivisionByZeroError` con posición del `^` |
| `(-2)^0.5` | `DomainError` con posición del `^` |
| `2^10001` | `NumericOverflowError` con posición del `^` |
| `ANS+1` sin ANS | `UndefinedConstantError` |
| `hola` | `UndefinedConstantError` |
| `max(1,2,3)+1` | `4` |

Además: el contexto global de `decimal` no cambia tras evaluar; todo `CalcError` que salga de un operador o helper, incluido el de `1%0`, `0^-1` y `(-2)^0.5`, lleva la posición del operador correspondiente.

**Commit sugerido.** `feat(evaluator): evalúa el AST con errores posicionales`

---

### [x] T-14 · Completar la suite numérica y del evaluador

**Descripción.** Consolidar pruebas parametrizadas de exactitud, redondeo, errores y límites, incluyendo los casos del diseño.

**Detalle.**

- Parametrizar por `(expresión, precisión, redondeo, resultado/error)`.
- Cubrir todos los operadores y funciones integradas.
- Probar precisión 1, 28 y 1000; redondeo en empates positivos y negativos.
- Probar expresiones largas pero dentro del límite y cerca de `Emax`.
- Verificar que los errores llevan código 4 y posición.
- Añadir una prueba generativa propia con `random` y semilla fija: generar expresiones válidas y compararlas con un evaluador de referencia construido con `Decimal` y la misma gramática; no usar `eval`.

**Archivos.** `tests/test_evaluator.py`, `tests/test_numeric.py`.

**Depende de.** T-13.

**Validación.** Suite en verde; cobertura de `evaluator.py` y `numeric.py` ≥ 90 %.

**Commit sugerido.** `test(evaluator): cubre exactitud, redondeo y errores`

---

## 10. Fase 6 — Estado, historial y memoria

### [x] T-15 · Implementar el estado de sesión

**Descripción.** Crear `state.py` con `HistoryEntry` y `SessionState`, incluyendo registro, consulta, deshacer, repetir y memoria.

**Detalle.**

- `HistoryEntry` inmutable con `index` (1-based), `expression`, `result`, `precision`, `rounding`.
- `SessionState` con `history: list`, `ans: Decimal | None = None`, `memory: Decimal = 0`.
- `record(expression, result, precision, rounding)` añade entrada con índice consecutivo y actualiza `ans`.
- `undo() -> HistoryEntry | None`: elimina la última entrada y restaura `ans` al resultado anterior o `None`; no toca `memory`.
- `repeat_expression() -> str | None`: devuelve la expresión de la última entrada sin evaluarla.
- `memory_add(value)`, `memory_subtract(value)`.
- `history_view()` para que la CLI formatee sin acoplarse a la lista.
- Sin persistencia ni acceso a archivos.
- Con historial vacío, `undo()` y `repeat_expression()` devuelven `None`; la CLI decide el `UsageError`.

**Archivos.** `src/calculator/state.py`, `tests/test_state.py`.

**Depende de.** T-04.

**Validación.** Registrar tres operaciones y deshacer: índices, `ANS` restaurado, memoria intacta; deshacer hasta vaciar y comprobar `ans is None`; `M+`/`M-` no alteran historial; `memory` inicia en 0.

**Commit sugerido.** `feat(state): añade historial, ANS y memoria de sesión`

---

### [x] T-16 · Completar la suite del estado

**Descripción.** Añadir las pruebas de interacción entre historial, `ANS` y memoria, incluidas las secuencias que usa la CLI.

**Detalle.**

- Secuencia: evaluar, `M+`, evaluar, deshacer, comprobar `ANS` y memoria.
- Repetir no modifica el historial por sí mismo (solo devuelve la expresión).
- Índices consecutivos tras deshacer y volver a registrar.
- Resultado negativo, cero y decimal.
- Memoria acumulativa: varios `M+`/`M-` seguidos y comprobación de que el historial no cambia.

**Archivos.** `tests/test_state.py`.

**Depende de.** T-15.

**Validación.** Suite en verde; cobertura de `state.py` ≥ 90 %.

**Commit sugerido.** `test(state): cubre historial, deshacer y memoria`

---

## 11. Fase 7 — CLI no interactiva

### [x] T-17 · Implementar el modo no interactivo

**Descripción.** Completar `cli.py` con `argparse`, flags de configuración, construcción del registro/parser/evaluador y mapeo de errores a códigos de salida.

**Detalle.**

- Argumento posicional opcional `expression`.
- Flags: `-p/--precision` (int, por defecto 28), `-r/--rounding` (por defecto `HALF_UP`), `--max-length` (1000), `--max-depth` (100), `-h/--help`.
- Validar rangos con `UsageError` (código 2): precisión 1–1000, redondeo conocido, longitudes positivas.
- Si hay expresión:
  1. comprobar `len(expression) > max_length` → `InputLimitError` (5) antes de tokenizar;
  2. tokenizar, parsear y evaluar; imprimir `format_result` en `stdout`;
  3. errores a `stderr` con `render(expression)`; devolver el código del error;
  4. excepciones inesperadas → mensaje genérico a `stderr` y código 1, sin traceback.
- Si el argumento empieza por `:` → `UsageError` (2).
- Sin expresión → se delega en el modo interactivo (T-19); en esta tarea puede devolver `UsageError` temporalmente, pero no dejar el comportamiento a medias al cerrar la fase.
- `main(argv=None) -> int` debe ser testeable sin `sys.exit`; `__main__` hace `SystemExit`.
- Un único punto de captura de `CalcError`; no capturar `KeyboardInterrupt` en modo no interactivo (código 130 si se decide documentar).

**Archivos.** `src/calculator/cli.py`, `tests/test_cli.py`.

**Depende de.** T-13, T-15, T-07.

**Validación.** Pruebas con `capsys` o `subprocess`: `calc "2+3"` → `5`, código 0; `calc "1+"` → código 3 con columna; `calc "1/0"` → 4; `calc "1%0"` → 4; `calc "1" -p 0` → 2; `calc "1" -r NOPE` → 2; `calc ":history"` → 2; `calc "12" --max-length 1` → 5; `calc "hola"` → 4; `--help` → 0; salida solo en `stdout`, errores solo en `stderr`.

**Commit sugerido.** `feat(cli): añade el modo no interactivo y los códigos de salida`

---

### [x] T-18 · Completar la suite de la CLI no interactiva

**Descripción.** Cubrir el contrato de flags, salida y códigos de salida, incluyendo el entry point instalado.

**Detalle.**

- Parametrizar `(argv, stdout_esperado, stderr_contiene, código)`.
- Probar `--help` y `-h` sin efectos secundarios.
- Probar expresiones con espacios, comillas y decimales.
- Verificar que no se imprime el traceback ante entradas inválidas.
- Probar el límite de longitud exacto y el excedido.
- Probar todas las opciones de redondeo al menos una vez.

**Archivos.** `tests/test_cli.py`.

**Depende de.** T-17.

**Validación.** Suite en verde; cobertura de `cli.py` ≥ 90 % (la parte interactiva puede completarse en T-21).

**Commit sugerido.** `test(cli): cubre flags, salida y códigos de salida`

---

## 12. Fase 8 — CLI interactiva

### [x] T-19 · Implementar el bucle interactivo

**Descripción.** Añadir a `cli.py` la sesión interactiva con prompt, evaluación, manejo de errores sin salir y finalización por comandos o EOF.

**Detalle.**

- Si no hay expresión, entrar en bucle: `calc> ` en `stdout`, leer una línea de `stdin`.
- EOF (`Ctrl-D`) → salir con 0. `KeyboardInterrupt` (`Ctrl-C`) → imprimir salto de línea y volver al prompt.
- Línea vacía o solo espacios → no evaluar, volver al prompt.
- Evaluar con el mismo pipeline y estado; imprimir el resultado; registrar en historial.
- En error: imprimir `render` en `stderr`, no registrar, conservar historial/memoria y volver al prompt (código final 0).
- Límite de longitud: mensaje y continuar.
- No hay prompt cuando `stdin` no es TTY, pero el comportamiento es el mismo; útil para tuberías y pruebas.
- Al salir, el proceso devuelve 0 salvo error de arranque.

**Archivos.** `src/calculator/cli.py`, `tests/test_cli_interactive.py`.

**Depende de.** T-17.

**Validación.** Simulación con `monkeypatch` de `sys.stdin`/`capsys` o `subprocess`: `2+2\n:q\n` → `4` y código 0; `1+\n2+2\n:q\n` → error y luego `4`; EOF sin comandos → 0; línea vacía no produce salida.

**Commit sugerido.** `feat(cli): añade el modo interactivo`

---

### [x] T-20 · Implementar los comandos interactivos

**Descripción.** Añadir el despacho de comandos `:` con historial, repetir, deshacer, memoria, ayuda y salida.

**Detalle.**

- Reconocer el comando solo si la línea (sin espacios iniciales) empieza por `:`; usar el tokenizador con `allow_command=True`.
- Comandos y comportamiento:
  - `:help` → operadores, funciones, comandos, flags y códigos.
  - `:history` → una línea por entrada con índice, expresión y resultado formateado; si está vacío, mensaje informativo.
  - `:repeat` → reevaluar la última expresión con la configuración actual y registrar una entrada nueva; si no hay historial, `UsageError` mostrado sin salir.
  - `:undo` → deshacer y mostrar qué se eliminó; restaurar `ANS`; si no hay historial, `UsageError` sin salir.
  - `:ans` → mostrar `ANS` o «ANS no definido».
  - `:mem` → mostrar `M`.
  - `:m+ [expr]` / `:m- [expr]` → evaluar la expresión opcional o usar `ANS`; si `ANS` no está definido y no hay argumento, `UndefinedConstantError`; no registrar en historial.
  - `:quit`, `:exit`, `:q` → salir con 0.
- Comando desconocido → `UsageError` con sugerencia de `:help`, sin salir.
- Un `:` en medio de una expresión sigue siendo error léxico.
- Los comandos con argumento se separan en nombre y resto; el resto se tokeniza/parsea/evalúa como una expresión normal.
- Los comandos no son válidos en modo no interactivo (código 2).

**Archivos.** `src/calculator/cli.py`, `tests/test_commands.py`.

**Depende de.** T-19.

**Validación.** Matriz: `:history` vacío y con entradas; `:repeat` vacío y con historial; `:undo` restaura `ANS`; `:m+ 2*3` y `:m-` con `ANS`; `:ans` inicial; comando inexistente; `:q`; `:m+` sin `ANS`; mayúsculas/minúsculas de los comandos (definir y probar si son sensibles o no, recomendado: sensibles en minúsculas como se documentan).

**Commit sugerido.** `feat(cli): añade comandos de historial, memoria y salida`

---

### [x] T-21 · Completar la suite interactiva y de comandos

**Descripción.** Cubrir secuencias completas de sesión, incluyendo errores, deshacer, repetir, memoria y salida.

**Detalle.**

- Secuencia larga: evaluar, error, `:history`, `:undo`, `:repeat`, `:m+`, `:mem`, `:q`; verificar cada salida y el estado final.
- Verificar que los errores van a `stderr` y los resultados a `stdout`.
- Verificar que un error no pierde historial ni memoria.
- Probar `Ctrl-C` simulado si es viable; al menos EOF y líneas vacías.
- Probar el prompt solo cuando `stdin` es TTY (si se implementa la detección) o documentar que siempre se imprime.

**Archivos.** `tests/test_cli_interactive.py`, `tests/test_commands.py`.

**Depende de.** T-20.

**Validación.** Suite en verde; cobertura de la rama interactiva de `cli.py` ≥ 90 %.

**Commit sugerido.** `test(cli): cubre sesiones interactivas y comandos`

---

## 13. Fase 9 — Extensibilidad de extremo a extremo

### [x] T-22 · Validar la extensión sin tocar el núcleo

**Descripción.** Añadir una prueba de integración que registre un operador nuevo y lo use con el pipeline completo, demostrando RF-29 y RNF-20.

**Detalle.**

- Definir en la prueba un operador `//` (división entera hacia abajo) con precedencia 20, asociatividad izquierda y evaluación con `Decimal`.
- Construir un registro nuevo con `build_registry()` + `register(...)`, tokenizar `7//2`, parsear y evaluar → `3`.
- Probar también una función nombrada nueva, por ejemplo `pow2(x)`, verificando que se tokeniza como `IDENT`, se parsea como `Call` y se evalúa.
- Comprobar que la prueba no modifica `src/calculator/tokenizer.py`, `parser.py` ni `evaluator.py` (la prueba solo usa APIs públicas).
- Añadir un caso de conflicto: registrar `//` cuando ya existe produce `RegistryError`.

**Archivos.** `tests/test_extension.py`.

**Depende de.** T-13, T-08, T-10.

**Validación.** `7//2` → `3`; `pow2(5)` → `25`; el registro original no se contamina entre pruebas; conflicto de símbolo produce código 6.

**Commit sugerido.** `test(registry): valida operadores nuevos de extremo a extremo`

---

## 14. Fase 10 — Calidad, humo y cierre

### [x] T-23 · Ejecutar la puerta de calidad

**Descripción.** Verificar formato, lint, pruebas, cobertura y ausencia de evaluación dinámica antes de cerrar.

**Detalle.**

- `uv run ruff format --check .` sin cambios pendientes.
- `uv run ruff check .` sin errores.
- `uv run pytest` completo en verde.
- Cobertura ≥ 90 % en `tokenizer`, `parser`, `numeric`, `registry`, `evaluator`, `state` y `cli` (por ejemplo con `uv run --with coverage coverage run -m pytest` + `uv run --with coverage coverage report`; si se añade `coverage` o `pytest-cov` como herramienta permanente, hacerlo con `uv add --dev`).
- Buscar `eval(`, `exec(`, `compile(` en `src/` y confirmar que no se usan sobre entrada del usuario.
- Revisar que no haya `print` de depuración, imports sin usar ni `except Exception: pass`.
- Comprobar que el contexto global de `decimal` no se muta (prueba existente).
- Revisar que los códigos de salida cumplen la tabla del diseño.

**Archivos.** Posibles ajustes menores; sin lógica nueva.

**Depende de.** Todas las anteriores.

**Validación.** Todos los comandos con código 0; informe de cobertura adjunto en el mensaje del commit o en la descripción del PR.

**Commit sugerido.** `chore: aplica la puerta de calidad y cobertura`

---

### [x] T-24 · Pruebas de humo, documentación y cierre

**Descripción.** Ejecutar un guion manual de extremo a extremo, actualizar la documentación si hubo desviaciones y cerrar la implementación.

**Detalle.**

- Guion manual mínimo:
  1. `calc "0.1 + 0.2"` → `0.3`.
  2. `calc "2^3^2"` → `512`.
  3. `calc "-7 % 3"` → `2`.
  4. `calc "1/3" -p 5` → `0.33333`.
  5. `calc "1/0"` → error con posición y código 4.
  6. `calc "1+"` → error de sintaxis con caret y código 3.
  7. Sesión: `2+2`, `:history`, `:undo`, `:repeat`, `:m+ 3`, `:mem`, `:q`.
  8. `calc --help`.
- Verificar el comportamiento en una terminal real (prompt, `Ctrl-C`, `Ctrl-D`).
- Actualizar `docs/` si alguna decisión cambió durante la implementación; nunca dejar el código y la documentación en conflicto.
- Revisar `AGENTS.md` por si la lista de documentos o las reglas necesitan ajustes.
- Crear el commit final y, si aplica, etiquetar `v0.1.0`.

**Archivos.** `docs/` si hay desviaciones; ningún archivo de código nuevo.

**Depende de.** T-23.

**Validación.** Guion manual completado sin tracebacks ni salidas inesperadas; documentación coherente; commit final con `Refs` al plan.

**Commit sugerido.** `docs: cierra la implementación inicial y actualiza el estado`

---

## 15. Resumen de commits previstos

| Orden | Commit |
|---|---|
| 1 | `chore: inicializa el proyecto con uv` |
| 2 | `chore: completa el esqueleto del paquete calculator` |
| 3 | `feat(errors): define errores tipados y códigos de salida` |
| 4 | `feat(tokens): añade el modelo de tokens` |
| 5 | `feat(registry): implementa el registro de operadores` |
| 6 | `feat(operators): registra los operadores integrados` |
| 7 | `feat(tokenizer): implementa el análisis léxico` |
| 8 | `feat(ast): define los nodos del árbol de expresión` |
| 9 | `feat(parser): construye el AST con precedencia y errores posicionales` |
| 10 | `test(parser): cubre precedencia, errores y límites` |
| 11 | `feat(numeric): añade contexto decimal, módulo y formato` |
| 12 | `feat(evaluator): evalúa el AST con errores posicionales` |
| 13 | `test(evaluator): cubre exactitud, redondeo y errores` |
| 14 | `feat(state): añade historial, ANS y memoria de sesión` |
| 15 | `test(state): cubre historial, deshacer y memoria` |
| 16 | `feat(cli): añade el modo no interactivo y los códigos de salida` |
| 17 | `test(cli): cubre flags, salida y códigos de salida` |
| 18 | `feat(cli): añade el modo interactivo` |
| 19 | `feat(cli): añade comandos de historial, memoria y salida` |
| 20 | `test(cli): cubre sesiones interactivas y comandos` |
| 21 | `test(registry): valida operadores nuevos de extremo a extremo` |
| 22 | `chore: aplica la puerta de calidad y cobertura` |
| 23 | `docs: cierra la implementación inicial y actualiza el estado` |

## 16. Definición de terminado

Una tarea se considera terminada cuando:

1. El código nuevo tiene anotaciones de tipo y docstrings en español.
2. Las pruebas de la tarea pasan y no rompen las anteriores.
3. `uv run ruff format` y `uv run ruff check` están limpios.
4. No se usa `eval`, `exec` ni `compile` sobre entrada del usuario.
5. Los errores nuevos tienen posición, causa y código coherentes con el diseño.
6. La documentación sigue siendo cierta; cualquier desviación se refleja primero en `docs/`.
7. El commit sigue Conventional Commits y está registrado en el historial.

El plan se considera completo cuando T-01 a T-24 están marcadas, la suite pasa en local y el guion de humo de T-24 se ejecutó sin incidencias.
