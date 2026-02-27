# AI OS Agent

Natural language desktop automation powered by Mistral (Pixtral).

## Prerequisites

- Python 3.9+
- Node.js 16+
- Windows 10/11
- Tesseract OCR installed and available on PATH

## Setup

### 1) Backend

```powershell
cd ai-os-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create an environment file:

```powershell
copy .env.example .env
```

Set `MISTRAL_API_KEY` in your environment (recommended) or in your terminal session:

```powershell
$env:MISTRAL_API_KEY="your-key"
```

Run:

```powershell
python -m backend.main
```

Backend health:

- `GET http://127.0.0.1:5000/api/health`

### 2) Frontend

```powershell
cd ai-os-agent\frontend
npm install
npm start
```

The UI opens hidden; press `Alt+Space` to show/hide.

## Safety

- Destructive actions (delete/format/shutdown/restart) require confirmation.
- PyAutoGUI failsafe is enabled: move mouse to top-left corner to abort automation.

## Notes

- If `MISTRAL_API_KEY` is not set, the backend will respond with an actionable error instead of crashing.
