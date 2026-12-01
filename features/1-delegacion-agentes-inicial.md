# Delegación de agentes — implementación inicial

## 1. Propósito

Este documento reparte las tareas de `features/1-plan-implementacion-inicial.md` entre agentes especializados, define qué archivos posee cada uno, qué contratos debe respetar y en qué orden se entregan los trabajos. Cada agente puede ejecutarse en una sesión o rama independiente; el coordinador integra y valida.

Reglas comunes para todos los agentes:

- Leer `AGENTS.md` y todos los archivos de `docs/` antes de escribir código.
- Leer su sección de este documento y las tareas asignadas del plan.
- Trabajar solo en los archivos de su propiedad (sección 6).
- No usar `eval`, `exec` ni `compile` sobre entrada del usuario.
- No modificar `docs/` para adaptarla al código; si hay una desviación, detenerse y consultar al coordinador.
- Entregar commits Conventional Commits según `AGENTS.md`, uno por tarea o por bloque coherente.
- Antes de cada entrega: `uv run ruff format`, `uv run ruff check`, `uv run pytest` y revisar que no se rompan pruebas ajenas.
- No hacer merge a `main`; el coordinador integra en el orden de la sección 7.

## 2. Equipo de agentes

| Agente | Rol | Tareas | Rama | Entrega principal |
|---|---|---|---|---|
| **A0** | Coordinador y arquitecto | T-24 + integración | `main` | Merges, revisión de contratos, release |
| **A1** | Infraestructura | T-01, T-02, T-03 | `chore/bootstrap` | Paquete instalable y entorno verificado |
| **A2** | Léxico y errores | T-04, T-05, T-08 | `feat/lexer` | `errors.py`, `tokens.py`, `tokenizer.py` |
| **A3** | Registro y operadores | T-06, T-07 | `feat/registry` | `registry.py`, `operators.py` |
| **A4** | AST y parser | T-09, T-10, T-11 | `feat/parser` | `ast_nodes.py`, `parser.py` |
| **A5** | Núcleo numérico y evaluador | T-12, T-13, T-14 | `feat/evaluator` | `numeric.py`, `evaluator.py` |
| **A6** | Estado de sesión | T-15, T-16 | `feat/state` | `state.py` |
| **A7** | CLI interactiva y no interactiva | T-17, T-18, T-19, T-20, T-21 | `feat/cli` | `cli.py` completo |
| **A8** | Calidad y extensibilidad | T-22, T-23 | `test/quality` | Prueba E2E, puerta de calidad |

## 3. Matriz de asignación por tarea

| Tarea | Agente | Depende de | Archivos principales |
|---|---|---|---|
| T-01 Empaquetado | A1 | — | `pyproject.toml` |
| T-02 Esqueleto | A1 | T-01 | `src/calculator/__init__.py`, `__main__.py`, `cli.py` (stub) |
| T-03 Verificación | A1 | T-01, T-02 | Configuración |
| T-04 Errores | A2 | T-02 | `errors.py` |
| T-05 Tokens | A2 | T-04 | `tokens.py` |
| T-06 Registro | A3 | T-04 | `registry.py` |
| T-07 Operadores | A3 | T-06 | `operators.py` |
| T-08 Tokenizador | A2 | T-05, T-06 | `tokenizer.py` |
| T-09 AST | A4 | T-05 | `ast_nodes.py` |
| T-10 Parser | A4 | T-07, T-08, T-09 | `parser.py` |
| T-11 Pruebas parser | A4 | T-10 | `tests/test_parser.py` |
| T-12 Numérico | A5 | T-04 | `numeric.py` |
| T-13 Evaluador | A5 | T-07, T-10, T-12, T-15 | `evaluator.py` |
| T-14 Pruebas núcleo | A5 | T-13 | `tests/test_numeric.py`, `tests/test_evaluator.py` |
| T-15 Estado | A6 | T-04 | `state.py` |
| T-16 Pruebas estado | A6 | T-15 | `tests/test_state.py` |
| T-17 CLI no interactiva | A7 | T-07, T-13, T-15 | `cli.py` |
| T-18 Pruebas CLI | A7 | T-17 | `tests/test_cli.py` |
| T-19 CLI interactiva | A7 | T-17 | `cli.py` |
| T-20 Comandos | A7 | T-19 | `cli.py` |
| T-21 Pruebas interactivas | A7 | T-20 | `tests/test_cli_interactive.py`, `tests/test_commands.py` |
| T-22 Extensión E2E | A8 | T-08, T-10, T-13 | `tests/test_extension.py` |
| T-23 Puerta de calidad | A8 | Todas | Configuración y ajustes mínimos |
| T-24 Humo y cierre | A0 | T-23 | `docs/`, tag `v0.1.0` |

