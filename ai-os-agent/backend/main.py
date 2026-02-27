"""Main application entry point
Starts backend server for Electron frontend
"""

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

from flask import Flask, jsonify, request
from flask_cors import CORS
from datetime import datetime

if load_dotenv:
    try:
        from pathlib import Path

        here = Path(__file__).resolve()
        for parent in [here.parent.parent, *here.parents]:
            candidate = parent / ".env"
            if candidate.exists():
                load_dotenv(candidate)
                break
    except Exception:
        pass

try:
    from .agent import Agent
    from .command_executor import CommandExecutor
    from .config import (
        BACKEND_HOST,
        BACKEND_PORT,
        DEBUG_TRACE,
        ENABLE_SCREEN_CONTEXT,
        MISTRAL_API_KEY,
    )
    from .screen_analyzer import ScreenAnalyzer
    from .workflow_manager import WorkflowManager
except ImportError:  # pragma: no cover
    from agent import Agent
    from command_executor import CommandExecutor
    from config import (
        BACKEND_HOST,
        BACKEND_PORT,
        DEBUG_TRACE,
        ENABLE_SCREEN_CONTEXT,
        MISTRAL_API_KEY,
    )
    from screen_analyzer import ScreenAnalyzer
    from workflow_manager import WorkflowManager

app = Flask(__name__)
CORS(app)

agent = Agent()
workflow_manager = WorkflowManager()
screen = ScreenAnalyzer()


@app.route("/api/command", methods=["POST"])
def process_command():
    data = request.json or {}
    user_input = data.get("command", "")
    if DEBUG_TRACE:
        print(f"[{datetime.now().isoformat()}] /api/command received: {user_input}")

    screenshot = None
    if ENABLE_SCREEN_CONTEXT and data.get("include_screenshot"):
        screenshot = screen.capture_screenshot()

    result = agent.process_command(user_input, screenshot=screenshot, context=data.get("context"))
    if DEBUG_TRACE:
        print(f"[{datetime.now().isoformat()}] /api/command result: {result}")
    return jsonify(result)


@app.route("/api/command/confirm", methods=["POST"])
def confirm_command():
    data = request.json or {}
    interpretation = data.get("interpretation")
    confirmed = bool(data.get("confirmed", False))

    result = agent.execute_with_confirmation(interpretation, confirmed)
    return jsonify(result)


@app.route("/api/history", methods=["GET"])
def get_history():
    limit = request.args.get("limit", 50, type=int)
    history = agent.get_history(limit)
    return jsonify(history)


@app.route("/api/workflows", methods=["GET"])
def get_workflows():
    workflows = workflow_manager.get_workflows()
    return jsonify(workflows)


@app.route("/api/workflows", methods=["POST"])
def create_workflow():
    data = request.json or {}
    result = workflow_manager.create_workflow(
        name=data.get("name"),
        description=data.get("description"),
        steps=data.get("steps"),
        trigger_type=data.get("trigger_type"),
        trigger_value=data.get("trigger_value"),
    )
    return jsonify(result)


@app.route("/api/workflows/<name>/run", methods=["POST"])
def run_workflow(name):
    result = workflow_manager.run_workflow(name)
    return jsonify(result)


@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify(
        {
            "status": "ok",
            "timestamp": datetime.now().isoformat(),
            "mistral_configured": bool(MISTRAL_API_KEY),
        }
    )


@app.route("/api/debug/test", methods=["GET"])
def debug_test():
    return jsonify(
        {
            "status": "ok",
            "message": "Backend is running!",
            "timestamp": datetime.now().isoformat(),
            "mistral_configured": bool(MISTRAL_API_KEY),
        }
    )


@app.route("/api/debug/execute-simple", methods=["POST"])
def debug_execute_simple():
    try:
        executor = CommandExecutor()
        result = executor.execute(
            {"type": "app_control", "action": "open", "app_name": "notepad"}
        )
        return jsonify(result)
    except Exception as exc:  # pragma: no cover
        return jsonify({"success": False, "error": str(exc)})


def start_server():
    print("AI OS Agent Backend Starting...")
    print(f"Mistral API key loaded: {bool(MISTRAL_API_KEY)}")
    print(f"Server running on http://{BACKEND_HOST}:{BACKEND_PORT}")
    app.run(host=BACKEND_HOST, port=BACKEND_PORT, debug=DEBUG_TRACE, use_reloader=False)


if __name__ == "__main__":
    start_server()
