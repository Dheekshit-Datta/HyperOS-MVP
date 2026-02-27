"""Core agent - orchestrates command interpretation and execution"""

import time

try:
    from .command_executor import CommandExecutor
    from .config import DEBUG_TRACE, MISTRAL_API_KEY
    from .database import Database
    from .mistral_client import MistralClient
    from .safety_manager import SafetyManager
    from .simple_parser import parse_command_simple
except ImportError:  # pragma: no cover
    from command_executor import CommandExecutor
    from config import DEBUG_TRACE, MISTRAL_API_KEY
    from database import Database
    from mistral_client import MistralClient
    from safety_manager import SafetyManager
    from simple_parser import parse_command_simple


class Agent:
    def __init__(self, mistral_client=None, executor=None, safety_manager=None, db=None):
        self.mistral = mistral_client or MistralClient()
        self.executor = executor or CommandExecutor()
        self.safety = safety_manager or SafetyManager()
        self.db = db or Database()

    def process_command(self, user_input, screenshot=None, context=None, callback=None):
        start_time = time.time()
        if DEBUG_TRACE:
            print(f"Received command: {user_input}")

        if callback:
            callback({"status": "analyzing", "message": "Analyzing command..."})

        interpretation = None
        if MISTRAL_API_KEY:
            try:
                interpretation = self.mistral.interpret_command(
                    user_input, screenshot=screenshot, context=context
                )
            except Exception as exc:  # pragma: no cover
                if DEBUG_TRACE:
                    print(f"Mistral interpretation failed: {exc}")
                interpretation = None

        if not interpretation or "error" in interpretation:
            interpretation = parse_command_simple(user_input)
            if DEBUG_TRACE:
                print("Fallback parser used")

        if DEBUG_TRACE:
            print(f"Mistral interpretation: {interpretation}")

        if interpretation.get("needs_clarification"):
            return {
                "success": False,
                "needs_clarification": True,
                "question": interpretation.get("clarification_question") or "Can you clarify?",
                "interpretation": interpretation,
            }

        actions = interpretation.get("actions", []) or []

        # Safety gate (per-action)
        for action in actions:
            is_safe, requires_confirmation, warning = self.safety.check_action_safety(action)
            if not is_safe:
                execution_time = time.time() - start_time
                self.db.add_command(
                    user_input=user_input,
                    interpreted_command=interpretation.get("understood"),
                    category=interpretation.get("category"),
                    status="blocked",
                    execution_time=execution_time,
                    error=warning,
                )
                return {"success": False, "error": warning, "blocked": True}

            if requires_confirmation:
                interpretation["requires_confirmation"] = True
                interpretation["confirmation_message"] = warning

        if interpretation.get("requires_confirmation"):
            if callback:
                callback(
                    {
                        "status": "confirmation_required",
                        "message": "This action requires confirmation",
                        "actions": actions,
                    }
                )
            return {
                "success": False,
                "requires_confirmation": True,
                "interpretation": interpretation,
            }

        if callback:
            callback(
                {
                    "status": "understood",
                    "message": f"Understood: {interpretation.get('understood', user_input)}",
                }
            )
            callback({"status": "executing", "message": "Executing actions..."})

        results = []

        for i, action in enumerate(actions):
            if DEBUG_TRACE:
                print(f"Executing action: {action}")
            if callback:
                callback(
                    {
                        "status": "executing",
                        "message": f"Step {i + 1}/{len(actions)}...",
                        "action": action,
                    }
                )

            result = self.executor.execute(action)
            if DEBUG_TRACE:
                print(f"Action result: {result}")
            results.append(result)

            if not result.get("success"):
                execution_time = time.time() - start_time
                self.db.add_command(
                    user_input=user_input,
                    interpreted_command=interpretation.get("understood"),
                    category=interpretation.get("category"),
                    status="failed",
                    execution_time=execution_time,
                    error=result.get("error"),
                )
                return {
                    "success": False,
                    "error": result.get("error"),
                    "step": i + 1,
                    "total_steps": len(actions),
                    "results": results,
                }

            time.sleep(0.3)

        execution_time = time.time() - start_time
        self.db.add_command(
            user_input=user_input,
            interpreted_command=interpretation.get("understood"),
            category=interpretation.get("category"),
            status="success",
            execution_time=execution_time,
        )

        if callback:
            callback({"status": "complete", "message": "✓ Task completed successfully"})

        return {
            "success": True,
            "interpretation": interpretation,
            "results": results,
            "execution_time": execution_time,
        }

    def execute_with_confirmation(self, interpretation, confirmed=True):
        if not confirmed:
            return {"success": False, "cancelled": True}

        actions = (interpretation or {}).get("actions", []) or []

        # Safety re-check
        for action in actions:
            is_safe, requires_confirmation, warning = self.safety.check_action_safety(action)
            if not is_safe:
                return {"success": False, "error": warning, "blocked": True}
            if requires_confirmation:
                # ok; we are in the confirmed path
                pass

        results = []
        for action in actions:
            result = self.executor.execute(action)
            results.append(result)
            if not result.get("success"):
                return {"success": False, "error": result.get("error"), "results": results}

        return {"success": True, "results": results, "interpretation": interpretation}

    def get_history(self, limit=50):
        return self.db.get_command_history(limit)