## 4. Contratos de interfaz congelados

Estas firmas son el contrato entre agentes. Cualquier cambio requiere aprobación de A0 y actualización de `docs/diseno-tecnico.md`.

```python
# errors.py (A2)
class CalcError(Exception):
    message: str
    position: int | None
    code: int
    kind: str
    def render(self, source: str) -> str: ...
    def with_position(self, position: int) -> CalcError: ...

# tokens.py (A2)
class TokenKind(StrEnum): ...
@dataclass(frozen=True, slots=True)
class Token:
    kind: TokenKind
    text: str
    start: int
    value: Decimal | None = None

# tokenizer.py (A2)
def tokenize(
    source: str,
    registry: OperatorRegistry,
    *,
    allow_command: bool = False,
) -> list[Token]: ...

# registry.py (A3)
class OperatorRegistry:
    def register(self, spec: OperatorSpec) -> None: ...
    def get(self, symbol: str, kind: OperatorKind | None = None) -> OperatorSpec: ...
    def symbols(self) -> list[str]: ...
    def named(self) -> dict[str, OperatorSpec]: ...

def build_registry() -> OperatorRegistry: ...  # operators.py (A3)

# ast_nodes.py (A4)
Node = Number | UnaryOp | BinaryOp | Call | Constant

# parser.py (A4)
def parse(tokens: list[Token], registry: OperatorRegistry, *, max_depth: int) -> Node: ...

# numeric.py (A5)
def build_context(precision: int, rounding: str) -> decimal.Context: ...
def format_result(value: Decimal) -> str: ...

# state.py (A6)
class SessionState:
    history: list[HistoryEntry]
    ans: Decimal | None
    memory: Decimal
    def record(self, expression: str, result: Decimal, precision: int, rounding: str) -> None: ...
    def undo(self) -> HistoryEntry | None: ...
    def repeat_expression(self) -> str | None: ...
    def memory_add(self, value: Decimal) -> None: ...
    def memory_subtract(self, value: Decimal) -> None: ...

# evaluator.py (A5)
def evaluate(
    node: Node,
    registry: OperatorRegistry,
    state: SessionState,
    context: decimal.Context,
) -> Decimal: ...

# cli.py (A7)
def main(argv: Sequence[str] | None = None) -> int: ...
```

Reglas de contrato:

- A3 congela `OperatorRegistry` antes de que A2 escriba el tokenizador y antes de que A4 escriba el parser. `get(symbol, kind=None)` distingue infijo de prefijo cuando comparten símbolo.
- A6 congela `SessionState` antes de que A5 implemente `evaluate` y antes de que A7 lo use.
- A4 congela `Node` antes de que A5 implemente el evaluador.
- `evaluate` recibe el contexto ya construido; no crea uno propio, para que la configuración de la CLI sea la única fuente.
- Los errores se propagan como `CalcError`; ninguna capa imprime ni llama a `sys.exit` salvo `cli.py`/`__main__.py`.

## 5. Detalle por agente

### A0 · Coordinador y arquitecto

**Misión.** Mantener la coherencia entre `docs/`, contratos y código; integrar ramas en orden; ejecutar T-24.

**Responsabilidades.**

