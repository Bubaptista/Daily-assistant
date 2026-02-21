#!/usr/bin/env python3
"""
Granola MCP Server for Claude Code
Connects Granola.ai meeting data to Claude via Model Context Protocol.
Reads from Granola's local cache - no API keys needed.
"""

import json
import sys
import os
import re
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── Cache location ──────────────────────────────────────────────────────────
CACHE_PATH = os.environ.get(
    "GRANOLA_CACHE_PATH",
    str(Path.home() / "Library/Application Support/Granola/cache-v3.json")
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def load_cache() -> Dict:
    """Load and parse Granola's double-JSON cache."""
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)

        # Granola wraps a JSON string inside the outer JSON
        if isinstance(raw.get("cache"), str):
            inner = json.loads(raw["cache"])
        else:
            inner = raw.get("cache", raw)

        state = inner.get("state", inner)
        return {
            "documents":       state.get("documents", {}),
            "meetingsMetadata": state.get("meetingsMetadata", {}),
            "transcripts":     state.get("transcripts", {}),
        }
    except FileNotFoundError:
        log(f"Cache not found at {CACHE_PATH}. Is Granola installed and has processed meetings?")
        return {"documents": {}, "meetingsMetadata": {}, "transcripts": {}}
    except Exception as e:
        log(f"Error loading cache: {e}")
        return {"documents": {}, "meetingsMetadata": {}, "transcripts": {}}


def log(msg: str):
    print(f"[granola-mcp] {msg}", file=sys.stderr)


def prosemirror_to_text(node: Any, depth: int = 0) -> str:
    """Recursively convert ProseMirror JSON to plain text."""
    if not node or not isinstance(node, dict):
        return ""
    
    text = ""
    node_type = node.get("type", "")
    
    if node_type == "text":
        text = node.get("text", "")
    elif "content" in node and isinstance(node["content"], list):
        parts = [prosemirror_to_text(child, depth + 1) for child in node["content"]]
        if node_type in ("paragraph", "heading", "listItem"):
            text = " ".join(p for p in parts if p).strip() + "\n"
        elif node_type in ("bulletList", "orderedList"):
            text = "".join(f"• {p}" if not p.startswith("•") else p for p in parts if p)
        else:
            text = "".join(parts)
    
    return text


def extract_notes(doc: Dict) -> str:
    """Extract readable notes text from a Granola document."""
    panel = doc.get("last_viewed_panel") or doc.get("lastViewedPanel")
    if not panel:
        return ""
    content = panel.get("content", {})
    if not content:
        return ""
    return prosemirror_to_text(content).strip()


def format_date(iso_str: Optional[str]) -> str:
    if not iso_str:
        return "Unknown date"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%A, %d %b %Y at %H:%M")
    except Exception:
        return iso_str


def build_meeting(doc_id: str, doc: Dict, meta: Dict, transcripts: Dict) -> Dict:
    """Combine document + metadata into a unified meeting object."""
    cal = meta.get("calendarEvent", {}) if meta else {}
    attendees = cal.get("attendees", [])
    
    return {
        "id":          doc_id,
        "title":       doc.get("title") or cal.get("summary") or "Untitled Meeting",
        "date":        format_date(doc.get("created_at") or cal.get("start", {}).get("dateTime")),
        "created_at":  doc.get("created_at", ""),
        "notes":       extract_notes(doc),
        "attendees":   [a.get("email", a.get("displayName", "")) for a in attendees if isinstance(a, dict)],
        "has_transcript": doc_id in transcripts,
        "conference":  cal.get("hangoutLink") or cal.get("conferenceData", {}).get("entryPoints", [{}])[0].get("uri", ""),
        "organizer":   cal.get("organizer", {}).get("email", ""),
    }


def get_all_meetings(cache: Dict) -> List[Dict]:
    docs  = cache["documents"]
    metas = cache["meetingsMetadata"]
    trans = cache["transcripts"]
    meetings = []
    for doc_id, doc in docs.items():
        if isinstance(doc, dict):
            meta = metas.get(doc_id, {})
            meetings.append(build_meeting(doc_id, doc, meta, trans))
    # Sort newest first
    meetings.sort(key=lambda m: m.get("created_at", ""), reverse=True)
    return meetings


def match_date_range(meetings: List[Dict], period: str) -> List[Dict]:
    """Filter meetings by natural language time period."""
    today = date.today()
    period = period.lower()
    
    if "today" in period:
        start = today
        end = today
    elif "yesterday" in period:
        start = today - timedelta(days=1)
        end = today - timedelta(days=1)
    elif "this week" in period:
        start = today - timedelta(days=today.weekday())
        end = today
    elif "last week" in period:
        start = today - timedelta(days=today.weekday() + 7)
        end = today - timedelta(days=today.weekday() + 1)
    elif "this month" in period:
        start = today.replace(day=1)
        end = today
    else:
        return meetings  # No filter

    filtered = []
    for m in meetings:
        try:
            dt = datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")).date()
            if start <= dt <= end:
                filtered.append(m)
        except Exception:
            pass
    return filtered


