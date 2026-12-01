# Requerimientos no funcionales

## Restricciones de diseño

- **RNF-01 — Sin evaluación dinámica.** El código no debe usar `eval`, `exec`, `compile` sobre entrada del usuario ni librerías de evaluación de expresiones. Todo el análisis es propio.
- **RNF-02 — Dependencias mínimas.** En ejecución solo se usa la biblioteca estándar de Python (`decimal`, `argparse`, `dataclasses`, `enum`, `re`, `sys`). Las herramientas de desarrollo se declaran en el grupo `dev` y se gestionan con uv: `pytest` para pruebas, `Ruff` para formato y lint y, si se adopta, `coverage`/`pytest-cov` para cobertura. Ninguna se usa en tiempo de ejecución. Los casos generativos pueden usar módulos estándar como `random`.
- **RNF-03 — Versión de Python.** El proyecto debe funcionar en Python 3.11 o superior, sin APIs obsoletas ni dependencias nativas.

## Corrección y fiabilidad

- **RNF-04 — Exactitud decimal.** Los resultados deben calcularse con `decimal.Decimal` y un contexto local que no altere el contexto global del proceso; la salida no debe introducir artefactos de coma flotante.
- **RNF-05 — Errores controlados.** Ninguna entrada del usuario debe producir un traceback no controlado: todos los fallos se traducen a mensajes con posición, causa y código de salida.
- **RNF-06 — Determinismo.** La misma expresión, precisión y modo de redondeo deben producir siempre el mismo resultado y el mismo mensaje de error.
- **RNF-07 — Límites de recursión y tamaño.** Debe existir un límite documentado y configurable de longitud de expresión y profundidad de anidamiento para evitar desbordamientos de pila y consumos desmedidos.

## Rendimiento

- **RNF-08 — Latencia.** La evaluación de una expresión típica (menos de 200 caracteres) debe completarse en menos de 50 ms en hardware de escritorio, incluido el arranque del proceso no interactivo.
- **RNF-09 — Complejidad.** El tokenizado y el parseo deben ser de tiempo lineal respecto a la longitud de la entrada; el historial debe consultarse sin recorrer estructuras innecesarias.

## Usabilidad

- **RNF-10 — Mensajes claros.** Los errores deben estar en español, indicar la posición exacta (columna y fragmento señalado) y explicar la causa en una frase comprensible.
- **RNF-11 — Salida legible.** Los resultados numéricos deben mostrarse sin ceros finales innecesarios ni notación científica salvo que el valor lo requiera, respetando la precisión configurada.
- **RNF-12 — Ayuda integrada.** Debe existir una ayuda (`--help` y comando de ayuda en modo interactivo) que documente operadores, comandos, flags y códigos de salida.

## Mantenibilidad y pruebas

- **RNF-13 — Separación por capas.** El código debe separar tokenizador, parser, evaluador, registro de operadores, estado/historial y capa CLI, con dependencias en un solo sentido.
- **RNF-14 — Tipado y documentación.** Las funciones y estructuras públicas deben tener anotaciones de tipo y docstrings. No se exige una herramienta de verificación de tipos como dependencia; si en el futuro se adopta una (`mypy`, `pyright`), se declarará como dependencia de desarrollo en `stack.md`.
- **RNF-15 — Cobertura de pruebas.** Deben existir pruebas unitarias de precedencia, asociatividad, unarios, decimales, errores con posición, historial/memoria, modos de ejecución, códigos de salida y extensión del registro, incluyendo casos límite.
- **RNF-16 — Estilo consistente.** El código debe seguir un formato automatizado (por ejemplo, `ruff`/`black`) y un lint sin errores, aunque estas herramientas sean de desarrollo.

## Portabilidad y seguridad

- **RNF-17 — Portabilidad.** Debe ejecutarse en Linux, macOS y Windows con terminal UTF-8, sin rutas ni supuestos específicos de plataforma.
- **RNF-18 — Sin efectos secundarios.** El programa no debe escribir archivos, modificar variables de entorno ni acceder a la red; historial y memoria son solo de sesión.
- **RNF-19 — Estabilidad de la interfaz.** Los nombres de flags, comandos y códigos de salida deben considerarse contrato público y documentarse antes de la implementación.

## Extensibilidad

- **RNF-20 — Bajo acoplamiento.** Añadir un operador nuevo no debe requerir cambios en tokenizador, parser ni evaluador; solo el registro y, si aplica, el mapeo de símbolos.
- **RNF-21 — Errores de extensión aislados.** Una definición inválida en el registro debe fallar al registrarse, con un mensaje claro, sin afectar operadores ya existentes.
