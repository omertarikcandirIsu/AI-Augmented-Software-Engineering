import pytest

import gateway_app


def test_route_selects_easy_and_hard_models(monkeypatch):
    called = []

    def fake_completion(model, messages, timeout):
        called.append(model)
        return {"choices": [{"message": {"content": "ok"}}]}

    monkeypatch.setattr(gateway_app.litellm, "completion", fake_completion)
    gateway_app.route("easy", "hello")
    gateway_app.route("hard", "debug this")
    assert called == [gateway_app.EASY_MODEL, gateway_app.HARD_MODEL]


def test_call_model_falls_back_on_primary_error(monkeypatch):
    attempts = []

    def fake_completion(model, messages, timeout):
        attempts.append(model)
        if model == gateway_app.HARD_MODEL:
            raise TimeoutError("primary timed out")
        return {"choices": [{"message": {"content": "fallback ok"}}]}

    monkeypatch.setattr(gateway_app.litellm, "completion", fake_completion)
    res = gateway_app.call_model(gateway_app.HARD_MODEL, "test prompt")
    assert res.text == "fallback ok"
    assert res.model_used == gateway_app.FALLBACK_MODEL
    assert res.fell_back is True
    assert attempts == [gateway_app.HARD_MODEL, gateway_app.FALLBACK_MODEL]


def test_call_model_guards_against_fallback_loop(monkeypatch):
    attempts = []

    def always_fail(model, messages, timeout):
        attempts.append(model)
        raise RuntimeError("down")

    monkeypatch.setattr(gateway_app.litellm, "completion", always_fail)
    with pytest.raises(RuntimeError):
        gateway_app.call_model(gateway_app.FALLBACK_MODEL, "test prompt")
    assert attempts == [gateway_app.FALLBACK_MODEL]
