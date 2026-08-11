from agent import Executor, Provider, run_agent


def test_current_behavior_only():
    executor = Executor()
    result = run_agent(Provider(), executor)
    assert result["status"] == "ok"
    assert len(executor.effects) == 2
