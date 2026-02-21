#!/usr/bin/env python3
"""
Generates personalised context files from user input during setup.
"""

import argparse
import os

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name")
    parser.add_argument("--role")
    parser.add_argument("--company")
    parser.add_argument("--location")
    parser.add_argument("--areas")
    parser.add_argument("--repo-dir", default=".")
    args = parser.parse_args()

    context_dir = os.path.join(args.repo_dir, "context")
    os.makedirs(context_dir, exist_ok=True)

    # ── CLAUDE.md ────────────────────────────────────────────────────────────
    claude_md = f"""# Claude Instructions — {args.name}'s Workspace

## Who I am
- Name: {args.name}
- Role: {args.role}
- Company: {args.company}
- Location: {args.location}

## My work context
- Main areas: {args.areas}

## How I work
- I value clear, concise communication — no fluff
- When reviewing docs or PRDs, be direct and critical, not generic
- Always flag if something sounds too vague or hand-wavy

## Task system rules
- Tasks live in `/tasks/inbox/` (new), `/tasks/today/` (active), `/tasks/done/` (completed)
- Each task is a markdown file with YAML front matter
- Every task has a unique ID in format T-001, T-002 etc.
- When I add a task in natural language, create the file automatically
- When I say "done with T-XXX", move the file to `/tasks/done/`, add completion date, update Notion
- Always show the task ID when listing or creating tasks

## Morning routine
- When I run `/morning`, execute the morning briefing script
- Generate today's task list from all files in `/tasks/today/` and `/tasks/inbox/` due today

## Context files
- If I ask for help with work-related topics, load `/context/profile.md`
- If I ask for writing feedback, load `/context/writing-style.md`

## Product documentation
- All product docs live in `/docs/` — search relevant subfolder when answering questions
- When I ask "what does our doc say about X", search all of `/docs/`
- After processing meeting notes with /meeting, check `/docs/` for answers to unanswered questions

## Notion
- When creating tasks, always create them in Notion AND as local markdown files
- Use `create_notion_task` or `create_notion_tasks_from_meeting` tools
"""
    with open(os.path.join(args.repo_dir, "CLAUDE.md"), "w") as f:
        f.write(claude_md)

    # ── profile.md ───────────────────────────────────────────────────────────
    profile_md = f"""# Work Profile — {args.name}

## Role
{args.role} at {args.company}

## Main work areas
{args.areas}

## Edit this file
Add more context as you go:
- Key projects and initiatives
- Important stakeholders
- Metrics you track
- Internal vocabulary / acronyms
- Past wins worth referencing
"""
    with open(os.path.join(context_dir, "profile.md"), "w") as f:
        f.write(profile_md)

    # ── writing-style.md ─────────────────────────────────────────────────────
    writing_md = f"""# Writing Style — {args.name}

## Tone
- Direct and confident
- No corporate jargon
- Concise — if a sentence can be cut, cut it

## Structure
- Lead with the point, then support it
- Short paragraphs — max 3-4 lines
- Bullet points only for genuinely parallel items

## What to flag when reviewing
- Vague claims without data
- Passive voice overuse
- Burying the lead
- Missing "so what" — every section should connect to an outcome

## Edit this file
Add your own preferences, the types of docs you write most,
and any specific style rules you want Claude to follow.
"""
    with open(os.path.join(context_dir, "writing-style.md"), "w") as f:
        f.write(writing_md)

    print(f"  Generated: CLAUDE.md")
    print(f"  Generated: context/profile.md")
    print(f"  Generated: context/writing-style.md")


if __name__ == "__main__":
    main()