# ── Tool implementations ─────────────────────────────────────────────────────

def tool_get_recent_meetings(params: Dict) -> str:
    limit = min(int(params.get("limit", 10)), 50)
    period = params.get("period", "")
    cache = load_cache()
    meetings = get_all_meetings(cache)
    
    if period:
        meetings = match_date_range(meetings, period)
    
    meetings = meetings[:limit]
    
    if not meetings:
        return "No meetings found."
    
    lines = [f"Found {len(meetings)} meeting(s):\n"]
    for m in meetings:
        lines.append(f"📅 **{m['title']}**")
        lines.append(f"   Date: {m['date']}")
        if m["attendees"]:
            lines.append(f"   Attendees: {', '.join(m['attendees'][:5])}")
        if m["has_transcript"]:
            lines.append(f"   ✓ Transcript available")
        lines.append(f"   ID: {m['id']}")
        lines.append("")
    
    return "\n".join(lines)


def tool_search_meetings(params: Dict) -> str:
    query = params.get("query", "").lower()
    limit = min(int(params.get("limit", 10)), 20)
    
    if not query:
        return "Please provide a search query."
    
    cache = load_cache()
    meetings = get_all_meetings(cache)
    
    results = []
    for m in meetings:
        score = 0
        title_lower = m["title"].lower()
        notes_lower = m["notes"].lower()
        attendees_str = " ".join(m["attendees"]).lower()
        
        if query in title_lower:
            score += 10
        if query in notes_lower:
            score += 5
        if query in attendees_str:
            score += 3
        
        # Also check individual words
        for word in query.split():
            if len(word) > 3:
                if word in title_lower:
                    score += 2
                if word in notes_lower:
                    score += 1
        
        if score > 0:
            results.append((score, m))
    
    results.sort(key=lambda x: x[0], reverse=True)
    results = results[:limit]
    
    if not results:
        return f"No meetings found matching '{query}'."
    
    lines = [f"Found {len(results)} meeting(s) matching '{query}':\n"]
    for score, m in results:
        lines.append(f"📅 **{m['title']}**")
        lines.append(f"   Date: {m['date']}")
        if m["attendees"]:
            lines.append(f"   Attendees: {', '.join(m['attendees'][:5])}")
        
        # Show relevant snippet from notes
        if m["notes"] and query.split()[0] in m["notes"].lower():
            idx = m["notes"].lower().find(query.split()[0])
            snippet = m["notes"][max(0, idx-50):idx+150].replace("\n", " ").strip()
            lines.append(f"   > ...{snippet}...")
        
        lines.append(f"   ID: {m['id']}")
        lines.append("")
    
    return "\n".join(lines)


def tool_get_meeting_details(params: Dict) -> str:
    meeting_id = params.get("meeting_id", "")
    if not meeting_id:
        return "Please provide a meeting_id."
    
    cache = load_cache()
    doc = cache["documents"].get(meeting_id)
    
    if not doc:
        # Try partial match
        for doc_id in cache["documents"]:
            if meeting_id in doc_id:
                doc = cache["documents"][doc_id]
                meeting_id = doc_id
                break
    
    if not doc:
        return f"Meeting '{meeting_id}' not found."
    
    meta = cache["meetingsMetadata"].get(meeting_id, {})
    trans = cache["transcripts"]
    m = build_meeting(meeting_id, doc, meta, trans)
    
    lines = [
        f"# {m['title']}",
        f"**Date:** {m['date']}",
        f"**Organizer:** {m['organizer'] or 'Unknown'}",
        "",
    ]
    
    if m["attendees"]:
        lines.append(f"**Attendees ({len(m['attendees'])}):**")
        for a in m["attendees"]:
            lines.append(f"  • {a}")
        lines.append("")
    
    if m["conference"]:
        lines.append(f"**Conference link:** {m['conference']}")
        lines.append("")
    
    if m["notes"]:
        lines.append("## Notes")
        lines.append(m["notes"])
        lines.append("")
    else:
        lines.append("_No notes available for this meeting._")
    
    if m["has_transcript"]:
        transcript_data = trans.get(meeting_id, [])
        if transcript_data and isinstance(transcript_data, list):
            lines.append("## Transcript excerpt")
            for utterance in transcript_data[:10]:
                if isinstance(utterance, dict):
                    speaker = utterance.get("source", "Unknown")
                    text = utterance.get("text", "")
                    lines.append(f"**{speaker}:** {text}")
            if len(transcript_data) > 10:
                lines.append(f"_...and {len(transcript_data) - 10} more utterances_")
    
    return "\n".join(lines)


