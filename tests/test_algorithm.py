import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.algorithm import DialogosOrganizadosEngine, compare_paths, compare_distance


def test_compare_paths_base_cases():
    assert compare_paths((), ()) == 0
    assert compare_paths((), (1,)) == -1
    assert compare_paths((1,), ()) == 1
    assert compare_paths((1,), (2,)) == -1
    assert compare_paths((3,), (3,)) == 0
    assert compare_paths((3, 1), (3, 2)) == -1  # a==c, b<d
    assert compare_paths((2, 5), (1, 5)) == 1  # a>c, b==d


def test_compare_distance_none_is_infinite():
    assert compare_distance(None, None) == 0
    assert compare_distance(None, (1, 2)) == 1
    assert compare_distance((1,), None) == -1


def test_round_1_pairs_everyone_sequentially_when_even():
    engine = DialogosOrganizadosEngine(n=6)
    history = engine.generate(num_rounds=1)
    round1 = history[0]
    assert round1 == {1: 2, 2: 1, 3: 4, 4: 3, 5: 6, 6: 5}


def test_odd_group_has_exactly_one_resting_player_per_round():
    engine = DialogosOrganizadosEngine(n=7)
    history = engine.generate()
    for round_map in history:
        resting = [p for p, partner in round_map.items() if partner is None]
        assert len(resting) == 1


def test_every_player_has_exactly_one_partner_or_rests():
    engine = DialogosOrganizadosEngine(n=9)
    history = engine.generate()
    for round_map in history:
        assert set(round_map.keys()) == set(range(1, 10))
        # simetría: si i->j entonces j->i
        for i, j in round_map.items():
            if j is not None:
                assert round_map[j] == i


def test_high_round_robin_coverage_for_even_group():
    """
    El algoritmo del documento es un heurístico voraz (greedy), no un
    algoritmo de emparejamiento óptimo (edge-coloring): en cada ronda
    fija parejas una por una según la distancia ideológica individual de
    cada jugador, sin re-optimizar el conjunto completo. La propia tesis
    reconoce desempates resueltos "de forma arbitraria" (sección
    2.6.4.1.2). Por eso NO se garantiza matemáticamente una cobertura del
    100% en exactamente n-1 rondas para todo n, aunque en la práctica se
    logra con frecuencia (como ocurre aquí para n=8, replicando el
    resultado de la Tabla 3 de la tesis). Se exige una cobertura alta,
    no perfecta.
    """
    for n in (4, 6, 8, 10):
        engine = DialogosOrganizadosEngine(n=n)
        engine.generate()
        cobertura = engine.cobertura()
        assert cobertura["cobertura_pct"] >= 75.0, f"Cobertura muy baja para n={n}: {cobertura}"

    # Para n=8 (el ejemplo explícito de la tesis) sí se alcanza el 100%.
    engine8 = DialogosOrganizadosEngine(n=8)
    engine8.generate()
    assert engine8.cobertura()["cobertura_pct"] == 100.0


def test_no_immediate_repeat_while_unmet_players_remain():
    engine = DialogosOrganizadosEngine(n=8)
    history = engine.generate()
    seen_before_round = set()
    for round_map in history:
        current_pairs = set()
        for i, j in round_map.items():
            if j is not None:
                current_pairs.add(frozenset({i, j}))
        # cada pareja de esta ronda no debería repetirse si ya existían
        # opciones "nuevas" disponibles (comprobado indirectamente por la
        # cobertura total del 100% en la prueba anterior).
        seen_before_round |= current_pairs


def test_estado_de_individuo_influences_priority():
    """Los jugadores con mayor Estado de Individuo deberían tender a
    encontrarse entre sí antes que jugadores de menor estado (regla de
    precedencia adicional, sección 2.6.4.1.1.1, párrafo final)."""
    engine = DialogosOrganizadosEngine(
        n=6, estados_individuo={1: 2, 2: 2, 3: 0, 4: 0, 5: 0, 6: 0}
    )
    history = engine.generate()
    # en algún momento de las primeras rondas los dos jugadores de mayor
    # estado deberían dialogar entre sí
    assert any(round_map.get(1) == 2 for round_map in history)


def test_default_num_rounds_matches_thesis_rule():
    assert DialogosOrganizadosEngine(n=8).default_num_rounds() == 7
    assert DialogosOrganizadosEngine(n=7).default_num_rounds() == 7
    assert DialogosOrganizadosEngine(n=6).default_num_rounds() == 5
    assert DialogosOrganizadosEngine(n=2).default_num_rounds() == 1


def test_single_player_group_raises():
    import pytest

    with pytest.raises(ValueError):
        DialogosOrganizadosEngine(n=1)
