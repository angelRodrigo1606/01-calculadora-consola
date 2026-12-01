# 1. Calculadora por consola

## Contexto

Necesito una calculadora de terminal que no se limite a sumar dos números: debe evaluar expresiones aritméticas completas escritas por el usuario, respetando precedencia de operadores, paréntesis, números negativos y decimales. El programa debe solicitar la expresión, mostrar el resultado y preguntar si se desea continuar o salir.

## Requisitos

- Implementar un analizador propio (tokenizador y parser); queda prohibido usar `eval`, `exec` o librerías que evalúen cadenas.
- Soportar suma, resta, multiplicación, división, potencia, módulo y operador unario; los errores de sintaxis deben indicar posición y causa.
- Usar aritmética decimal exacta para evitar errores de coma flotante (`0.1 + 0.2` debe dar `0.3`), con una política de redondeo configurable.
- Controlar división entre cero, desbordamiento, expresiones incompletas y entradas no numéricas sin terminar el programa de forma abrupta.
- Mantener un historial de operaciones con posibilidad de consultar, repetir y deshacer la última; incluir memoria (`ANS`, `M+`, `M-`).
- Ofrecer un modo interactivo y otro no interactivo (recibir la expresión por argumento y devolver el resultado con códigos de salida distintos según el tipo de error).
- Permitir añadir nuevas operaciones mediante un registro de operadores, sin modificar el núcleo del evaluador.

## Decisiones técnicas a justificar

Elección entre parser recursivo y algoritmo shunting-yard; modelo de tokens y errores; representación numérica y redondeo; diseño del estado e historial; estrategia de extensibilidad; pruebas unitarias de precedencia, asociatividad y casos límite.
