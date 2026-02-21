#!/usr/bin/env python3
"""
Creates a Tasks database in Notion for the current user.
Reads NOTION_TOKEN from environment.
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

TOKEN  = os.environ.get("NOTION_TOKEN", "")
CONFIG = Path.home() / ".meeting-os-config.json"


def notion_request(method, path, body=None):
    if not TOKEN:
        print("ERROR: NOTION_TOKEN not set.")
        sys.exit(1)
    url  = f"https://api.notion.com/v1{path}"
    data = json.dumps(body).encode() if body else None
    req  = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        print(f"Notion API error {e.code}: {e.read().decode()}")
        sys.exit(1)


def find_parent_page():
    result = notion_request("POST", "/search", {
        "filter": {"value": "page", "property": "object"},
        "page_size": 10
    })
    pages = result.get("results", [])
    if not pages:
        print("No pages found. Connect your integration to a Notion page first.")
        sys.exit(1)
    return pages[0]


def create_tasks_database(parent_id, company):
    db_name = f"{company} Tasks" if company else "Tasks"
    return notion_request("POST", "/databases", {
        "parent": {"type": "page_id", "page_id": parent_id},
        "icon":   {"type": "emoji", "emoji": "✅"},
        "title":  [{"type": "text", "text": {"content": db_name}}],
        "properties": {
            "Task":     {"title": {}},
            "Status":   {"select": {"options": [
                {"name": "To Do",       "color": "gray"},
                {"name": "In Progress", "color": "blue"},
                {"name": "Done",        "color": "green"},
                {"name": "Blocked",     "color": "red"},
            ]}},
            "Priority": {"select": {"options": [
                {"name": "High",   "color": "red"},
                {"name": "Medium", "color": "yellow"},
                {"name": "Low",    "color": "gray"},
            ]}},
            "Area":           {"rich_text": {}},
            "Due Date":       {"date": {}},
            "Meeting Source": {"rich_text": {}},
            "Notes":          {"rich_text": {}},
        }
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--company", default="")
    args = parser.parse_args()

    print("  Finding accessible Notion pages...")
    parent = find_parent_page()

    print("  Creating Tasks database...")
    db     = create_tasks_database(parent["id"], args.company)
    db_id  = db["id"]
    db_url = db.get("url", "")

    config = {}
    if CONFIG.exists():
        try:
            with open(CONFIG) as f:
                config = json.load(f)
        except Exception:
            pass
    config["notion_tasks_db_id"] = db_id
    with open(CONFIG, "w") as f:
        json.dump(config, f, indent=2)
    CONFIG.chmod(0o600)

    print(f"  Database created: {db_url}")
    print(f"  Config saved: {CONFIG}")


if __name__ == "__main__":
    main()