- Revisar y aprobar los contratos de la sección 4 antes de que los dependientes empiecen.
- Integrar ramas en el orden de la sección 7 y ejecutar la suite completa tras cada merge.
- Resolver conflictos de propiedad de archivos y arbitrar desviaciones.
- Ejecutar el guion de humo de T-24 en terminal real, actualizar `docs/` si hubo cambios y etiquetar `v0.1.0`.
- No escribir lógica de producción salvo correcciones de integración mínimas, coordinadas con el dueño.

**Entrada.** Repositorio con documentación y plan. **Salida.** `main` integrada, release `v0.1.0`, documentación coherente.

---

### A1 · Infraestructura

**Misión.** Dejar un proyecto instalable con uv, con herramientas y esqueleto, antes de que nadie escriba lógica.

**Tareas.**

- **T-01:** ejecutar `uv init --lib --name calculator --vcs none --no-workspace --python 3.11 --description "Calculadora de expresiones aritméticas por consola" .`; añadir herramientas con `uv add --dev pytest ruff`; completar en `pyproject.toml` solo el script `calc`, la configuración de Ruff y la de pytest.
- **T-02:** sustituir el ejemplo `hello()` del `__init__.py` generado por `__version__`; añadir `__main__.py` con `SystemExit(main())` y `cli.py` con un `main` stub que devuelva 0.
- **T-03:** ejecutar `uv sync`, `uv run ruff format --check .`, `uv run ruff check .`, `uv run pytest --collect-only` y `uv run python -m calculator`.

**Restricciones.** No crear a mano `pyproject.toml`, `.python-version`, `README.md`, `src/calculator/__init__.py`, `src/calculator/py.typed` ni `uv.lock`: los genera uv. No usar `pip`, `setuptools`, `python -m venv` ni entornos virtuales externos. No implementar aritmética en `cli.py`; el stub solo permite arrancar. No añadir dependencias de ejecución.

**Salida.** Proyecto gestionado por uv con `uv.lock`, `src/calculator/__init__.py` generado y ajustado, `python -m calculator` con código 0 y suite vacía ejecutable.

**Handoff.** Avisar a A2, A3, A4, A5, A6, A7 y A8 de que el entorno está listo. Entregar `pyproject.toml`, `uv.lock` y el stub de `cli.py`; indicar que la instalación y ejecución se hacen con `uv sync` y `uv run`.

---

### A2 · Léxico y errores

**Misión.** Construir la representación de errores, tokens y el tokenizador, con posiciones exactas.

**Tareas.**

- **T-04:** jerarquía `CalcError` y `ExitCode` con `render(source)` y caret.
- **T-05:** `TokenKind` y `Token` inmutables.
- **T-08:** `tokenize` con números, identificadores, operadores del registro, paréntesis, comas, comandos y `EOF`; errores léxicos con columna.

**Restricciones.** No implementar parser ni evaluación. No hardcodear la lista de operadores: consultar `registry.symbols()`. No capturar excepciones ajenas.

**Entrada.** T-04 y T-05 pueden empezar tras T-02. T-08 espera a que A3 entregue T-06.

**Salida.** `errors.py`, `tokens.py`, `tokenizer.py` y sus pruebas; matriz de T-08 cubierta.

**Handoff.**

- A A4: lista de tokens, contrato de `tokenize`, posición de `EOF`.
- A A7: comportamiento de `COMMAND` con `allow_command=True/False` y mensajes de error.

---

### A3 · Registro y operadores

**Misión.** Entregar el registro extensible y los operadores integrados. Es el primer contrato que consumen A2 y A4, así que su prioridad es alta.

**Tareas.**

- **T-06:** `Associativity`, `OperatorKind`, `OperatorSpec`, `OperatorRegistry` con validaciones y `RegistryError`.
- **T-07:** `build_registry()` con `+ - * / % ^`, prefijos `+ -`, funciones `abs`, `max`, `min` y la semántica de módulo (`decimal_modulo`) y potencia (`guarded_power`).

