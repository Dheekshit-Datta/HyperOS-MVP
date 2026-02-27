"""Mistral API client for command interpretation"""

import base64
import json
from io import BytesIO

from mistralai import Mistral

from .config import (
    MISTRAL_API_KEY,
    MISTRAL_MAX_TOKENS,
    MISTRAL_MODEL,
    MISTRAL_TEMPERATURE,
)


class MistralClient:
    def __init__(self):
        self._enabled = bool(MISTRAL_API_KEY)
        self.client = Mistral(api_key=MISTRAL_API_KEY) if self._enabled else None

    def interpret_command(self, user_input, screenshot=None, context=None):
        if not self._enabled:
            return {
                "understood": user_input,
                "category": "error",
                "confidence": 0.0,
                "error": "MISTRAL_API_KEY is not set",
                "needs_clarification": True,
                "clarification_question": "Set MISTRAL_API_KEY in your environment and try again.",
            }

        messages = []

        system_prompt = """You are AI OS Agent, a desktop automation assistant.

Your job: Interpret user commands and return a structured JSON action plan.

AVAILABLE ACTIONS:
- file_operation: {action: "move/copy/delete/create", source: "path", destination: "path", filters: {...}}
- app_control: {action: "open/close/switch", app_name: "chrome", args: [...]}
- system_control: {action: "volume/brightness/wifi", value: 50}
- window_control: {action: "maximize/minimize/arrange", target: "app_name"}
- input_automation: {action: "type/click/hotkey/press", text: "...", x: 100, y: 200, keys: [...], key: "enter"}
- wait: {seconds: 2}

RESPONSE FORMAT (JSON only, no markdown):
{
  "understood": "Move all PDF files from Downloads to Reports folder",
  "category": "file_operation",
  "confidence": 0.95,
  "actions": [
    {
      "type": "file_operation",
      "action": "move",
      "source": "~/Downloads",
      "destination": "~/Reports",
      "filters": {"extension": ".pdf"}
    }
  ],
  "requires_confirmation": false,
  "needs_clarification": false,
  "clarification_question": "",
  "estimated_time": "2-3 seconds"
}

If you need more information, set "needs_clarification": true and "clarification_question": "...".
"""

        if context:
            system_prompt += f"\n\nCONTEXT:\n{json.dumps(context, indent=2)}"

        user_content = []

        if screenshot is not None:
            screenshot_base64 = self._image_to_base64(screenshot)
            user_content.append(
                {
                    "type": "image_url",
                    "image_url": f"data:image/png;base64,{screenshot_base64}",
                }
            )

        user_content.append(
            {
                "type": "text",
                "text": (
                    f"USER COMMAND: {user_input}\n\n"
                    "Interpret this command and return the JSON action plan."
                ),
            }
        )

        messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_content})

        response = self.client.chat.complete(
            model=MISTRAL_MODEL,
            messages=messages,
            max_tokens=MISTRAL_MAX_TOKENS,
            temperature=MISTRAL_TEMPERATURE,
        )

        response_text = response.choices[0].message.content
        response_text = response_text.replace("```json", "").replace("```", "").strip()

        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            return {
                "understood": user_input,
                "category": "unknown",
                "confidence": 0.0,
                "error": "Failed to parse command",
                "needs_clarification": True,
                "clarification_question": "I didn't understand that. Can you rephrase?",
                "raw": response_text,
            }

    def analyze_screen(self, screenshot, task_description):
        if not self._enabled:
            raise RuntimeError("MISTRAL_API_KEY is not set")

        screenshot_base64 = self._image_to_base64(screenshot)

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": f"data:image/png;base64,{screenshot_base64}",
                    },
                    {
                        "type": "text",
                        "text": f"""Analyze this screenshot to help execute this task: {task_description}

Identify:
1. UI elements (buttons, text fields, menus)
2. Their approximate coordinates
3. What action should be taken next

Return JSON:
{{
  \"current_state\": \"description\",
  \"detected_elements\": [
    {{\"element\": \"Start button\", \"x\": 20, \"y\": 800}},
    {{\"element\": \"Search box\", \"x\": 400, \"y\": 50}}
  ],
  \"next_action\": {{
    \"type\": \"input_automation\",
    \"action\": \"click\",
    \"target\": \"element name\",
    \"x\": 100,
    \"y\": 200,
    \"reasoning\": \"why this action\"
  }}
}}""",
                    },
                ],
            }
        ]

        response = self.client.chat.complete(
            model=MISTRAL_MODEL,
            messages=messages,
            max_tokens=MISTRAL_MAX_TOKENS,
            temperature=MISTRAL_TEMPERATURE,
        )

        response_text = response.choices[0].message.content
        response_text = response_text.replace("```json", "").replace("```", "").strip()
        return json.loads(response_text)

    def _image_to_base64(self, image):
        buffered = BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")
