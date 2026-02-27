from backend.safety_manager import SafetyManager


def test_safety_requires_confirmation_on_delete():
    s = SafetyManager()
    is_safe, requires_confirmation, warning = s.check_action_safety(
        {"type": "file_operation", "action": "delete", "source": "C:/tmp"}
    )
    assert is_safe is True
    assert requires_confirmation is True
    assert "requires confirmation" in warning.lower()