**Restricciones.** Las funciones de operador no capturan excepciones de `Decimal`; las traducirá A5. `decimal_modulo` y `guarded_power` lanzan `CalcError` con `position=None`; A5 completa la posición. No registrar `//`, `sqrt` ni funciones de usuario en v1; se reservan para la prueba de extensión.

**Entrada.** T-04 (errores) y T-02.

**Salida.** `registry.py`, `operators.py` y pruebas; API congelada de la sección 4.

**Handoff.**

- A A2: `symbols()` ordenado por longitud y símbolos registrados.
- A A4: `get(symbol, kind)`, precedencias, asociatividad y aridades; usar `kind=SYMBOLIC_PREFIX` para el unario.
- A A5: `build_registry()`, semántica de cada operador y errores sin posición de `decimal_modulo`/`guarded_power`.

---

### A4 · AST y parser

**Misión.** Convertir tokens en AST con precedencia, asociatividad, llamadas y errores posicionales.

**Tareas.**

- **T-09:** nodos `Number`, `UnaryOp`, `BinaryOp`, `Call`, `Constant` y alias `Node`.
- **T-10:** `parse` por precedence climbing dirigido por el registro, paréntesis, llamadas variádicas, límite de profundidad.
- **T-11:** suite de estructura y errores.

**Restricciones.** No evaluar durante el parseo. No codificar precedencias: consultarlas al registro. No tocar `tokenizer.py` ni `registry.py`. Los identificadores desconocidos se representan como `Constant` y fallan en evaluación, como fija el diseño.

**Entrada.** T-09 tras T-05; T-10 tras T-07 y T-08.

**Salida.** `ast_nodes.py`, `parser.py` y pruebas; AST estable para A5.

**Handoff.**

- A A5: forma exacta de cada nodo y posición asociada.
- A A7: errores de sintaxis y columnas; casos `EOF`.

---

### A5 · Núcleo numérico y evaluador

**Misión.** Implementar el contexto decimal, el formato, la comprobación de finitud y el recorrido del AST. La semántica de módulo y potencia pertenece a A3.

**Tareas.**

- **T-12:** `build_context`, validación de precisión/redondeo, `ensure_finite`, `format_result`.
- **T-13:** `evaluate` con `localcontext`, constantes `ANS`/`MEM`, captura de `CalcError` para completar la posición con `with_position`, y traducción de excepciones de `decimal` a errores propios.
- **T-14:** suite de exactitud, redondeo, errores y generativa con semilla fija.

**Restricciones.** No usar `float`. No mutar el contexto global. No imprimir resultados ni decidir códigos de salida. No reimplementar el parser.

**Entrada.** T-12 tras T-04; T-13 tras T-07, T-10, T-12 y la interfaz de T-15; T-14 tras T-13.

**Salida.** `numeric.py`, `evaluator.py` y pruebas; evaluación estable para A7.

**Handoff.**

- A A7: firma de `evaluate`, semántica de `ANS`/`MEM`, errores con posición.
- A A8: casos de error y límites para la prueba E2E.

---

### A6 · Estado de sesión

**Misión.** Implementar historial, `ANS`, memoria y deshacer, sin persistencia.

**Tareas.**

- **T-15:** `HistoryEntry`, `SessionState`, `record`, `undo`, `repeat_expression`, `memory_add`, `memory_subtract`, `history_view`.
- **T-16:** pruebas de interacción historial/`ANS`/memoria.

**Restricciones.** No evaluar expresiones ni acceder a archivos. No acoplar la CLI. `undo` restaura `ANS` y no toca memoria.

**Entrada.** T-04 y T-02.

**Salida.** `state.py` y pruebas; interfaz congelada de la sección 4.

**Handoff.**

- A A5: `ans` puede ser `None`; `memory` inicia en 0.
- A A7: métodos y semántica de vacío (`None`) para que la CLI decida el `UsageError`.
- A A8: secuencias de estado para pruebas de integración.

---

### A7 · CLI

**Misión.** Implementar la interfaz completa: modo no interactivo, modo interactivo, comandos, ayuda y códigos de salida.

**Tareas.**

