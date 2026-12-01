# Requerimientos funcionales

## Análisis de expresiones

- **RF-01 — Evaluación de expresiones completas.** El programa debe aceptar una expresión aritmética de longitud arbitraria (dentro de los límites definidos) y devolver su valor, no solo operaciones entre dos números.
- **RF-02 — Tokenizador propio.** La entrada debe convertirse en una secuencia de tokens (números, operadores, paréntesis y comandos) mediante un tokenizador implementado en el proyecto.
- **RF-03 — Parser propio.** La estructura de la expresión debe analizarse con un parser implementado en el proyecto. Queda prohibido `eval`, `exec` y cualquier librería que evalúe cadenas.
- **RF-04 — Operadores binarios.** Debe soportarse suma (`+`), resta (`-`), multiplicación (`*`), división (`/`), potencia (`^`) y módulo (`%`).
- **RF-05 — Operador unario.** Debe soportarse el signo unario (`+expr`, `-expr`), incluida su combinación con paréntesis y potencias, con la misma semántica que Python.
- **RF-06 — Paréntesis.** Debe permitirse agrupar con paréntesis anidados y detectar paréntesis desbalanceados indicando la posición.
- **RF-07 — Literales numéricos.** Debe aceptarse números enteros y decimales con punto (`0`, `42`, `3.14`, `.5`, `5.`), sin separadores de miles.
- **RF-08 — Precedencia y asociatividad.** La evaluación debe respetar la precedencia estándar: potencia (más alta), unario, multiplicación/división/módulo y suma/resta. La potencia asocia a la derecha (`2^3^2 = 512`), de modo que `-2^2 = -4`; el resto de operadores binarios asocian a la izquierda.
- **RF-09 — Semántica del módulo.** El resultado de `%` debe seguir el signo del divisor, igual que en Python: `-7 % 3 = 2` y `7 % -3 = -2`.
- **RF-10 — Aritmética decimal exacta.** Los cálculos deben usar aritmética decimal, de modo que `0.1 + 0.2` dé exactamente `0.3`.
- **RF-11 — Precisión y redondeo configurables.** La precisión y el modo de redondeo deben poder fijarse mediante flags de CLI (`--precision` y `--rounding`), con valores por defecto documentados (28 dígitos y `HALF_UP`).

## Manejo de errores

- **RF-12 — Errores de sintaxis con posición y causa.** Todo error de sintaxis debe informar la posición (columna/carácter) y la causa (por ejemplo, paréntesis sin cerrar, operador sin operando, token inesperado).
- **RF-13 — División y módulo entre cero.** Deben detectarse y reportarse como error controlado, sin terminar abruptamente.
- **RF-14 — Desbordamiento y resultados no representables.** Deben detectarse desbordamientos, resultados fuera del contexto decimal y operaciones sin resultado real (por ejemplo, potencias no enteras que exceden la precisión), informando el motivo.
- **RF-15 — Expresiones incompletas y entradas no numéricas.** Entradas como `1+`, `(2*` o texto arbitrario deben producir un error descriptivo, nunca una excepción no controlada ni el cierre del programa. Un identificador desconocido se reporta como constante indefinida (error aritmético, código 4), no como error de sintaxis.
- **RF-16 — Continuidad tras error.** En modo interactivo, un error debe mostrar el mensaje y volver al prompt sin perder el historial ni la memoria.

## Historial y memoria

- **RF-17 — Historial de operaciones.** Cada evaluación correcta debe registrarse en un historial de la sesión con la expresión original y su resultado.
- **RF-18 — Consultar historial.** Debe existir un comando para listar las operaciones del historial con su índice, expresión y resultado.
- **RF-19 — Repetir la última operación.** Debe existir un comando que vuelva a evaluar la última expresión registrada.
- **RF-20 — Deshacer la última operación.** Debe existir un comando que elimine la última entrada del historial y restablezca `ANS` al resultado anterior.
- **RF-21 — Memoria `ANS`.** `ANS` debe contener el resultado de la última evaluación correcta y poder usarse dentro de nuevas expresiones.
- **RF-22 — Memoria acumulativa `M+` y `M-`.** Debe existir una memoria independiente que se sume o reste con `M+`/`M-`, usando el resultado actual o una expresión, y pueda consultarse.
- **RF-23 — Alcance de historial y memoria.** Historial y memoria viven solo durante la sesión; no se persisten en disco.

## Modos de ejecución

- **RF-24 — Modo interactivo.** El programa debe solicitar la expresión, mostrar el resultado y volver a mostrar el prompt, lo que equivale a preguntar si se desea continuar: la sesión termina solo cuando el usuario lo decide (`:quit`, `:exit`, `:q` o fin de entrada).
- **RF-25 — Modo no interactivo.** Debe poder evaluarse una expresión recibida por argumento de línea de comandos y devolver el resultado por salida estándar.
- **RF-26 — Códigos de salida diferenciados.** El modo no interactivo debe devolver códigos de salida distintos según el resultado: éxito, error de sintaxis, error aritmético (división por cero, desbordamiento), error de uso/entrada y error de extensión.
- **RF-27 — Comandos de la sesión interactiva.** Debe ofrecerse una sintaxis de comandos para historial, repetir, deshacer, memoria y salida, sin ambigüedad con las expresiones aritméticas.

## Extensibilidad

- **RF-28 — Registro de operadores.** Debe existir un registro que asocie cada operador con su símbolo, aridad, precedencia, asociatividad y función de evaluación.
- **RF-29 — Nuevas operaciones sin tocar el núcleo.** Debe ser posible añadir operadores (por ejemplo, `//`, `max`, funciones) registrándolos, sin modificar el tokenizador, el parser ni el evaluador.
- **RF-30 — Validación del registro.** El registro debe rechazar definiciones inválidas (símbolo duplicado, precedencia no numérica, aridad no soportada) con un error claro.
