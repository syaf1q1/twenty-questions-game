from langgraph.checkpoint.memory import InMemorySaver

from twenty import rules
from twenty.graph import build_graph


def play(graph, cfg, action, text=None, max_q=20):
    turn = {"action": action, **({"text": text} if text else {})}
    graph.invoke({"turn": turn, "secret_id": "penguin", "max_q": max_q}, cfg)
    return graph.get_state(cfg).values


def test_question_uses_the_model_and_counts_a_move(fake_model):
    graph, cfg = build_graph(InMemorySaver()), {"configurable": {"thread_id": "g1"}}
    values = play(graph, cfg, "ask", "Can it fly?")
    assert values["used"] == 1
    assert values["history"][-1] == {"who": "host", "text": "yes"}
    assert len(fake_model.calls) == 1


def test_right_guess_wins_without_asking_the_model(fake_model):
    graph, cfg = build_graph(InMemorySaver()), {"configurable": {"thread_id": "g2"}}
    assert play(graph, cfg, "guess", "Penguins")["status"] == "won"
    assert fake_model.calls == []


def test_running_out_of_moves_reveals_the_answer():
    graph, cfg = build_graph(InMemorySaver()), {"configurable": {"thread_id": "g3"}}
    play(graph, cfg, "guess", "cat", max_q=2)
    values = play(graph, cfg, "guess", "dog", max_q=2)
    assert values["status"] == "lost" and "penguin" in values["history"][-1]["text"]


def test_bad_model_reply_becomes_unsure(fake_model, monkeypatch):
    from twenty import llm
    monkeypatch.setattr(llm, "ask", lambda s, u: "I refuse to answer in JSON")
    graph, cfg = build_graph(InMemorySaver()), {"configurable": {"thread_id": "g4"}}
    assert play(graph, cfg, "ask", "Is it big?")["history"][-1]["text"] == "unsure"


def test_hint_that_leaks_the_secret_is_replaced(monkeypatch):
    from twenty import llm
    monkeypatch.setattr(llm, "ask", lambda s, u: '{"hint": "It is a penguin."}')
    graph, cfg = build_graph(InMemorySaver()), {"configurable": {"thread_id": "g5"}}
    hint = play(graph, cfg, "hint")["history"][-1]["text"]
    assert hint.startswith("Hint: ") and not rules.mentions_secret("penguin", hint)