- **T-17:** `argparse`, flags, validaciones, pipeline, salida/errores, códigos 0–6, ruta no interactiva.
- **T-18:** pruebas parametrizadas de flags, salida y códigos.
- **T-19:** bucle interactivo con prompt, EOF, `Ctrl-C`, línea vacía y continuidad tras error.
- **T-20:** comandos `:help`, `:history`, `:repeat`, `:undo`, `:ans`, `:mem`, `:m+`, `:m-`, `:quit`.
- **T-21:** pruebas de sesión completa y de comandos.

**Restricciones.** Es el único dueño de `cli.py` desde T-17. No duplicar lógica de tokenizado/parseo/evaluación: orquestar las capas. No capturar `CalcError` fuera del punto único de la CLI. No dejar `print` de depuración.

**Entrada.** T-17 tras T-13 y T-15; el resto en secuencia.

**Salida.** `cli.py`, `tests/test_cli.py`, `tests/test_cli_interactive.py`, `tests/test_commands.py`; contrato de flags y comandos implementado.

**Handoff.**

- A A8: CLI lista para E2E y puerta de calidad.
- A A0: guion de humo y comportamiento real en terminal.

---

### A8 · Calidad y extensibilidad

**Misión.** Verificar que la extensión no requiere tocar el núcleo y ejecutar la puerta de calidad antes del cierre.

**Tareas.**

- **T-22:** prueba E2E con `//` y `pow2(x)` registrados desde la API pública; conflicto de registro.
- **T-23:** `uv run ruff format --check`, `uv run ruff check`, `uv run pytest`, cobertura ≥ 90 % con `uv run --with coverage`, búsqueda de `eval/exec/compile`, revisión de `except Exception: pass`, contexto global de `decimal`, tabla de códigos.

**Restricciones.** No corregir producción por su cuenta: si encuentra un fallo, abre una incidencia para el agente dueño y espera la corrección. Solo puede tocar `tests/test_extension.py`, `tests/conftest.py` y configuración de cobertura acordada con A1.

**Entrada.** T-22 tras T-08, T-10 y T-13; T-23 tras T-21.

**Salida.** Prueba E2E, informe de calidad y lista de bloqueos resueltos.

**Handoff.** A A0: informe con comandos ejecutados, cobertura y riesgos residuales.

---

## 6. Propiedad de archivos

| Archivo o directorio | Dueño | Regla |
|---|---|---|
| `pyproject.toml` | A1 | Generado por uv; A1 solo añade script y configuración de herramientas |
| `uv.lock`, `.python-version`, `README.md`, `src/calculator/py.typed` | A1 | Artefactos de uv; no recrearlos a mano |
| `src/calculator/__init__.py`, `__main__.py` | A1 | Solo A1 tras T-02 |
| `src/calculator/cli.py` | A1 hasta T-02; A7 desde T-17 | Sin ediciones simultáneas |
| `src/calculator/errors.py`, `tokens.py`, `tokenizer.py` | A2 | — |
| `src/calculator/registry.py`, `operators.py` | A3 | — |
| `src/calculator/ast_nodes.py`, `parser.py` | A4 | — |
| `src/calculator/numeric.py`, `evaluator.py` | A5 | — |
| `src/calculator/state.py` | A6 | — |
| `tests/test_errors.py`, `test_tokens.py`, `test_tokenizer.py` | A2 | — |
| `tests/test_registry.py`, `test_operators.py` | A3 | — |
| `tests/test_ast_nodes.py`, `test_parser.py` | A4 | — |
| `tests/test_numeric.py`, `test_evaluator.py` | A5 | — |
| `tests/test_state.py` | A6 | — |
| `tests/test_cli*.py`, `test_commands.py` | A7 | — |
| `tests/test_extension.py`, `tests/conftest.py` | A8 | `conftest.py` solo si es imprescindible |
| `docs/` | A0 | Cualquier agente propone, A0 aplica |
| `features/` | A0 | El plan no se reescribe durante la ejecución |

## 7. Handoffs y puertas de integración

