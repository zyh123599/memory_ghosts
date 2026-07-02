from memory_ghosts.graph import DerivationGraph
from memory_ghosts.types import EdgeKind, NodeKind


def _line_graph():
    g = DerivationGraph()
    g.add_node("ep", NodeKind.EPISODE)
    g.add_node("mem", NodeKind.EXTRACTED)
    g.add_node("rule", NodeKind.RULE)
    g.add_edge("ep", "mem", EdgeKind.DERIVES)
    g.add_edge("mem", "rule", EdgeKind.DERIVES)
    return g


def test_forward_closure_includes_seed_and_descendants():
    g = _line_graph()
    closure = g.forward_closure(["ep"], [EdgeKind.DERIVES])
    assert closure == {"ep", "mem", "rule"}


def test_influences_edges_are_ignored_unless_requested():
    g = _line_graph()
    g.add_node("ep2", NodeKind.EPISODE)
    g.add_edge("rule", "ep2", EdgeKind.INFLUENCES)

    data_only = g.forward_closure(["ep"], [EdgeKind.DERIVES])
    assert "ep2" not in data_only

    with_behavior = g.forward_closure(["ep"], [EdgeKind.DERIVES, EdgeKind.INFLUENCES])
    assert "ep2" in with_behavior


def test_add_edge_rejects_unknown_endpoint():
    g = _line_graph()
    try:
        g.add_edge("ep", "ghost", EdgeKind.DERIVES)
    except KeyError:
        return
    raise AssertionError("expected KeyError for unknown endpoint")
