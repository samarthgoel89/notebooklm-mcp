<p align="center">
  <img src="https://www.gstatic.com/notebooklm/logo-64.png" alt="NotebookLM" width="64" height="64">
</p>

<h1 align="center">NotebookLM MCP Server</h1>

<p align="center">
  <strong>Complete MCP server for Google NotebookLM</strong><br>
  <em>71 tools — every feature, one server</em>
</p>

<p align="center">
  <a href="#features">Features</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#tools">Tools</a> •
  <a href="#configuration">Configuration</a> •
  <a href="#authentication">Authentication</a>
</p>

---

A comprehensive [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server that wraps [notebooklm-py](https://github.com/teng-lin/notebooklm-py) to provide complete, programmatic access to **all** Google NotebookLM features.

Works with any MCP client: **Hermes Agent**, **Claude Code**, **Claude Desktop**, **Cursor**, **Windsurf**, **Cline**, **n8n**, and more.

## Features

| Category | Capabilities |
|----------|-------------|
| **Notebooks** | List, create, rename, delete, AI summary, metadata export |
| **Sources** | URL, file upload, text, YouTube, Google Drive, web research (fast/deep), fulltext extraction, AI guide, refresh, clean duplicates |
| **Chat & Q&A** | Citation-grounded Q&A, conversation history, chat persona configuration |
| **Audio** | 4 formats (deep-dive, brief, critique, debate), 3 lengths, 50+ languages |
| **Video** | 3 formats (explainer, brief, cinematic/Veo 3), 9 visual styles |
| **Slide Decks** | Detailed/presenter format, PDF/PPTX export, individual slide revision |
| **Quizzes** | Configurable quantity & difficulty, export as JSON/Markdown/HTML |
| **Flashcards** | Configurable quantity & difficulty, export as JSON/Markdown/HTML |
| **Infographics** | 3 orientations, 3 detail levels, 11 visual styles |
| **Reports** | Briefing doc, study guide, blog post, or custom templates |
| **Data Tables** | Natural language → structured CSV |
| **Mind Maps** | Hierarchical JSON |
| **Notes** | Create, read, update, delete within notebooks |
| **Sharing** | Public links, user permissions (viewer/editor), view level control |
| **Language** | 50+ supported languages for generation |

### 🔥 Beyond the Web UI

Features the web interface doesn't expose:
- Quizzes & flashcards as structured JSON/Markdown/HTML
- Mind map data extraction (hierarchical JSON)
- Data table CSV export
- Slide deck as PPTX (web UI only offers PDF)
- Slide revision with natural language prompts
- Report template customization
- Source fulltext access
- Batch downloads
- Programmatic sharing

## Quick Start

### Prerequisites
- Python 3.11+
- Google account with [NotebookLM](https://notebooklm.google.com) access
- [`uv`](https://docs.astral.sh/uv/) (recommended) or pip

### Installation

```bash
# Clone the repo
git clone https://github.com/yourusername/notebooklm-mcp.git
cd notebooklm-mcp

# Create venv and install
uv venv
uv pip install "notebooklm-py[browser]>=0.6.0" "mcp[cli]>=1.0.0"
playwright install chromium
```

### Authentication

```bash
# Interactive login (opens browser -- requires display)
notebooklm login

# Or import cookies from existing browser
notebooklm login --browser-cookies chrome
```

### Run the Server

```bash
# stdio (default -- for MCP clients)
uv run server.py

# HTTP transport (for REST API / n8n / remote access)
uv run server.py --transport http --port 8000
```

## Configuration

### Hermes Agent

Add to your `config.yaml`:

```yaml
mcp_servers:
  notebooklm:
    command: /path/to/venv/bin/python3
    args:
    - /path/to/notebooklm-mcp/server.py
    timeout: 600
    connect_timeout: 120
```

Then run `/reload-mcp` in your conversation.

### Claude Code

```json
{
  "mcpServers": {
    "notebooklm": {
      "command": "uv",
      "args": ["run", "/path/to/notebooklm-mcp/server.py"]
    }
  }
}
```

### Claude Desktop

Add to `claude_desktop_config.json` (same format as above).

## Tools

The server exposes **71 tools** across all NotebookLM features:

| Tool | Description |
|------|-------------|
| `notebooklm_list_notebooks` | List all notebooks |
| `notebooklm_create_notebook` | Create a new notebook |
| `notebooklm_rename_notebook` | Rename a notebook |
| `notebooklm_delete_notebook` | Delete a notebook |
| `notebooklm_get_notebook_summary` | AI-generated notebook summary |
| `notebooklm_get_notebook_metadata` | Export notebook metadata |
| `notebooklm_add_source` | Add URL/file/text/YouTube source |
| `notebooklm_add_drive_source` | Add Google Drive source |
| `notebooklm_add_research` | Web/Drive research with auto-import |
| `notebooklm_list_sources` | List sources in a notebook |
| `notebooklm_get_source` | Get source details |
| `notebooklm_get_source_fulltext` | Get full indexed text |
| `notebooklm_get_source_guide` | AI source summary & keywords |
| `notebooklm_refresh_source` | Refresh URL/Drive source |
| `notebooklm_ask` | Citation-grounded Q&A |
| `notebooklm_configure_chat` | Configure chat persona |
| `notebooklm_generate_audio` | Generate podcast |
| `notebooklm_generate_video` | Generate video overview |
| `notebooklm_generate_cinematic_video` | Generate Veo 3 cinematic video |
| `notebooklm_generate_slide_deck` | Generate slide deck |
| `notebooklm_revise_slide` | Revise an individual slide |
| `notebooklm_generate_quiz` | Generate quiz |
| `notebooklm_generate_flashcards` | Generate flashcards |
| `notebooklm_generate_infographic` | Generate infographic |
| `notebooklm_generate_report` | Generate report |
| `notebooklm_generate_data_table` | Generate data table |
| `notebooklm_generate_mind_map` | Generate mind map JSON |
| `notebooklm_download_*` | Download any generated artifact |
| `notebooklm_share_*` | Full sharing controls |
| `notebooklm_list_notes` | List/manage notes |
| `notebooklm_auth_check` | Check auth status |

## License

MIT

---

Built with [notebooklm-py](https://github.com/teng-lin/notebooklm-py) and [FastMCP](https://github.com/jlowin/fastmcp).