| Puerta | Cuándo | Entrega | Consumidores | Criterio de aceptación |
|---|---|---|---|---|
| **H1** | Tras T-03 | Proyecto uv y stub | Todos | `uv sync`, `uv run pytest --collect-only`, `uv run ruff check`, `uv run python -c "import calculator"` |
| **H2** | Tras T-06 | API de registro | A2, A4, A5 | `register/get/symbols/named` con pruebas verdes |
| **H3** | Tras T-08 | Tokenizador | A4, A7 | Matriz de T-08 y `EOF` correcto |
| **H4** | Tras T-10 | AST y parser | A5 | Matriz de T-10 y `InputLimitError` |
| **H5** | Tras T-15 | Estado de sesión | A5, A7 | `ans`, `memory`, `undo` y vacío con `None` |
| **H6** | Tras T-13 | Evaluador | A7, A8 | Matriz de evaluación y errores con posición |
| **H7** | Tras T-21 | CLI completa | A8, A0 | Flags, comandos y códigos 0–6 probados |
| **H8** | Tras T-23 | Informe de calidad | A0 | Cobertura ≥ 90 %, lint limpio, sin `eval/exec/compile` |
| **H9** | Tras T-24 | Release | — | Guion de humo sin incidencias y `v0.1.0` |

Orden de integración en `main`:

1. A1 (`chore/bootstrap`).
2. A3 (`feat/registry`), porque desbloquea a A2 y A4.
3. A2 (`feat/lexer`).
4. A6 (`feat/state`), que puede integrarse en paralelo lógico con A2.
5. A4 (`feat/parser`).
6. A5 (`feat/evaluator`).
7. A7 (`feat/cli`).
8. A8 (`test/quality`).
9. A0 (cierre y tag).

Regla de merge: cada rama debe estar rebasada sobre `main`, con `uv.lock` actualizado y la suite completa en verde. A0 ejecuta `uv sync`, `uv run pytest` y `uv run ruff check` tras cada merge; si falla, rechaza la rama y avisa al dueño.

## 8. Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| A7 es cuello de botella (5 tareas) | Retrasa H7 y la calidad | A7 empieza T-17 en cuanto H6 está listo; A8 prepara T-22 mientras tanto |
| Deriva de contratos entre agentes | Retrabajo y conflictos | Contratos de sección 4 congelados; cambios solo con A0 y actualización de `docs/` |
| A2 espera a A3 por `symbols()` | Bloqueo del tokenizador | A3 prioriza T-06 sobre T-07 y entrega H2 en cuanto termina |
| A5 espera parser y estado | Bloqueo del evaluador | A5 adelanta T-12; usa un doble de estado si H5 aún no llega, y sustituye por la interfaz real en T-13 |
| Conflictos en `cli.py` | Merges rotos | A1 solo crea el stub; A7 es el único dueño desde T-17 |
| Duplicar archivos que genera uv | Configuración divergente y lock desincronizado | A1 es el único dueño de T-01; usar `uv init`, `uv add` y `uv sync`, nunca escribir `uv.lock` a mano |
| Cobertura insuficiente al final | Bloquea el cierre | Cada agente cubre ≥ 90 % de sus módulos; A8 mide en H8 |
| Fechas del cronograma | Expectativas irreales | Son ilustrativas y de esfuerzo; las puertas H1–H9 son el compromiso real |

## 9. Instrucciones de arranque para cada agente

Plantilla que debe recibir cada sesión:

```
Eres el agente <AX> (<rol>).
Lee, en este orden: AGENTS.md, docs/*.md, features/1-plan-implementacion-inicial.md
y la sección 5 de features/1-delegacion-agentes-inicial.md correspondiente a <AX>.
Tu rama es <rama>. Tus tareas son <T-XX...>.
Respeta los contratos de la sección 4 y la propiedad de archivos de la sección 6.
No hagas merge a main. Entrega commits Conventional Commits y una nota de handoff
con: qué quedó listo, qué pruebas ejecutaste, qué supuestos usaste y qué necesita
el siguiente agente.
```