def tool_get_action_items(params: Dict) -> str:
    """Extract action items from recent meetings using keyword patterns."""
    period = params.get("period", "this week")
    cache = load_cache()
    meetings = get_all_meetings(cache)
    meetings = match_date_range(meetings, period)
    
    action_patterns = [
        r"action[:\s]+(.+)",
        r"todo[:\s]+(.+)",
        r"to do[:\s]+(.+)",
        r"follow.?up[:\s]+(.+)",
        r"next step[s]?[:\s]+(.+)",
        r"\[\s*\]\s*(.+)",  # Markdown checkboxes
        r"- [ ] (.+)",
    ]
    
    all_actions = []
    for m in meetings:
        if not m["notes"]:
            continue
        for line in m["notes"].split("\n"):
            line = line.strip()
            if not line:
                continue
            for pattern in action_patterns:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    all_actions.append({
                        "meeting": m["title"],
                        "date": m["date"],
                        "action": match.group(1).strip() if match.lastindex else line,
                    })
                    break
    
    if not all_actions:
        return f"No action items found in meetings for '{period}'. Try asking for meeting details to review notes manually."
    
    lines = [f"## Action items from {period}\n"]
    current_meeting = None
    for item in all_actions:
        if item["meeting"] != current_meeting:
            current_meeting = item["meeting"]
            lines.append(f"**{item['meeting']}** ({item['date']})")
        lines.append(f"  ☐ {item['action']}")
    
    return "\n".join(lines)


def tool_get_statistics(params: Dict) -> str:
    cache = load_cache()
    meetings = get_all_meetings(cache)
    
    total = len(meetings)
    with_transcript = sum(1 for m in meetings if m["has_transcript"])
    
    # Meetings by week
    today = date.today()
    this_week = [m for m in meetings if m["created_at"] and
                 (today - datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")).date()).days < 7]
    this_month = [m for m in meetings if m["created_at"] and
                  (today - datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")).date()).days < 30]
    
    # Most frequent attendees
    all_attendees = []
    for m in meetings:
        all_attendees.extend(m["attendees"])
    
    from collections import Counter
    top_attendees = Counter(a for a in all_attendees if a).most_common(5)
    
    lines = [
        "## Granola Meeting Statistics\n",
        f"**Total meetings:** {total}",
        f"**With transcripts:** {with_transcript} ({round(with_transcript/total*100) if total else 0}%)",
        f"**This week:** {len(this_week)}",
        f"**This month:** {len(this_month)}",
        "",
        "**Most frequent meeting participants:**",
    ]
    for email, count in top_attendees:
        lines.append(f"  • {email}: {count} meetings")
    
    if meetings:
        lines.append(f"\n**Most recent:** {meetings[0]['title']} ({meetings[0]['date']})")
        lines.append(f"**Oldest on record:** {meetings[-1]['title']} ({meetings[-1]['date']})")
    
    return "\n".join(lines)


# ── MCP Protocol ─────────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "get_recent_meetings",
        "description": "Get recent meetings from Granola. Optionally filter by time period (today, yesterday, this week, last week, this month).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit":  {"type": "integer", "default": 10, "maximum": 50, "description": "Number of meetings to return"},
                "period": {"type": "string", "description": "Time filter: 'today', 'yesterday', 'this week', 'last week', 'this month'"},
            }
        }
    },
    {
        "name": "search_meetings",
        "description": "Search meetings by keyword across titles, notes, and attendees.",
        "inputSchema": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {"type": "string", "description": "Search term or topic"},
                "limit": {"type": "integer", "default": 10, "maximum": 20},
            }
        }
    },
    {
        "name": "get_meeting_details",
        "description": "Get full details, notes, and transcript for a specific meeting.",
        "inputSchema": {
            "type": "object",
            "required": ["meeting_id"],
            "properties": {
                "meeting_id": {"type": "string", "description": "Meeting ID from get_recent_meetings or search_meetings"},
            }
        }
    },
    {
        "name": "get_action_items",
        "description": "Extract action items and to-dos from recent meeting notes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "period": {"type": "string", "default": "this week", "description": "Time period: 'today', 'this week', 'last week', 'this month'"},
            }
        }
    },
    {
        "name": "get_statistics",
        "description": "Get statistics about your Granola meetings: total count, transcript coverage, most frequent participants.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
]

TOOL_MAP = {
    "get_recent_meetings":  tool_get_recent_meetings,
    "search_meetings":      tool_search_meetings,
    "get_meeting_details":  tool_get_meeting_details,
    "get_action_items":     tool_get_action_items,
    "get_statistics":       tool_get_statistics,
}


def handle_request(req: Dict) -> Dict:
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
            "serverInfo": {"name": "granola-mcp", "version": "1.0.0"}
        })

    elif method == "tools/list":
        return ok({"tools": TOOLS})

    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_params = params.get("arguments", {})
        
        if tool_name not in TOOL_MAP:
            return err(-32601, f"Unknown tool: {tool_name}")
        
        try:
            result_text = TOOL_MAP[tool_name](tool_params)
            return ok({
                "content": [{"type": "text", "text": result_text}],
                "isError": False
            })
        except Exception as e:
            log(f"Tool error in {tool_name}: {e}")
            return ok({
                "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                "isError": True
            })

    elif method == "notifications/initialized":
        return None  # No response needed

    else:
        return err(-32601, f"Method not found: {method}")


def main():
    log(f"Granola MCP Server starting. Cache: {CACHE_PATH}")
    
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
            log(f"JSON parse error: {e}")
        except Exception as e:
            log(f"Unexpected error: {e}")


if __name__ == "__main__":
    main()
