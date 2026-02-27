from backend.agent import Agent


class StubMistral:
    def interpret_command(self, user_input, screenshot=None, context=None):
        return {
            "understood": user_input,
            "category": "file_operation",
            "confidence": 0.9,
            "actions": [
                {
                    "type": "wait",
                    "seconds": 0.01,
                }
            ],
            "requires_confirmation": False,
            "needs_clarification": False,
            "clarification_question": "",
        }


class StubExecutor:
    def execute(self, action):
        return {"success": True, "result": "ok"}


class StubDB:
    def add_command(self, *args, **kwargs):
        return 1

    def get_command_history(self, limit=50):
        return []


def test_agent_success():
    agent = Agent(mistral_client=StubMistral(), executor=StubExecutor(), db=StubDB())
    result = agent.process_command("test")
    assert result["success"] is True