## 10. Seguimiento

| Agente | Tareas | Estado | Puerta |
|---|---|---|---|
| A1 | T-01–T-03 | Completado | H1 |
| A3 | T-06–T-07 | Completado | H2 |
| A2 | T-04–T-05, T-08 | Completado | H3 |
| A6 | T-15–T-16 | Completado | H5 |
| A4 | T-09–T-11 | Completado | H4 |
| A5 | T-12–T-14 | Completado | H6 |
| A7 | T-17–T-21 | Completado | H7 |
| A8 | T-22–T-23 | Completado | H8 |
| A0 | T-24 | Completado | H9 |

## 11. Cronograma de agentes

Calendario ilustrativo de esfuerzo; las fechas incluyen fines de semana y no representan compromisos, solo el orden y el solapamiento previsto.

```mermaid
gantt
    title Delegación por agentes — calculadora por consola
    dateFormat  YYYY-MM-DD
    axisFormat  %d/%m
    todayMarker off

    section A1 Infraestructura
    T-01 Empaquetado             :a1t1, 2026-12-01, 1d
    T-02 Esqueleto               :a1t2, 2026-12-02, 1d
    T-03 Verificación            :a1t3, 2026-12-03, 1d

    section A3 Registro
    T-06 Registro y API          :a3t1, 2026-12-03, 2d
    T-07 Operadores integrados   :a3t2, 2026-12-05, 1d

    section A2 Léxico y errores
    T-04 Errores y códigos       :a2t1, 2026-12-03, 2d
    T-05 Modelo de tokens        :a2t2, 2026-12-05, 1d
    T-08 Tokenizador             :a2t3, 2026-12-08, 2d

    section A6 Estado
    T-15 Estado de sesión        :a6t1, 2026-12-04, 2d
    T-16 Pruebas de estado       :a6t2, 2026-12-08, 1d

    section A4 Parser
    T-09 AST                     :a4t1, 2026-12-05, 1d
    T-10 Parser                  :a4t2, 2026-12-08, 3d
    T-11 Pruebas del parser      :a4t3, 2026-12-11, 1d

    section A5 Núcleo numérico
    T-12 Utilidades numéricas    :a5t1, 2026-12-04, 2d
    T-13 Evaluador               :a5t2, 2026-12-10, 2d
    T-14 Pruebas numéricas       :a5t3, 2026-12-14, 1d

    section A7 CLI
    T-17 Modo no interactivo     :a7t1, 2026-12-12, 1d
    T-18 Pruebas CLI             :a7t2, 2026-12-14, 1d
    T-19 Modo interactivo        :a7t3, 2026-12-15, 1d
    T-20 Comandos                :a7t4, 2026-12-16, 1d
    T-21 Pruebas interactivas    :a7t5, 2026-12-17, 1d

    section A8 Calidad
    T-22 Extensión E2E           :a8t1, 2026-12-14, 1d
    T-23 Puerta de calidad       :a8t2, 2026-12-18, 1d

    section A0 Coordinación
    Supervisión y desbloqueos    :a0t1, 2026-12-01, 21d
    Revisión de contratos        :a0t2, 2026-12-04, 1d
    Checkpoint de integración    :a0t3, 2026-12-11, 1d
    T-24 Cierre y release        :a0t4, 2026-12-21, 1d

    section Hitos
    H1 Bootstrap listo           :milestone, m1, 2026-12-03, 0d
    H2 API de registro           :milestone, m2, 2026-12-05, 0d
    H3 Lexer listo               :milestone, m3, 2026-12-09, 0d
    H4 Parser listo              :milestone, m4, 2026-12-11, 0d
    H5 Estado listo              :milestone, m5, 2026-12-09, 0d
    H6 Evaluador listo           :milestone, m6, 2026-12-12, 0d
    H7 CLI lista                 :milestone, m7, 2026-12-17, 0d
    H8 QA aprobada               :milestone, m8, 2026-12-18, 0d
    H9 Release v0.1.0            :milestone, m9, 2026-12-21, 0d
```
