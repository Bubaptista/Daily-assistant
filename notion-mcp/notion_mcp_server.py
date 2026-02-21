#!/usr/bin/env python3
"""
Notion MCP Server for Claude Code
Creates and manages tasks in Bruno's N26 Tasks Notion database.
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, date, timedelta
from pathlib import Path

TOKEN = os.environ.get("NOTION_TOKEN", "")
CONFIG_PATH = Path.home() / ".bruno-notion-config.json"


def log(msg):
    print(f"[notion-mcp] {msg}", file=sys.stderr)


def load_db_id():
    try:
        with open(CONFIG_PATH) as f:
            return json.load(f).get("notion_tasks_db_id", "")
    except Exception:
        return os.environ.get("NOTION_DB_ID", "")


def notion_request(method, path, body=None):
    if not TOKEN:
        raise ValueError("NOTION_TOKEN not set")
    url = f"https://api.notion.com/v1{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
        }
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise Exception(f"Notion API {e.code}: {e.read().decode()}")


def parse_due_date(due_str: str) -> str:
    """Convert natural language due date to ISO format."""
    if not due_str:
        return ""
    due_str = due_str.lower().strip()
    today = date.today()

    if due_str in ("today",):
        return today.isoformat()
    elif due_str in ("tomorrow",):
        return (today + timedelta(days=1)).isoformat()
    elif due_str in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
        days = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
        target = days.index(due_str)
        current = today.weekday()
        delta = (target - current) % 7 or 7
        return (today + timedelta(days=delta)).isoformat()
    elif due_str.startswith("next "):
        # "next week" → 7 days
        return (today + timedelta(days=7)).isoformat()
    else:
        # Try direct ISO parse
        try:
            return datetime.strptime(due_str, "%Y-%m-%d").date().isoformat()
        except ValueError:
            return ""


def infer_area(title: str, notes: str) -> str:
    """Infer N26 area from task content."""
    text = (title + " " + notes).lower()
    if any(w in text for w in ["auth", "keyless", "passkey", "biometric", "login", "mfa", "otp"]):
        return "Authentication"
    if any(w in text for w in ["threatfabric", "threat fabric", "device intelligence"]):
        return "ThreatFabric"
    if any(w in text for w in ["sanction", "screening", "aml", "crp", "customer risk"]):
        return "Sanctions / CRP"
    if any(w in text for w in ["fraud", "trm", "transaction risk", "chargeback", "dispute"]):
        return "Fraud / TRM"
    if any(w in text for w in ["team", "pm", "hiring", "1:1", "onboard", "report"]):
        return "People / Team"
    if any(w in text for w in ["compliance", "legal", "stakeholder", "steering"]):
        return "Stakeholders"
    return "Other"


# ── Tool implementations ────────────────────────────────────────────────────

def tool_create_task(params: dict) -> str:
    db_id = load_db_id()
    if not db_id:
        return "❌ Database ID not found. Run: python3 ~/notion-setup/create_database.py"

    title    = params.get("title", "").strip()
    priority = params.get("priority", "Medium").capitalize()
    due_str  = params.get("due_date", "")
    notes    = params.get("notes", "")
    meeting  = params.get("meeting_source", "")
    area     = params.get("area") or infer_area(title, notes)

    if not title:
        return "❌ Task title is required."

    # Normalize priority
    if priority.lower() in ("high", "h"):    priority = "High"
    elif priority.lower() in ("low", "l"):   priority = "Low"
    else:                                    priority = "Medium"

    due_iso = parse_due_date(due_str)

    props = {
        "Task":     {"title": [{"text": {"content": title}}]},
        "Status":   {"select": {"name": "To Do"}},
        "Priority": {"select": {"name": priority}},
        "Area":     {"select": {"name": area}},
    }

    if due_iso:
        props["Due Date"] = {"date": {"start": due_iso}}
    if meeting:
        props["Meeting Source"] = {"rich_text": [{"text": {"content": meeting}}]}
    if notes:
        props["Notes"] = {"rich_text": [{"text": {"content": notes[:2000]}}]}

    result = notion_request("POST", "/pages", {
        "parent": {"database_id": db_id},
        "properties": props,
    })

    url = result.get("url", "")
    return f"✅ Task created in Notion!\n   **{title}**\n   Priority: {priority} · Area: {area}{f' · Due: {due_iso}' if due_iso else ''}\n   {url}"


def tool_create_tasks_from_meeting(params: dict) -> str:
    """Create multiple tasks from a meeting summary in one shot."""
    meeting_title = params.get("meeting_title", "Unknown meeting")
    tasks = params.get("tasks", [])

    if not tasks:
        return "No tasks provided."

    results = []
    for task in tasks:
        task["meeting_source"] = meeting_title
        result = tool_create_task(task)
        results.append(result)

    return f"Created {len(tasks)} task(s) from '{meeting_title}':\n\n" + "\n".join(results)


def tool_list_tasks(params: dict) -> str:
    db_id = load_db_id()
    if not db_id:
        return "❌ Database ID not found. Run setup first."

    status_filter = params.get("status", "To Do")
    limit = min(int(params.get("limit", 20)), 50)

    body = {
        "page_size": limit,
        "sorts": [{"property": "Due Date", "direction": "ascending"}],
    }

    if status_filter and status_filter != "all":
        body["filter"] = {
            "property": "Status",
            "select": {"equals": status_filter}
        }

    result = notion_request("POST", f"/databases/{db_id}/query", body)
    pages = result.get("results", [])

    if not pages:
        return f"No tasks found with status '{status_filter}'."

    lines = [f"## Notion Tasks ({status_filter})\n"]
    for page in pages:
        props = page.get("properties", {})

        title = ""
        for t in props.get("Task", {}).get("title", []):
            title += t.get("plain_text", "")

        priority = props.get("Priority", {}).get("select", {})
        priority = priority.get("name", "") if priority else ""

        area = props.get("Area", {}).get("select", {})
        area = area.get("name", "") if area else ""

        due = props.get("Due Date", {}).get("date", {})
        due = due.get("start", "") if due else ""

        source = ""
        for t in props.get("Meeting Source", {}).get("rich_text", []):
            source += t.get("plain_text", "")

        priority_icon = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}.get(priority, "⚪")
        line = f"{priority_icon} **{title}**"
        if area:    line += f" · {area}"
        if due:     line += f" · due {due}"
        if source:  line += f" · from: {source}"
        lines.append(line)

    return "\n".join(lines)


def tool_get_db_info(params: dict) -> str:
    db_id = load_db_id()
    return f"Notion Tasks DB ID: {db_id}\nConfig: {CONFIG_PATH}"


# ── MCP Protocol ─────────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "create_notion_task",
        "description": "Create a single task in Bruno's N26 Notion task database. Area is auto-inferred from content if not specified.",
        "inputSchema": {
            "type": "object",
            "required": ["title"],
            "properties": {
                "title":          {"type": "string", "description": "Task title"},
                "priority":       {"type": "string", "enum": ["High", "Medium", "Low"], "default": "Medium"},
                "due_date":       {"type": "string", "description": "Due date: 'today', 'tomorrow', 'monday', 'YYYY-MM-DD'"},
                "area":           {"type": "string", "description": "N26 area: Authentication, Fraud / TRM, Sanctions / CRP, ThreatFabric, People / Team, Stakeholders, Other"},
                "notes":          {"type": "string", "description": "Additional context or notes"},
                "meeting_source": {"type": "string", "description": "Meeting this task came from"},
            }
        }
    },
    {
        "name": "create_notion_tasks_from_meeting",
        "description": "Create multiple tasks from a meeting in one call. Use this after processing Granola meeting notes.",
        "inputSchema": {
            "type": "object",
            "required": ["meeting_title", "tasks"],
            "properties": {
                "meeting_title": {"type": "string", "description": "Name of the meeting"},
                "tasks": {
                    "type": "array",
                    "description": "List of tasks extracted from the meeting",
                    "items": {
                        "type": "object",
                        "required": ["title"],
                        "properties": {
                            "title":    {"type": "string"},
                            "priority": {"type": "string", "enum": ["High", "Medium", "Low"]},
                            "due_date": {"type": "string"},
                            "area":     {"type": "string"},
                            "notes":    {"type": "string"},
                        }
                    }
                }
            }
        }
    },
    {
        "name": "list_notion_tasks",
        "description": "List tasks from Notion, optionally filtered by status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["To Do", "In Progress", "Done", "Blocked", "all"], "default": "To Do"},
                "limit":  {"type": "integer", "default": 20, "maximum": 50},
            }
        }
    },
]

TOOL_MAP = {
    "create_notion_task":                tool_create_task,
    "create_notion_tasks_from_meeting":  tool_create_tasks_from_meeting,
    "list_notion_tasks":                 tool_list_tasks,
}


def handle_request(req: dict) -> dict:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params", {})

    def ok(result):
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code, message):
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "notion-mcp", "version": "1.0.0"}
        })
    elif method == "tools/list":
        return ok({"tools": TOOLS})
    elif method == "tools/call":
        tool_name   = params.get("name", "")
        tool_params = params.get("arguments", {})
        if tool_name not in TOOL_MAP:
            return err(-32601, f"Unknown tool: {tool_name}")
        try:
            text = TOOL_MAP[tool_name](tool_params)
            return ok({"content": [{"type": "text", "text": text}], "isError": False})
        except Exception as e:
            log(f"Tool error: {e}")
            return ok({"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True})
    elif method == "notifications/initialized":
        return None
    else:
        return err(-32601, f"Method not found: {method}")


def main():
    log(f"Notion MCP Server starting. DB config: {CONFIG_PATH}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            response = handle_request(req)
            if response is not None:
                print(json.dumps(response), flush=True)
        except json.JSONDecodeError as e:
            log(f"JSON error: {e}")
        except Exception as e:
            log(f"Error: {e}")


if __name__ == "__main__":
    main()
