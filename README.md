# Diálogos Organizados — prototipo del algoritmo (DEE-DO's-DA)

Prototipo mínimo que implementa **únicamente** el algoritmo de "Diálogos
Organizados" (DO's) descrito en la sección **2.6.4 "Mecanismo para
realizar DO's"** de la Tesis *DEE-DO's-DA*: dado un grupo de `n`
jugadores, genera ronda a ronda la **Matriz de Diálogos** (quién dialoga
con quién) buscando minimizar la formación de "polos" ideológicos.

## Alcance de este prototipo

A pedido explícito, **no** incluye (a diferencia de la idea original de
servicio completo):

- Autenticación con Google / gestión de usuarios.
- Creación de proyectos ni invitaciones por correo.
- Integración con Google Calendar o Google Meet.
- Transcripción y análisis con IA de las conversaciones (Rompecabezas de
  Conocimiento / de Proyecto).

Es, deliberadamente, solo el motor algorítmico + una API para consumirlo
+ una UI mínima para probarlo. El resto queda como trabajo futuro (ver
"Cómo seguiría" al final).

## Estructura

```
app/
  algorithm.py   # el algoritmo en sí (única pieza "de negocio" real)
  models.py      # esquemas Pydantic de la API
  main.py        # FastAPI: expone el algoritmo por HTTP
static/
  index.html     # UI mínima (sin build step) para generar y visualizar
tests/
  test_algorithm.py
```

## Cómo correrlo

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Abrir `http://localhost:8000` para la UI, o `http://localhost:8000/docs`
para la documentación interactiva (Swagger) de la API.

Correr los tests:

```bash
pytest tests/ -v
```

## El algoritmo, en resumen

1. **Diagrama de Diálogos**: cada diálogo entre dos jugadores en una
   ronda es una arista. Cada ronda que pasa, toda arista existente se
   "engrosa" una unidad (línea simple → doble → triple…). El grosor de
   una arista creada en la ronda `r`, visto desde la ronda `R`, es
   `R - r + 1`.
2. **Camino y distancia ideológica**: un camino entre dos jugadores es
   la secuencia de grosores de las aristas que los conectan. La
   distancia ideológica es la del camino más corto, comparando caminos
   con las **Reglas de Precedencia** (Tablas 4, 5 y 6 del documento),
   implementadas en `compare_paths()`.
3. **Selección de pareja por ronda**: iterativamente se identifica, para
   cada jugador sin pareja, su compañero disponible más lejano
   ideológicamente, y de todos esos candidatos se fija la pareja
   globalmente más lejana; se repite hasta emparejar a todo el grupo
   (sección 2.6.4.1.2).
4. **Número de rondas por defecto**: el par más cercano (mayor o igual)
   al número de integrantes, menos 1 — la recomendación explícita del
   documento.

## Desviaciones y simplificaciones respecto al texto (documentadas)

El documento es una tesis de 2004, no una especificación de software; al
llevarla a código hubo que resolver algunas ambigüedades. Se optó
siempre por la interpretación más fiel a la *intención* declarada del
autor (evitar polarización, cubrir a todo el grupo), no por la lectura
más literal cuando esta producía resultados contraintuitivos:

- **Comparación de caminos de distinta longitud.** El texto define las
  Tablas 4-6 explícitamente para caminos "con el mismo número de pasos",
  y para caminos de longitud distinta remite a una descomposición
  recursiva que, aplicada literalmente, puede hacer que un camino
  indirecto muy largo "gane" (parezca más cercano) que un contacto
  directo reciente — un resultado que contradice el propósito del
  algoritmo. Este prototipo usa en su lugar: **número de saltos primero**
  (menos personas intermedias = más cercano), y entre caminos con igual
  número de saltos, las Reglas de Precedencia tal como están definidas.
  Ver el comentario en `_compute_distances_from()`.
- **Preferencia dura por parejas nunca antes emparejadas.** La tesis
  insiste en que "es necesario reunirse periódicamente con TODOS los
  integrantes del grupo". El heurístico voraz de distancia por sí solo
  no lo garantiza, así que se añadió una preferencia explícita: mientras
  un jugador tenga alguna pareja posible con quien nunca ha dialogado,
  se prioriza esa opción sobre repetir una pareja ya vista.
- **No es un algoritmo de emparejamiento óptimo.** Sigue siendo un
  heurístico voraz (como el propio documento, que resuelve empates "de
  forma arbitraria" en su ejemplo de la Tabla 11). Para grupos pares
  suele lograr cobertura del 100% de las parejas posibles en `n-1`
  rondas (igual que el ejemplo de 8 jugadores del documento, Tabla 3);
  para grupos impares o ciertos tamaños puede quedar algo por debajo.
  Está cubierto por tests (`test_high_round_robin_coverage_for_even_group`).
- **Estado de Individuo (EI).** La regla de precedencia por EI descrita
  en el texto (2.6.4.1.1.1, párrafo final) es informal. Se implementó
  como una prioridad de agrupamiento simple: se prioriza emparejar a
  quienes tengan el EI conjunto más alto antes de aplicar la regla de
  distancia. Es una aproximación razonable, no una traducción literal.
- **Grupos impares.** No está resuelto explícitamente en el documento.
  El jugador que queda sin pareja en una ronda se marca como "descansa"
  (`partner: null`).

## Ejemplo de uso de la API

```bash
curl -X POST http://localhost:8000/api/dialogos-organizados/matriz \
  -H "Content-Type: application/json" \
  -d '{
        "n_jugadores": 8,
        "estados_individuo": {"1": 2, "2": 2},
        "nombres": {"1": "Tatiana", "2": "Fritz", "3": "Franz", "4": "Cristina"}
      }'
```

Respuesta (resumida):

```json
{
  "n_jugadores": 8,
  "num_rondas": 7,
  "rondas": [ {"1": 2, "2": 1, "3": 4, ...}, ... ],
  "matriz": [[2,1,4,3,6,5,8,7], ...],
  "cobertura": {"parejas_posibles": 28, "parejas_realizadas": 28, "cobertura_pct": 100.0}
}
```

## Cómo seguiría (fuera de este prototipo)

Si más adelante quieres construir el servicio completo descrito
originalmente, este motor (`app/algorithm.py`) queda listo para
enchufarse a:

- Auth: Google OAuth (`Authlib` o `google-auth`) + tabla `usuarios`.
- Proyectos + invitaciones: tabla `proyectos`, `miembros`, envío de
  invitaciones por correo (SendGrid/SES) con un token de vinculación.
- Calendar/Meet: `google-api-python-client` para crear eventos con
  `conferenceData` (genera el link de Meet automáticamente) usando las
  parejas que devuelve este motor.
- Análisis de las reuniones: transcripción (Google Meet API / Speech-to-
  Text) + un modelo de lenguaje (p. ej. la API de Anthropic) para extraer
  elementos comunes y nuevos entre rondas — el equivalente digital del
  "Rompecabezas de Conocimiento/Proyecto" del documento.

Cada uno de esos puntos es, en sí mismo, un proyecto no trivial (sobre
todo el análisis con IA de la evolución de ideas entre rondas), por lo
que conviene abordarlos como incrementos separados sobre esta base.
