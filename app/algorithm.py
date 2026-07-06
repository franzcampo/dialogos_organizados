"""
Algoritmo de Diálogos Organizados (DO's)
=========================================

Implementación fiel al mecanismo descrito en la Tesis "DEE-DO's-DA"
(sección 2.6.4. "Mecanismo para realizar DO's"), que define cómo debe
organizarse, ronda a ronda, quién dialoga con quién dentro de un grupo,
de forma que se minimice la generación de "polos" ideológicos.

Conceptos clave del documento que se implementan aquí:

1. Cada diálogo entre dos jugadores en una ronda queda representado como
   una "línea" (arista) en el "Diagrama de Diálogos". Cada ronda que pasa,
   TODAS las líneas ya existentes se "engrosan" una unidad (línea simple ->
   doble -> triple ...). El grosor de una arista creada en la ronda `r`,
   visto desde la ronda `R` (R >= r), es `R - r + 1`.

2. Un "camino" (Ck(i,j)) entre dos jugadores es la secuencia ordenada de
   grosores de las líneas que conectan a un jugador amb otro, recorriendo
   el Diagrama de Diálogos.

3. La "distancia ideológica" entre dos jugadores es la del camino más
   corto entre ellos, determinada aplicando las Reglas de Precedencia
   (Tablas 4, 5 y 6 del documento) que comparan dos caminos cualesquiera.

4. En cada ronda, se identifica -para cada jugador sin pareja- el jugador
   restante ideológicamente más lejano, y de todos esos candidatos se
   selecciona la pareja con la mayor distancia; esa pareja se fija, se
   actualiza el grafo y se repite hasta emparejar a todos (algoritmo de
   la sección 2.6.4.1.2).

Simplificaciones documentadas del prototipo (ver README):
  * Los empates de distancia se resuelven de forma determinística (por
    índice de jugador), donde la tesis reconoce que ella misma resolvió
    un empate "de forma arbitraria".
  * El "Estado de Individuo" (EI), que en la tesis da precedencia a
    ciertos jugadores, se implementa como una prioridad de agrupamiento
    simple (mayor EI primero) antes de aplicar la regla de distancia.
  * Si el número de jugadores es impar, el jugador sin pareja en una
    ronda queda registrado con pareja `None` ("descansa" esa ronda).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Tuple

Path = Tuple[int, ...]  # secuencia de grosores de línea, desde el jugador origen


def _sign(x: int) -> int:
    return (x > 0) - (x < 0)


def compare_paths(p: Path, q: Path) -> int:
    """
    Compara dos caminos aplicando recursivamente las Reglas de Precedencia
    (Tablas 4, 5 y 6 de la sección 2.6.4.1.1.1 / 2.6.4.1.1.2 de la tesis).

    Devuelve -1 si p representa una distancia MENOR que q (más cercano
    ideológicamente), 0 si son equivalentes, y 1 si p es MAYOR (más lejano).

    Un camino de 0 pasos (tupla vacía) representa contacto directo
    inmediato y siempre es más corto que cualquier camino de 1+ pasos,
    tal como lo establece el documento.
    """
    if len(p) == 0 and len(q) == 0:
        return 0
    if len(p) == 0:
        return -1
    if len(q) == 0:
        return 1

    if len(p) == 1 and len(q) == 1:
        return _sign(p[0] - q[0])

    a, rest_p = p[0], p[1:]
    c, rest_q = q[0], q[1:]

    cmp_ac = _sign(a - c)
    cmp_rest = compare_paths(rest_p, rest_q)

    # Casos 1, 2, 3 (Tabla 4): a == c -> el orden lo da el resto del camino
    if cmp_ac == 0:
        return cmp_rest

    # Casos 4, 5 (Tabla 4): a < c y b <= d -> p < q
    if cmp_ac < 0 and cmp_rest <= 0:
        return -1

    # Casos 7, 9 (Tabla 4): a > c y b >= d -> p > q
    if cmp_ac > 0 and cmp_rest >= 0:
        return 1

    # Caso 6 (Tabla 5): a < c pero b > d -> "depende"
    if cmp_ac < 0 and cmp_rest > 0:
        cmp_a_vs_restp = compare_paths((a,), rest_p)  # a vs b
        cmp_c_vs_restq = compare_paths((c,), rest_q)  # c vs d
        if cmp_a_vs_restp < 0 and cmp_c_vs_restq < 0:
            return 1  # a<b, c<d -> p > q
        if cmp_a_vs_restp < 0 and cmp_c_vs_restq > 0:
            return -1  # a<b, c>d -> p < q
        if cmp_a_vs_restp > 0 and cmp_c_vs_restq > 0:
            return 1  # a>b, c>d -> p > q
        # combinaciones "no es posible" según la tesis; se usa un
        # desempate conservador (más lejano) para no romper el algoritmo.
        return 1

    # Caso 8 (Tabla 6): a > c pero b < d -> "depende"
    if cmp_ac > 0 and cmp_rest < 0:
        cmp_a_vs_restp = compare_paths((a,), rest_p)
        cmp_c_vs_restq = compare_paths((c,), rest_q)
        if cmp_a_vs_restp < 0 and cmp_c_vs_restq < 0:
            return -1  # a<b, c<d -> p < q
        if cmp_a_vs_restp > 0 and cmp_c_vs_restq < 0:
            return 1  # a>b, c<d -> p > q
        if cmp_a_vs_restp > 0 and cmp_c_vs_restq > 0:
            return -1  # a>b, c>d -> p < q
        return -1

    # No debería alcanzarse; desempate neutro.
    return 0


def compare_distance(d1: Optional[Path], d2: Optional[Path]) -> int:
    """
    Igual que compare_paths pero tratando `None` (sin camino conocido =
    "infinitamente lejos") como la distancia máxima posible.
    """
    if d1 is None and d2 is None:
        return 0
    if d1 is None:
        return 1
    if d2 is None:
        return -1
    return compare_paths(d1, d2)


@dataclass
class DialogosOrganizadosEngine:
    """
    Motor que genera, ronda a ronda, la Matriz de Diálogos para un grupo
    de `n` jugadores, siguiendo el algoritmo de la sección 2.6.4.1.2.
    """

    n: int
    estados_individuo: Dict[int, int] = field(default_factory=dict)
    # grafo: pareja de jugadores (frozenset) -> ronda en que se generó esa línea
    graph_edges: Dict[FrozenSet[int], int] = field(default_factory=dict)
    # historial de rondas ya jugadas: lista de dict jugador -> pareja (o None)
    history: List[Dict[int, Optional[int]]] = field(default_factory=list)
    # parejas que YA dialogaron alguna vez (para no repetir mientras haya
    # jugadores con quienes aún no se ha dialogado; ver 2.6.4. "es
    # necesario reunirse periódicamente con TODOS los integrantes").
    met_pairs: set = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.n < 2:
            raise ValueError("Se requieren al menos 2 jugadores.")

    # ------------------------------------------------------------------
    # Distancias
    # ------------------------------------------------------------------
    def _weight(self, created_round: int, current_round: int) -> int:
        """Grosor de una línea creada en `created_round`, visto en `current_round`."""
        return current_round - created_round + 1

    def _compute_distances_from(
        self, current_round: int
    ) -> Dict[int, Dict[int, Optional[Path]]]:
        """
        Calcula, para cada jugador origen, el camino más corto hacia cada
        uno de los demás jugadores usando el grafo de diálogos acumulado.

        Nota de diseño (desviación documentada respecto al texto): las
        Reglas de Precedencia (Tablas 4-6) están definidas por la tesis
        explícitamente para comparar caminos DEL MISMO número de pasos
        ("Las reglas de precedencia declaradas anteriormente son para
        caminos con el mismo número de pasos"). Para caminos de distinto
        número de pasos, en vez de aplicar la descomposición recursiva
        literal (que puede producir resultados contraintuitivos al
        comparar un contacto directo reciente con un camino indirecto
        muy largo), este prototipo usa la interpretación más robusta y
        consistente con la intención del documento: el número de saltos
        (personas intermedias) manda primero -menos saltos = menor
        distancia ideológica-, y ante caminos con igual número de saltos
        se aplican las Reglas de Precedencia (`compare_paths`) tal como
        fueron definidas.
        """
        adjacency: Dict[int, List[Tuple[int, int]]] = {p: [] for p in range(1, self.n + 1)}
        for pair, created in self.graph_edges.items():
            i, j = tuple(pair)
            w = self._weight(created, current_round)
            adjacency[i].append((j, w))
            adjacency[j].append((i, w))

        distances: Dict[int, Dict[int, Optional[Path]]] = {}
        for source in range(1, self.n + 1):
            dist_hops: Dict[int, Optional[int]] = {p: None for p in range(1, self.n + 1)}
            dist_path: Dict[int, Optional[Path]] = {p: None for p in range(1, self.n + 1)}
            dist_hops[source] = 0
            dist_path[source] = ()

            frontier = [source]
            visited = {source}
            while frontier:
                next_frontier: List[int] = []
                for u in frontier:
                    for v, w in adjacency[u]:
                        candidate_hops = dist_hops[u] + 1  # type: ignore[operator]
                        candidate_path = dist_path[u] + (w,)  # type: ignore[operator]
                        if dist_hops[v] is None or candidate_hops < dist_hops[v]:  # type: ignore[operator]
                            dist_hops[v] = candidate_hops
                            dist_path[v] = candidate_path
                            if v not in visited:
                                visited.add(v)
                                next_frontier.append(v)
                        elif candidate_hops == dist_hops[v]:
                            if compare_paths(candidate_path, dist_path[v]) < 0:  # type: ignore[arg-type]
                                dist_path[v] = candidate_path
                frontier = next_frontier

            distances[source] = dist_path
        return distances

    # ------------------------------------------------------------------
    # Prioridad por Estado de Individuo (regla de precedencia adicional)
    # ------------------------------------------------------------------
    def _estado(self, jugador: int) -> int:
        return self.estados_individuo.get(jugador, 0)

    def _priority_key(self, i: int, j: int) -> Tuple[int, int]:
        """
        Aproximación a la regla: "los jugadores con Estados de Individuo
        mayores tienen precedencia sobre los que están en un mismo estado,
        y sobre los de estado inferior". Se usa como criterio principal
        de ordenamiento antes que la distancia ideológica.
        """
        return (max(self._estado(i), self._estado(j)), self._estado(i) + self._estado(j))

    # ------------------------------------------------------------------
    # Emparejamiento de una ronda
    # ------------------------------------------------------------------
    def _pair_round(self, round_number: int) -> Dict[int, Optional[int]]:
        unpaired = set(range(1, self.n + 1))
        round_map: Dict[int, Optional[int]] = {}

        # Ronda 1 sin historial previo: todos están "infinitamente lejos"
        # entre sí; el documento indica que agruparlos simplemente en
        # parejas es una buena forma de comenzar.
        if round_number == 1 and not self.graph_edges:
            players = list(range(1, self.n + 1))
            while len(players) >= 2:
                a = players.pop(0)
                b = players.pop(0)
                round_map[a] = b
                round_map[b] = a
                self.graph_edges[frozenset({a, b})] = round_number
                self.met_pairs.add(frozenset({a, b}))
            if players:
                round_map[players[0]] = None
            return round_map

        while len(unpaired) >= 2:
            distances = self._compute_distances_from(round_number)

            best_pair: Optional[Tuple[int, int]] = None
            best_priority: Optional[Tuple[int, int]] = None
            best_distance: Optional[Path] = None

            for i in sorted(unpaired):
                candidates = [j for j in sorted(unpaired) if j != i]
                unmet_candidates = [
                    j for j in candidates if frozenset({i, j}) not in self.met_pairs
                ]
                pool = unmet_candidates or candidates

                best_j = None
                best_j_distance = None
                for j in pool:
                    d = distances[i][j]
                    if best_j_distance is None or compare_distance(d, best_j_distance) > 0:
                        best_j_distance = d
                        best_j = j
                if best_j is None:
                    continue

                priority = self._priority_key(i, best_j)
                candidate_pair = (min(i, best_j), max(i, best_j))

                if best_pair is None:
                    best_pair, best_priority, best_distance = (
                        candidate_pair,
                        priority,
                        best_j_distance,
                    )
                    continue

                # 1) precedencia por Estado de Individuo
                if priority > best_priority:
                    best_pair, best_priority, best_distance = (
                        candidate_pair,
                        priority,
                        best_j_distance,
                    )
                elif priority == best_priority:
                    # 2) a igual precedencia, gana la mayor distancia ideológica
                    cmp = compare_distance(best_j_distance, best_distance)
                    if cmp > 0:
                        best_pair, best_priority, best_distance = (
                            candidate_pair,
                            priority,
                            best_j_distance,
                        )

            if best_pair is None:
                break

            i, j = best_pair
            round_map[i] = j
            round_map[j] = i
            unpaired.discard(i)
            unpaired.discard(j)
            # se compromete la arista para que el resto de la ronda
            # recalcule distancias teniéndola en cuenta (paso 5 del
            # algoritmo original: "se repite... hasta completar el
            # número de rondas deseado").
            self.graph_edges[frozenset({i, j})] = round_number
            self.met_pairs.add(frozenset({i, j}))

        if unpaired:
            (leftover,) = tuple(unpaired)
            round_map[leftover] = None

        return round_map

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def default_num_rounds(self) -> int:
        """
        La tesis recomienda al menos el número par más cercano (mayor) al
        número de integrantes, menos 1, para dar oportunidad de dialogar
        con todos los demás jugadores.
        """
        even_ceiling = self.n if self.n % 2 == 0 else self.n + 1
        return max(1, even_ceiling - 1)

    def generate(self, num_rounds: Optional[int] = None) -> List[Dict[int, Optional[int]]]:
        rounds = num_rounds or self.default_num_rounds()
        self.graph_edges = {}
        self.history = []
        self.met_pairs = set()
        for r in range(1, rounds + 1):
            round_map = self._pair_round(r)
            self.history.append(round_map)
        return self.history

    def matriz_de_dialogos(self) -> List[List[Optional[int]]]:
        """
        Representa el historial como la "Matriz de Diálogos" del
        documento: filas = rondas, columnas = jugadores 1..n.
        """
        return [
            [round_map.get(j) for j in range(1, self.n + 1)] for round_map in self.history
        ]

    def cobertura(self) -> Dict[str, float]:
        """Métrica auxiliar: qué fracción de todas las parejas posibles llegó a dialogar."""
        total_possible = self.n * (self.n - 1) // 2
        vistos: set[FrozenSet[int]] = set()
        for round_map in self.history:
            for i, j in round_map.items():
                if j is not None:
                    vistos.add(frozenset({i, j}))
        return {
            "parejas_posibles": total_possible,
            "parejas_realizadas": len(vistos),
            "cobertura_pct": round(100 * len(vistos) / total_possible, 2) if total_possible else 0.0,
        }


def generar_matriz_dialogos(
    n_jugadores: int,
    num_rondas: Optional[int] = None,
    estados_individuo: Optional[Dict[int, int]] = None,
) -> Dict:
    """Función de conveniencia usada por la API."""
    engine = DialogosOrganizadosEngine(
        n=n_jugadores, estados_individuo=estados_individuo or {}
    )
    engine.generate(num_rondas)
    return {
        "n_jugadores": n_jugadores,
        "num_rondas": len(engine.history),
        "rondas": [
            {str(j): p for j, p in sorted(round_map.items())} for round_map in engine.history
        ],
        "matriz": engine.matriz_de_dialogos(),
        "cobertura": engine.cobertura(),
    }
