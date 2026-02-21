#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# meeting-os setup
# One-time onboarding script for new users
# ─────────────────────────────────────────────────────────────────────────────

set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🧠  meeting-os setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── Step 1: Collect user info ────────────────────────────────────────────────
echo -e "${BLUE}Step 1/5 — About you${NC}"
echo ""
read -p "  Your name: " USER_NAME
read -p "  Your role (e.g. Head of Product): " USER_ROLE
read -p "  Your company: " USER_COMPANY
read -p "  Your location (e.g. Barcelona, Spain): " USER_LOCATION
echo ""
read -p "  Describe your main work areas (e.g. payments, fraud, auth): " USER_AREAS
echo ""

# ── Step 2: Check Granola ────────────────────────────────────────────────────
echo -e "${BLUE}Step 2/5 — Granola${NC}"
CACHE="$HOME/Library/Application Support/Granola/cache-v3.json"
if [ -f "$CACHE" ]; then
  SIZE=$(du -sh "$CACHE" | cut -f1)
  echo -e "  ${GREEN}✅ Granola cache found ($SIZE)${NC}"
  GRANOLA_OK=true
else
  echo -e "  ${YELLOW}⚠️  Granola cache not found.${NC}"
  echo "     Install Granola from granola.ai and open it at least once."
  echo "     You can continue setup and come back to this later."
  GRANOLA_OK=false
fi
echo ""

# ── Step 3: Notion token ─────────────────────────────────────────────────────
echo -e "${BLUE}Step 3/5 — Notion${NC}"
echo "  Create an internal integration at: https://notion.so/profile/integrations"
echo "  Then connect it to a Notion page (open page → ... → Connections)"
echo ""
read -p "  Paste your Notion integration token: " NOTION_TOKEN
echo ""

# Validate token format
if [[ ! "$NOTION_TOKEN" == ntn_* ]] && [[ ! "$NOTION_TOKEN" == secret_* ]]; then
  echo -e "  ${YELLOW}⚠️  Token format looks unexpected. Continuing anyway...${NC}"
fi

# Store token in .zshrc / .bashrc
SHELL_RC="$HOME/.zshrc"
if [ -f "$HOME/.bashrc" ] && [ ! -f "$HOME/.zshrc" ]; then
  SHELL_RC="$HOME/.bashrc"
fi

# Remove old token if exists
sed -i '' '/NOTION_TOKEN/d' "$SHELL_RC" 2>/dev/null || true
echo "export NOTION_TOKEN=\"$NOTION_TOKEN\"" >> "$SHELL_RC"
export NOTION_TOKEN="$NOTION_TOKEN"
echo -e "  ${GREEN}✅ Token saved to $SHELL_RC${NC}"
echo ""

# ── Step 4: Generate personal context files ──────────────────────────────────
echo -e "${BLUE}Step 4/5 — Generating your context files${NC}"

python3 "$REPO_DIR/scripts/generate_context.py" \
  --name "$USER_NAME" \
  --role "$USER_ROLE" \
  --company "$USER_COMPANY" \
  --location "$USER_LOCATION" \
  --areas "$USER_AREAS" \
  --repo-dir "$REPO_DIR"

echo -e "  ${GREEN}✅ Context files generated${NC}"
echo ""

# ── Step 5: Notion database + MCP setup ─────────────────────────────────────
echo -e "${BLUE}Step 5/5 — Notion database + Claude Code MCP${NC}"
python3 "$REPO_DIR/notion-setup/create_database.py" --company "$USER_COMPANY"
python3 "$REPO_DIR/notion-mcp/setup_notion_mcp.py"

if [ "$GRANOLA_OK" = true ]; then
  python3 "$REPO_DIR/granola-mcp/setup_granola_mcp.py"
  echo -e "  ${GREEN}✅ Granola MCP configured${NC}"
fi

# ── Done ─────────────────────────────────────────────────────────────────────
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo -e "  ${GREEN}✅ Setup complete, $USER_NAME!${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "  Start your system:"
echo ""
echo -e "    ${BLUE}cd $(pwd) && claude${NC}"
echo ""
echo "  Daily commands:"
echo "    /morning  — daily task briefing"
echo "    /meeting  — process today's meetings → tasks in Notion"
echo ""
echo "  Add your product docs to: ./docs/"
echo "  Drop any .md, .txt, or .pdf and Claude will search them automatically."
echo ""
if [ "$GRANOLA_OK" = false ]; then
  echo -e "  ${YELLOW}⚠️  Granola not found. After installing, run:${NC}"
  echo "     python3 granola-mcp/setup_granola_mcp.py"
  echo ""
fi
