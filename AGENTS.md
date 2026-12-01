# AGENTS.md

## Documentación obligatoria

Antes de escribir o modificar código, lee todos los archivos de `docs/`:

- `docs/objetivo.md`
- `docs/stack.md`
- `docs/requerimientos-funcionales.md`
- `docs/requerimientos-no-funcionales.md`
- `docs/diseno-tecnico.md`

Los documentos de `docs/` son la fuente de verdad del alcance y las decisiones técnicas. Si el código y la documentación entran en conflicto, detente y pregunta antes de asumir.

## Reglas de Python

- Python 3.11 o superior.
- Solo biblioteca estándar en ejecución. Las herramientas de desarrollo se declaran en el grupo `dev` con `uv add --dev` (pytest, Ruff y, si se adopta, cobertura); ninguna se usa en runtime.
- Gestiona el entorno con uv (`uv sync`, `uv run`); no uses `pip` ni entornos virtuales externos.
- Prohibido `eval`, `exec`, `compile` sobre entrada del usuario y cualquier librería que evalúe cadenas.
- Usa anotaciones de tipo en funciones y estructuras públicas.
- Nombres de variables, funciones y clases en inglés; docstrings y comentarios en español.
- Formato y lint con **Ruff**: `uv run ruff format` y `uv run ruff check`, longitud de línea 100.
- No dejes código muerto, imports sin usar ni `print` de depuración.
- No silencies errores con `except Exception: pass`; captura excepciones concretas y propaga o informa con contexto.
- Mantén la separación por capas descrita en los requerimientos: tokenizador, parser, evaluador, registro de operadores, estado/historial y CLI no deben mezclarse.

## Punto de retorno antes de escribir código

Antes de generar o modificar cualquier código, verifica que exista un commit al que puedas regresar si lo creado no satisface lo solicitado. Si no existe un punto de retorno seguro, créalo antes de proceder: por ejemplo, un commit de respaldo de los archivos actuales o una rama temporal (`backup/...`).

No empieces a escribir código sobre un árbol de trabajo con cambios sin confirmar ni sobre un repositorio sin historial. Si el repositorio no está inicializado, pregunta si debes ejecutar `git init` antes de continuar.

## Estructura de commits

Todo commit debe seguir **Conventional Commits** con esta forma:

```
<tipo>(<alcance>): <descripción>

<cuerpo opcional>

<footer opcional>
```

- **Tipo** (obligatorio, minúsculas): `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `perf`, `build`, `ci`, `revert`.
- **Alcance** (opcional, minúsculas): módulo o capa afectada, por ejemplo `parser`, `tokenizer`, `cli`, `history`, `docs`.
- **Descripción** (obligatoria): en imperativo y minúsculas, sin punto final, máximo ~72 caracteres. Debe decir qué hace el commit, no cómo lo hace.
- **Cuerpo** (opcional): explica el qué y el por qué, no el cómo. Separado de la descripción por una línea en blanco y ajustado a ~72 caracteres.
- **Footer** (opcional): referencias a issues (`Refs: #12`, `Closes: #34`), cambios incompatibles (`BREAKING CHANGE: ...`) o coautoría (`Co-authored-by: ...`).

Ejemplo:

```
feat(parser): añade potencia con asociatividad derecha

El parser trataba `^` como una multiplicación más, por lo que
expresiones como `2^3^2` daban un resultado incorrecto. Se
registra como operador binario con precedencia superior al unario
y asociatividad derecha.

Refs: #12
```
