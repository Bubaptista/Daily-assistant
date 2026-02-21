#!/usr/bin/env python3
"""
Morning Briefing Script
Scans task files, assigns IDs, generates daily to-do list.
"""

import os
import glob
import json
from datetime import date, datetime
import re

TASKS_DIR   = os.path.join(os.path.dirname(__file__), '..', 'tasks')
ID_REGISTRY = os.path.join(os.path.dirname(__file__), '..', '.task-ids.json')
TODAY       = date.today()
TODAY_STR   = TODAY.strftime('%Y-%m-%d')
TODAY_DISPLAY = TODAY.strftime('%A, %B %d %Y')


def load_registry():
    if os.path.exists(ID_REGISTRY):
        with open(ID_REGISTRY, 'r') as f:
            return json.load(f)
    return {"next_id": 1, "tasks": {}}


def save_registry(registry):
    with open(ID_REGISTRY, 'w') as f:
        json.dump(registry, f, indent=2)


def inject_id_into_file(filepath, task_id):
    try:
        with open(filepath, 'r') as f:
            content = f.read()
        if 'id:' in content:
            return
        content = re.sub(r'^---\n', f'---\nid: {task_id}\n', content, count=1)
        with open(filepath, 'w') as f:
            f.write(content)
    except Exception:
        pass


def get_or_assign_id(filepath, registry):
    rel = os.path.relpath(filepath, os.path.join(os.path.dirname(__file__), '..'))
    if rel not in registry["tasks"]:
        task_id = f"T-{registry['next_id']:03d}"
        registry["tasks"][rel] = task_id
        registry["next_id"] += 1
        inject_id_into_file(filepath, task_id)
    return registry["tasks"][rel]


def parse_task_file(filepath, registry):
    with open(filepath, 'r') as f:
        content = f.read()

    task = {
        'file':     filepath,
        'id':       '',
        'title':    os.path.splitext(os.path.basename(filepath))[0].replace('-', ' ').title(),
        'due':      None,
        'priority': 'medium',
        'area':     'general',
        'notes':    '',
        'status':   'open',
    }

    fm_match = re.match(r'^---\n(.*?)\n---\n?(.*)', content, re.DOTALL)
    if fm_match:
        front_matter = fm_match.group(1)
        body = fm_match.group(2).strip()
        for line in front_matter.split('\n'):
            if ':' in line:
                key, _, value = line.partition(':')
                key   = key.strip()
                value = value.strip().strip('"').strip("'")
                if key in task:
                    task[key] = value
        task['notes'] = body

    task['id'] = get_or_assign_id(filepath, registry)
    return task


def get_tasks_from_folder(folder, registry):
    pattern = os.path.join(TASKS_DIR, folder, '*.md')
    tasks = []
    for f in glob.glob(pattern):
        if not os.path.basename(f).startswith('20'):
            tasks.append(parse_task_file(f, registry))
    return tasks


def is_due_today(task):
    if not task['due']:
        return False
    try:
        return datetime.strptime(task['due'], '%Y-%m-%d').date() <= TODAY
    except ValueError:
        return False


def priority_order(task):
    return {'high': 0, 'medium': 1, 'low': 2}.get(task['priority'], 1)


def generate_briefing():
    registry = load_registry()

    inbox_tasks = get_tasks_from_folder('inbox', registry)
    today_tasks = get_tasks_from_folder('today', registry)
    save_registry(registry)

    due_today = [t for t in inbox_tasks if is_due_today(t)]
    active    = sorted(today_tasks, key=priority_order)
    overdue   = [t for t in inbox_tasks
                 if t['due'] and not is_due_today(t)
                 and datetime.strptime(t['due'], '%Y-%m-%d').date() < TODAY]

    lines = [
        f"# Morning Briefing — {TODAY_DISPLAY}",
        "", "---", "",
    ]

    if active:
        lines.append("## 🎯 Active Today")
        for t in active:
            icon = {'high': '🔴', 'medium': '🟡', 'low': '🟢'}.get(t['priority'], '🟡')
            lines.append(f"- [ ] `{t['id']}` {icon} **{t['title']}**")
            if t['notes']:
                lines.append(f"  > {t['notes'][:100]}")
        lines.append("")

    if due_today:
        lines.append("## 📅 Due Today (from inbox)")
        for t in due_today:
            lines.append(f"- [ ] `{t['id']}` **{t['title']}** _(due today)_")
        lines.append("")

    if overdue:
        lines.append("## ⚠️ Overdue")
        for t in overdue:
            lines.append(f"- [ ] `{t['id']}` **{t['title']}** _(was due {t['due']})_")
        lines.append("")

    if not active and not due_today and not overdue:
        lines.append("## ✅ No tasks for today")
        lines.append("")
        lines.append('Use Claude to add tasks: _"new task, [description], due [date]"_')
        lines.append("")

    lines += [
        "---", "",
        f'_Generated at {datetime.now().strftime("%H:%M")} · Say "done with T-XXX" to close a task_',
    ]

    output_path = os.path.join(TASKS_DIR, 'today', f'{TODAY_STR}.md')
    with open(output_path, 'w') as f:
        f.write('\n'.join(lines))

    print(f"✅ Morning briefing saved to tasks/today/{TODAY_STR}.md")
    print(f"\n{'='*50}")
    print('\n'.join(lines))
    return output_path


if __name__ == '__main__':
    generate_briefing()
