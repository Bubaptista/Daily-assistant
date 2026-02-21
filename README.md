# 🧠 Daily assistant

A personal productivity system that runs inside your terminal, powered by Claude Code.

Connects your meeting notes (Granola) and task manager (Notion) to an AI that knows your work context — so every meeting automatically becomes structured tasks, and every question you couldn't answer in the moment gets looked up in your own docs.

---

## What it does

**Every morning:**
```
/morning
```
Generates a prioritised task list with numeric IDs from all your active and due tasks.

**After every meeting:**
```
/meeting
```
- Pulls today's Granola meeting notes automatically
- Extracts action items you own
- Creates tasks in **Notion** + **local markdown** simultaneously
- Searches your product docs for any questions that came up in the meeting you couldn't answer

**Close a task:**
```
done with T-042
```
Moves it to done locally and updates status in Notion.

**Ask anything:**
```
what does our PRD say about the fallback auth flow?
show my open Notion tasks
new task: prep steering committee deck, high priority, due friday
search for meetings about [topic]
```

---

## How it works

```
Granola (meetings) ──┐
                     ├──► Claude Code ──► Notion tasks
Your docs (./docs/)  ──┘        │
                                └──► Local markdown tasks
```

All data stays **local on your machine**. No cloud uploads. No third-party services beyond Notion and Granola.

---

## Prerequisites

- macOS (Apple Silicon or Intel)
- [Claude Code](https://claude.ai/code) installed (`curl -fsSL https://claude.ai/install.sh | bash`)
- [Granola](https://granola.ai) installed and with at least one processed meeting
- A [Notion](https://notion.so) account with an internal integration token
- Python 3.9+

---

## Installation

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/meeting-os.git
cd meeting-os
```

### 2. Run setup

```bash
bash setup.sh
```

The setup script will:
- Ask for your name, role, company, and work areas
- Generate personalised context files (`CLAUDE.md`, `context/profile.md`)
- Check Granola is installed and accessible
- Ask for your Notion integration token
- Create a Tasks database in Notion with the right schema
- Configure both Granola and Notion as MCP servers in Claude Code

### 3. Start Claude Code

```bash
claude
```

---

## Getting your Notion token

1. Go to [notion.so/profile/integrations](https://notion.so/profile/integrations)
2. Click **New integration** → choose **Internal**
3. Name it anything (e.g. "meeting-os"), click **Save**
4. Copy the **Internal Integration Secret**
5. In Notion, open any page → `...` → **Connections** → find your integration → **Connect**

> ⚠️ Never commit your token. The setup script stores it in `~/.zshrc` as an environment variable and never writes it to any file in this repo.

---

## Daily workflow

| Command | What happens |
|---|---|
| `/morning` | Generates today's task briefing with T-XXX IDs |
| `/meeting` | Processes today's Granola notes → tasks in Notion + local |
| `done with T-042` | Closes task locally and in Notion |
| `new task: [description], due [date], priority [high/medium/low]` | Creates task in both places |
| `show my open Notion tasks` | Lists open tasks from Notion |
| `what does our doc say about X` | Searches `./docs/` for answers |

---

## Adding your product docs

Drop any `.md`, `.txt`, or `.pdf` into `./docs/work/` (or any subfolder you create).
Claude will search them automatically when relevant.

```
docs/
├── work/
│   ├── auth-prd-v2.md
│   ├── fraud-control-framework.md
│   └── q3-roadmap.md
└── personal/
    └── goals-2025.md
```

---

## Folder structure

```
meeting-os/
├── setup.sh                    ← one-time onboarding
├── CLAUDE.md                   ← generated: Claude's instructions (gitignored)
├── .task-ids.json              ← generated: task ID registry (gitignored)
├── context/
│   ├── profile.md              ← generated: your work profile (gitignored)
│   ├── writing-style.md        ← generated: your writing preferences (gitignored)
│   └── templates/              ← template files shown during setup
├── tasks/
│   ├── inbox/                  ← new tasks
│   ├── today/                  ← active tasks + daily briefings
│   └── done/                   ← completed tasks
├── docs/
│   ├── work/                   ← your product docs (gitignored)
│   └── personal/               ← personal reference docs (gitignored)
├── scripts/
│   ├── morning.py              ← briefing generator
│   └── generate_context.py     ← context file generator (used by setup)
├── granola-mcp/
│   ├── granola_mcp_server.py   ← MCP server for Granola
│   └── setup_granola_mcp.py    ← configures Claude Code
├── notion-mcp/
│   ├── notion_mcp_server.py    ← MCP server for Notion
│   └── setup_notion_mcp.py     ← configures Claude Code
└── notion-setup/
    └── create_database.py      ← creates Tasks DB in Notion
```

---

## Troubleshooting

**Granola cache not found**
→ Open Granola and let it process your calendar. Then run:
```bash
python3 granola-mcp/setup_granola_mcp.py
```

**Notion tasks not creating**
→ Make sure your integration is connected to the right page in Notion
→ Re-run: `python3 notion-setup/create_database.py`

**Claude Code doesn't see the MCP tools**
→ Restart Claude Code completely: `/exit` then `claude` again
→ Check `~/.claude.json` contains both `granola` and `notion` under `mcpServers`

**Token errors**
→ Run `echo $NOTION_TOKEN` to verify the token is set
→ If empty: `source ~/.zshrc`

---

## Customising your context

The generated files are yours to edit:

- **`CLAUDE.md`** — Claude's global instructions. Add anything you want Claude to always know.
- **`context/profile.md`** — Your work context. Add projects, stakeholders, metrics, vocabulary.
- **`context/writing-style.md`** — How Claude should write and review for you.

At the end of any session, ask Claude:
```
what did you learn today that we should document?
```
Claude will suggest updates to your context files based on your conversation.

---

## Credits

Built on top of:
- [Claude Code](https://claude.ai/code) by Anthropic
- [Granola](https://granola.ai) for meeting intelligence
- [Notion API](https://developers.notion.com)
- Inspired by [Teresa Torres'](https://www.producttalk.org) Claude Code workflow

---

## Licence

MIT
