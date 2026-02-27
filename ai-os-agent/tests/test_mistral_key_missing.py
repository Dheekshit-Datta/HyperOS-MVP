from backend.mistral_client import MistralClient


def test_missing_key_does_not_crash_interpret():
    # This test assumes environment may not have key set in CI; we only verify
    # that interpret_command returns a structured error payload.
    c = MistralClient()
    out = c.interpret_command("hello")
    assert "error" in out
