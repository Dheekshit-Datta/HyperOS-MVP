"""Workflow creation and management"""

import json

try:
    from .agent import Agent
    from .database import Database
except ImportError:  # pragma: no cover
    from agent import Agent
    from database import Database


class WorkflowManager:
    def __init__(self):
        self.db = Database()
        self.agent = Agent()

    def create_workflow(self, name, description, steps, trigger_type=None, trigger_value=None):
        if not name or not isinstance(steps, list) or not steps:
            return {"success": False, "error": "Workflow name and non-empty steps are required"}

        if len(steps) > 10:
            return {"success": False, "error": "Maximum 10 steps per workflow"}

        self.db.save_workflow(name, description, steps, trigger_type, trigger_value)
        return {"success": True, "message": f"Workflow '{name}' created"}

    def run_workflow(self, name, callback=None):
        workflows = self.db.get_workflows()
        workflow = None

        for wf in workflows:
            if wf[1] == name:
                workflow = wf
                break

        if not workflow:
            return {"success": False, "error": f"Workflow '{name}' not found"}

        steps = json.loads(workflow[3])
        results = []

        for i, step in enumerate(steps):
            if callback:
                callback(
                    {
                        "status": "executing",
                        "step": i + 1,
                        "total": len(steps),
                        "command": step,
                    }
                )

            result = self.agent.process_command(step)
            results.append(result)

            if not result.get("success"):
                return {"success": False, "error": f"Step {i + 1} failed", "results": results}

        self.db.update_workflow_last_run(name)
        return {"success": True, "results": results}

    def get_workflows(self):
        workflows = self.db.get_workflows()
        return [
            {
                "id": wf[0],
                "name": wf[1],
                "description": wf[2],
                "steps": json.loads(wf[3]),
                "trigger_type": wf[4],
                "trigger_value": wf[5],
                "created_at": wf[6],
                "last_run": wf[7],
            }
            for wf in workflows
        ]
