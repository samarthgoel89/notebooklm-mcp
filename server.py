#!/usr/bin/env python3
"""
notebooklm-mcp — Complete MCP Server for Google NotebookLM.

Wraps notebooklm-py (v0.6.0) as a Model Context Protocol server.
All 65+ tools covering notebooks, sources, Q&A, audio/video/slide generation,
quizzes, flashcards, mind maps, reports, data tables, infographics, notes,
sharing, profiles, and language settings.

Usage:
    # stdio (default — for MCP clients like Hermes Agent, Claude Code, etc.)
    uv run server.py
    # or: python3 server.py

    # HTTP transport (for REST API access)
    uv run server.py --transport http --port 8000
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from enum import Enum
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

# ── Configuration ──────────────────────────────────────────────────────────

VENV_DIR = Path(__file__).resolve().parent / ".venv"
# Try several common locations for the notebooklm CLI
CLI_CANDIDATES = [
    VENV_DIR / "bin" / "notebooklm",
    Path(os.environ.get("HOME", "/root")) / ".local" / "bin" / "notebooklm",
    Path("/opt/data/notebooklm-mcp-venv/bin/notebooklm"),
    # Fallback: hope it's on PATH
]

NOTEBOOKLM_CLI = None
for c in CLI_CANDIDATES:
    if c.exists():
        NOTEBOOKLM_CLI = str(c)
        break
if NOTEBOOKLM_CLI is None:
    # Try PATH
    import shutil
    on_path = shutil.which("notebooklm")
    if on_path:
        NOTEBOOKLM_CLI = on_path
    else:
        print("ERROR: notebooklm CLI not found. Install notebooklm-py first.", file=sys.stderr)
        print(f"  uv pip install notebooklm-py", file=sys.stderr)
        sys.exit(1)

STORAGE_DIR = Path.home() / ".notebooklm"

# ── FastMCP Server Setup ──────────────────────────────────────────────────

mcp = FastMCP(
    "NotebookLM MCP Server",
    instructions="Complete MCP server for Google NotebookLM — notebooks, sources, Q&A, audio/video/slide generation, quizzes, flashcards, mind maps, reports, data tables, infographics, notes, sharing, profiles, and language settings.",
)


# ── Helpers ────────────────────────────────────────────────────────────────

def _run_notebooklm(*args: str, timeout: int = 600, **kwargs: str) -> dict[str, Any]:
    """Run a notebooklm CLI command and return parsed JSON result.

    All commands use ``--json`` for structured output.
    Extra keyword arguments are passed as ``--key=value`` CLI flags.
    """
    cmd = [NOTEBOOKLM_CLI, *args, "--json"]
    for k, v in kwargs.items():
        flag = k.replace("_", "-")
        if v is not None and v is not False:
            if isinstance(v, bool):
                cmd.append(f"--{flag}")
            else:
                cmd.append(f"--{flag}={v}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ},
        )

        if result.returncode != 0:
            stderr = result.stderr.strip()
            stdout = result.stdout.strip()
            error_msg = stderr or stdout or f"Command failed with code {result.returncode}"
            return {"status": "error", "error": error_msg, "stderr": stderr, "stdout": stdout}

        stdout = result.stdout.strip()
        if not stdout:
            return {"status": "ok", "data": {}}

        # Try to parse as JSON
        try:
            data = json.loads(stdout)
            return {"status": "ok", "data": data}
        except json.JSONDecodeError:
            # Sometimes output has mixed content — try to find JSON
            # Or return as raw text
            return {"status": "ok", "data": {"raw": stdout}}

    except subprocess.TimeoutExpired:
        return {"status": "error", "error": f"Command timed out after {timeout}s"}
    except FileNotFoundError:
        return {"status": "error", "error": f"notebooklm CLI not found at {NOTEBOOKLM_CLI}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def _prepare_kwargs(kwargs: dict[str, Any], exclude: set[str] | None = None) -> dict[str, Any]:
    """Convert Python-style kwargs to CLI-style, dropping None values."""
    exclude = exclude or set()
    return {k: v for k, v in kwargs.items() if v is not None and k not in exclude}


def _optional_notebook(kwargs: dict[str, Any]) -> dict[str, Any]:
    """Return kwargs with optional notebook_id excluded from CLI args (handled separately)."""
    return _prepare_kwargs(kwargs, exclude={"notebook_id"})


def _notebook_flag(notebook_id: str | None) -> list[str]:
    """Return CLI flags for --notebook if set."""
    return ["-n", notebook_id] if notebook_id else []


def _source_flags(source_ids: list[str] | None) -> list[str]:
    """Return CLI flags for -s (source filters)."""
    flags = []
    if source_ids:
        for sid in source_ids:
            flags.extend(["-s", sid])
    return flags


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Notebook Management
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_list_notebooks",
    description="List all NotebookLM notebooks. Returns a list of notebooks with their IDs, titles, and source counts.",
)
def list_notebooks() -> str:
    result = _run_notebooklm("list")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_create_notebook",
    description="Create a new empty notebook with a given title. Returns the new notebook's ID and metadata.",
)
def create_notebook(title: str) -> str:
    result = _run_notebooklm("create", title)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_rename_notebook",
    description="Rename an existing notebook. Provide notebook_id (or partial prefix) and the new title.",
)
def rename_notebook(notebook_id: str, title: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "rename", title)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_delete_notebook",
    description="Permanently delete a notebook and all its sources. Provide notebook_id (or partial prefix).",
)
def delete_notebook(notebook_id: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "delete")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_notebook_summary",
    description="Get AI-generated summary and insights for a notebook. Provide notebook_id (or partial prefix).",
)
def get_notebook_summary(notebook_id: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "summary")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_notebook_metadata",
    description="Export notebook metadata including sources list. Provide notebook_id (or partial prefix).",
)
def get_notebook_metadata(notebook_id: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "metadata")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_status",
    description="Show current NotebookLM context status: active notebook, conversation, and session state.",
)
def status() -> str:
    result = _run_notebooklm("status")
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Source Management
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_add_source",
    description="Add a source to a notebook. Auto-detects type (URL, text, file, YouTube). "
                "Provide source content (URL, file path, or text) and optionally specify type, title, and MIME type.",
)
def add_source(
    content: str,
    notebook_id: str | None = None,
    source_type: str | None = None,
    title: str | None = None,
    mime_type: str | None = None,
    timeout: float | None = None,
) -> str:
    args = _notebook_flag(notebook_id)
    if source_type:
        args.extend(["--type", source_type])
    if title:
        args.extend(["--title", title])
    if mime_type:
        args.extend(["--mime-type", mime_type])
    if timeout is not None:
        args.extend(["--timeout", str(timeout)])
    result = _run_notebooklm("source", "add", *[str(a) for a in args], content)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_add_drive_source",
    description="Add a Google Drive document as a source. "
                "Provide the file_id from Google Drive and a title for the source.",
)
def add_drive_source(
    file_id: str,
    title: str,
    notebook_id: str | None = None,
    mime_type: str | None = None,
) -> str:
    args = _notebook_flag(notebook_id)
    if mime_type:
        args.extend(["--mime-type", mime_type])
    result = _run_notebooklm("source", "add-drive", *[str(a) for a in args], file_id, title)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_add_research",
    description="Search the web or Google Drive and add sources from results. "
                "Provide a query string. Supports fast/deep modes and importing all or cited sources only.",
)
def add_research(
    query: str,
    notebook_id: str | None = None,
    search_from: str | None = None,
    mode: str | None = None,
    import_all: bool = False,
    cited_only: bool = False,
    no_wait: bool = False,
    timeout: int | None = None,
) -> str:
    args = _notebook_flag(notebook_id)
    if search_from:
        args.extend(["--from", search_from])
    if mode:
        args.extend(["--mode", mode])
    if import_all:
        args.append("--import-all")
    if cited_only:
        args.append("--cited-only")
    if no_wait:
        args.append("--no-wait")
    if timeout is not None:
        args.extend(["--timeout", str(timeout)])
    result = _run_notebooklm("source", "add-research", *[str(a) for a in args], query)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_list_sources",
    description="List all sources in a notebook. Returns source IDs, titles, types, and processing status.",
)
def list_sources(notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "list", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_source",
    description="Get details about a specific source. Provide source_id (or partial prefix) and optionally notebook_id.",
)
def get_source(source_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "get", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_source_fulltext",
    description="Get the full indexed text content extracted by NotebookLM from a source. "
                "Provide source_id (or partial prefix). Returns the raw text AI can work with.",
)
def get_source_fulltext(source_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "fulltext", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_source_guide",
    description="Get AI-generated summary and keywords for a source. "
                "Provide source_id (or partial prefix). Returns AI's analysis of what the source covers.",
)
def get_source_guide(source_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "guide", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_refresh_source",
    description="Refresh a URL or Google Drive source to get the latest version. "
                "Provide source_id (or partial prefix). Only works for URL and Drive sources.",
)
def refresh_source(source_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "refresh", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_rename_source",
    description="Rename a source. Provide source_id (or partial prefix) and new title.",
)
def rename_source(source_id: str, title: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "rename", *[str(a) for a in args], source_id, title)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_delete_source",
    description="Delete a source from a notebook. Provide source_id (or partial prefix).",
)
def delete_source(source_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "delete", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_check_source_stale",
    description="Check if a URL or Drive source needs to be refreshed. "
                "Returns the source's freshness status."
)
def check_source_stale(source_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "stale", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_wait_source",
    description="Wait for a source to finish processing. Polls until ready or failed. "
                "Provide source_id (or partial prefix) and optional timeout in seconds."
)
def wait_source(source_id: str, notebook_id: str | None = None, timeout: int = 300) -> str:
    args = _notebook_flag(notebook_id) + ["--timeout", str(timeout)]
    result = _run_notebooklm("source", "wait", *[str(a) for a in args], source_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_clean_sources",
    description="Automatically remove duplicate, error, and access-blocked sources from a notebook.",
)
def clean_sources(notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("source", "clean", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Chat & Q&A
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_ask",
    description="Ask a question grounded in notebook sources. "
                "Provide a question and optionally notebook_id. Returns citation-backed answers.",
)
def ask(question: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("ask", *[str(a) for a in args], question)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_configure_chat",
    description="Configure chat persona, goal, style and response length for Q&A. "
                "Options: goal (default/creative/precise/summarize), style (default/consistent), "
                "response_length (concise/balanced/detailed).",
)
def configure_chat(
    notebook_id: str | None = None,
    goal: str | None = None,
    response_length: str | None = None,
) -> str:
    args = _notebook_flag(notebook_id)
    if goal:
        args.extend(["--goal", goal])
    if response_length:
        args.extend(["--response-length", response_length])
    result = _run_notebooklm("configure", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_chat_history",
    description="Get conversation history for a notebook. Optionally save the history as a note.",
)
def get_chat_history(notebook_id: str | None = None, save_as_note: bool = False) -> str:
    args = _notebook_flag(notebook_id)
    if save_as_note:
        args.append("--save")
    result = _run_notebooklm("history", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Research Management
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_research_status",
    description="Check the status of an ongoing web/drive research session for a notebook. "
                "Non-blocking — returns current state without waiting."
)
def research_status(notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("research", "status", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_research_wait",
    description="Block until an ongoing research session completes. "
                "Optionally import all found sources on completion. "
                "Provide optional timeout in seconds.",
)
def research_wait(
    notebook_id: str | None = None,
    import_all: bool = False,
    timeout: int = 1800,
) -> str:
    args = _notebook_flag(notebook_id) + ["--timeout", str(timeout)]
    if import_all:
        args.append("--import-all")
    result = _run_notebooklm("research", "wait", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Artifact Management
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_list_artifacts",
    description="List all generated artifacts (audio, video, slides, quizzes, etc.) in a notebook. "
                "Can filter by artifact type.",
)
def list_artifacts(notebook_id: str | None = None, artifact_type: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    if artifact_type:
        args.extend(["--type", artifact_type])
    result = _run_notebooklm("artifact", "list", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_artifact",
    description="Get details about a specific artifact. Provide artifact_id (or partial prefix).",
)
def get_artifact(artifact_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("artifact", "get", *[str(a) for a in args], artifact_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_rename_artifact",
    description="Rename an existing artifact. Provide artifact_id (or partial prefix) and new name.",
)
def rename_artifact(artifact_id: str, name: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("artifact", "rename", *[str(a) for a in args], artifact_id, name)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_delete_artifact",
    description="Delete a generated artifact. Provide artifact_id (or partial prefix). "
                "Warning: this cannot be undone.",
)
def delete_artifact(artifact_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("artifact", "delete", *[str(a) for a in args], artifact_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_export_artifact",
    description="Export a generated artifact to Google Docs or Google Sheets. "
                "Provide artifact_id (or partial prefix). Only works for compatible artifact types.",
)
def export_artifact(artifact_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("artifact", "export", *[str(a) for a in args], artifact_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_poll_artifact",
    description="Single non-blocking check on artifact generation status. "
                "Returns current state: pending, processing, completed, or failed.",
)
def poll_artifact(artifact_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("artifact", "poll", *[str(a) for a in args], artifact_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_wait_artifact",
    description="Block until artifact generation finishes. Polls periodically until done or timeout. "
                "Provide artifact_id (or partial prefix) and optional timeout in seconds.",
)
def wait_artifact(artifact_id: str, notebook_id: str | None = None, timeout: int = 600) -> str:
    args = _notebook_flag(notebook_id) + ["--timeout", str(timeout)]
    result = _run_notebooklm("artifact", "wait", *[str(a) for a in args], artifact_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_artifact_suggestions",
    description="Get AI-suggested report topics based on notebook content. "
                "Useful for brainstorming what content to generate from your sources.",
)
def get_artifact_suggestions(notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("artifact", "suggestions", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Content Generation
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_generate_audio",
    description="Generate an audio overview (AI podcast) from notebook sources. "
                "Options: format (deep-dive, brief, critique, debate), length (short, default, long), "
                "language, and optional source filters. Returns artifact ID for later download.",
)
def generate_audio(
    description: str = "",
    notebook_id: str | None = None,
    format: str | None = None,
    length: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 1200,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if format:
        args.extend(["--format", format])
    if length:
        args.extend(["--length", length])
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "audio", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_video",
    description="Generate a video overview from notebook sources. "
                "Options: format (explainer, brief, cinematic), style (auto, classic, whiteboard, "
                "kawaii, anime, watercolor, retro-print, heritage, paper-craft), "
                "custom style_prompt, language, and source filters. "
                "Cinematic format uses Veo 3 AI (takes ~30-40 min, requires AI Ultra).",
)
def generate_video(
    description: str = "",
    notebook_id: str | None = None,
    format: str | None = None,
    style: str | None = None,
    style_prompt: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 1800,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if format:
        args.extend(["--format", format])
    if style:
        args.extend(["--style", style])
    if style_prompt:
        args.extend(["--style-prompt", style_prompt])
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "video", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_cinematic_video",
    description="Generate a cinematic video overview (AI-generated documentary footage using Veo 3). "
                "Alias for generate video with format=cinematic. Takes ~30-40 min, requires AI Ultra. "
                "Options: style, style_prompt, language, source filters.",
)
def generate_cinematic_video(
    description: str = "",
    notebook_id: str | None = None,
    style: str | None = None,
    style_prompt: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 3600,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if style:
        args.extend(["--style", style])
    if style_prompt:
        args.extend(["--style-prompt", style_prompt])
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "cinematic-video", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_slide_deck",
    description="Generate a slide deck from notebook sources. "
                "Options: format (detailed, presenter), length (default, short), "
                "language, and source filters. Returns artifact ID for later download (PDF or PPTX).",
)
def generate_slide_deck(
    description: str = "",
    notebook_id: str | None = None,
    format: str | None = None,
    length: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if format:
        args.extend(["--format", format])
    if length:
        args.extend(["--length", length])
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "slide-deck", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_revise_slide",
    description="Revise an individual slide in an existing slide deck using natural language. "
                "Provide the slide deck artifact_id, zero-based slide index, and a description of the change.",
)
def revise_slide(
    artifact_id: str,
    slide_index: int,
    description: str = "",
    notebook_id: str | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + [
        "--artifact", artifact_id,
        "--slide", str(slide_index),
        "--timeout", str(timeout),
    ]
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "revise-slide", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_quiz",
    description="Generate a quiz from notebook sources. "
                "Options: quantity (fewer, standard, more), difficulty (easy, medium, hard), "
                "source filters. Returns artifact ID for download (JSON, Markdown, or HTML).",
)
def generate_quiz(
    description: str = "",
    notebook_id: str | None = None,
    quantity: str | None = None,
    difficulty: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if quantity:
        args.extend(["--quantity", quantity])
    if difficulty:
        args.extend(["--difficulty", difficulty])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "quiz", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_flashcards",
    description="Generate flashcards from notebook sources. "
                "Options: quantity (fewer, standard, more), difficulty (easy, medium, hard), "
                "source filters. Returns artifact ID for download (JSON, Markdown, or HTML).",
)
def generate_flashcards(
    description: str = "",
    notebook_id: str | None = None,
    quantity: str | None = None,
    difficulty: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if quantity:
        args.extend(["--quantity", quantity])
    if difficulty:
        args.extend(["--difficulty", difficulty])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "flashcards", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_infographic",
    description="Generate an infographic from notebook sources. "
                "Options: orientation (landscape, portrait, square), detail (concise, standard, detailed), "
                "style (auto, sketch-note, professional, bento-grid, editorial, instructional, bricks, "
                "clay, anime, kawaii, scientific), language, source filters. Returns artifact ID for download.",
)
def generate_infographic(
    description: str = "",
    notebook_id: str | None = None,
    orientation: str | None = None,
    detail: str | None = None,
    style: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if orientation:
        args.extend(["--orientation", orientation])
    if detail:
        args.extend(["--detail", detail])
    if style:
        args.extend(["--style", style])
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "infographic", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_report",
    description="Generate a report from notebook sources. "
                "Options: format (briefing-doc, study-guide, blog-post, custom), "
                "extra instructions via append (for non-custom formats), "
                "language, source filters. Returns artifact ID for download as Markdown.",
)
def generate_report(
    description: str = "",
    notebook_id: str | None = None,
    format: str | None = None,
    append: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if format:
        args.extend(["--format", format])
    if append:
        args.extend(["--append", append])
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "report", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_data_table",
    description="Generate a structured data table from notebook sources using natural language. "
                "Describe what data you want (e.g., 'comparison of key concepts', 'timeline of events'). "
                "Returns artifact ID for CSV download.",
)
def generate_data_table(
    description: str = "",
    notebook_id: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
    wait: bool = False,
    timeout: int = 300,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids) + ["--timeout", str(timeout)]
    if language:
        args.extend(["--language", language])
    if wait:
        args.append("--wait")
    result = _run_notebooklm("generate", "data-table", *[str(a) for a in args], description)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_generate_mind_map",
    description="Generate a mind map JSON from notebook sources. "
                "Returns hierarchical JSON structure directly (no download step needed). "
                "Options: custom instructions, source filters, language.",
)
def generate_mind_map(
    notebook_id: str | None = None,
    instructions: str | None = None,
    language: str | None = None,
    source_ids: list[str] | None = None,
) -> str:
    args = _notebook_flag(notebook_id) + _source_flags(source_ids)
    if instructions:
        args.extend(["--instructions", instructions])
    if language:
        args.extend(["--language", language])
    result = _run_notebooklm("generate", "mind-map", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Content Download
# ─────────────────────────────────────────────────────────────────────────────

def _download_helper(artifact_type: str, output_path: str, notebook_id: str | None = None) -> str:
    """Generic download helper. Downloads the latest artifact of given type to output_path."""
    args = [str(a) for a in _notebook_flag(notebook_id)] + [output_path]
    result = _run_notebooklm("download", artifact_type, *args)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_download_audio",
    description="Download generated audio overview to a local file. "
                "Provide output_path (e.g., '/path/to/podcast.mp3'). "
                "Downloads the latest audio artifact from the notebook.",
)
def download_audio(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("audio", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_video",
    description="Download generated video to a local file. "
                "Provide output_path (e.g., '/path/to/video.mp4'). "
                "Downloads the latest video artifact from the notebook.",
)
def download_video(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("video", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_slide_deck",
    description="Download generated slide deck to a local file. "
                "Provide output_path ending in .pdf or .pptx. "
                "Downloads the latest slide deck artifact from the notebook.",
)
def download_slide_deck(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("slide-deck", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_quiz",
    description="Download generated quiz to a local file. "
                "Provide output_path ending in .json, .md, or .html. "
                "Downloads the latest quiz artifact from the notebook.",
)
def download_quiz(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("quiz", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_flashcards",
    description="Download generated flashcards to a local file. "
                "Provide output_path ending in .json, .md, or .html. "
                "Downloads the latest flashcard artifact from the notebook.",
)
def download_flashcards(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("flashcards", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_infographic",
    description="Download generated infographic image to a local file. "
                "Provide output_path ending in .png. "
                "Downloads the latest infographic artifact from the notebook.",
)
def download_infographic(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("infographic", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_report",
    description="Download generated report to a local file. "
                "Provide output_path ending in .md. "
                "Downloads the latest report artifact from the notebook.",
)
def download_report(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("report", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_data_table",
    description="Download generated data table as CSV to a local file. "
                "Provide output_path ending in .csv. "
                "Downloads the latest data table artifact from the notebook.",
)
def download_data_table(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("data-table", output_path, notebook_id)


@mcp.tool(
    name="notebooklm_download_mind_map",
    description="Download generated mind map as JSON to a local file. "
                "Provide output_path ending in .json. "
                "Downloads the latest mind map artifact from the notebook.",
)
def download_mind_map(output_path: str, notebook_id: str | None = None) -> str:
    return _download_helper("mind-map", output_path, notebook_id)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Notes Management
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_list_notes",
    description="List all notes in a notebook. Returns note IDs, titles, and creation timestamps.",
)
def list_notes(notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("note", "list", *[str(a) for a in args])
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_create_note",
    description="Create a new note with optional title and content in a notebook.",
)
def create_note(
    content: str = "",
    title: str | None = None,
    notebook_id: str | None = None,
) -> str:
    args = _notebook_flag(notebook_id)
    if title:
        args.extend(["-t", title])
    result = _run_notebooklm("note", "create", *[str(a) for a in args], content)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_get_note",
    description="Get the full content of a note. Provide note_id (or partial prefix).",
)
def get_note(note_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("note", "get", *[str(a) for a in args], note_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_save_note",
    description="Update/replace the content of an existing note. Provide note_id and new content. Optionally update the title too.",
)
def save_note(
    note_id: str,
    content: str,
    title: str | None = None,
    notebook_id: str | None = None,
) -> str:
    args = _notebook_flag(notebook_id) + ["--content", content]
    if title:
        args.extend(["--title", title])
    result = _run_notebooklm("note", "save", *[str(a) for a in args], note_id)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_rename_note",
    description="Rename a note. Provide note_id (or partial prefix) and new title.",
)
def rename_note(note_id: str, title: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("note", "rename", *[str(a) for a in args], note_id, title)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_delete_note",
    description="Delete a note permanently. Provide note_id (or partial prefix).",
)
def delete_note(note_id: str, notebook_id: str | None = None) -> str:
    args = _notebook_flag(notebook_id)
    result = _run_notebooklm("note", "delete", *[str(a) for a in args], note_id)
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Sharing
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_share_status",
    description="Show sharing status and shared users for a notebook. "
                "Returns public link status, view level, and list of users with access.",
)
def share_status(notebook_id: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "share", "status")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_share_public",
    description="Enable or disable public link sharing for a notebook. "
                "Set enabled=True to enable, False to disable.",
)
def share_public(notebook_id: str, enabled: bool) -> str:
    flag = "--enable" if enabled else "--disable"
    result = _run_notebooklm("-n", notebook_id, "share", "public", flag)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_set_share_view_level",
    description="Set what viewers can access: 'full' for full notebook, 'chat-only' for chat only.",
)
def set_share_view_level(notebook_id: str, view_level: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "share", "view-level", view_level)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_share_add_user",
    description="Share a notebook with a specific user by email. "
                "Permission: 'viewer' (read-only) or 'editor' (can edit).",
)
def share_add_user(notebook_id: str, email: str, permission: str = "viewer") -> str:
    result = _run_notebooklm("-n", notebook_id, "share", "add", email, "--permission", permission)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_share_update_user",
    description="Update a shared user's permission level. "
                "Provide email and new permission: 'viewer' or 'editor'.",
)
def share_update_user(notebook_id: str, email: str, permission: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "share", "update", email, "--permission", permission)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_share_remove_user",
    description="Remove a user's access to a notebook. Provide their email address.",
)
def share_remove_user(notebook_id: str, email: str) -> str:
    result = _run_notebooklm("-n", notebook_id, "share", "remove", email)
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Language & Profile Settings
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_get_language",
    description="Get the current global language setting for artifact generation.",
)
def get_language() -> str:
    result = _run_notebooklm("language", "get")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_set_language",
    description="Set the default language for artifact generation. "
                "Provide a language code like 'en', 'zh_Hans', 'hi', 'es', etc. "
                "Use list_languages to see all supported codes. "
                "Note: This is a GLOBAL setting that affects all notebooks in your account.",
)
def set_language(language_code: str) -> str:
    result = _run_notebooklm("language", "set", language_code)
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_list_languages",
    description="List all supported language codes for artifact generation.",
)
def list_languages() -> str:
    result = _run_notebooklm("language", "list")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_list_profiles",
    description="List all authentication profiles and their status.",
)
def list_profiles() -> str:
    result = _run_notebooklm("profile", "list")
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# TOOLS — Auth & System
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="notebooklm_auth_check",
    description="Check the current authentication status. Returns whether the session is valid and when it expires.",
)
def auth_check() -> str:
    result = _run_notebooklm("auth", "check")
    return json.dumps(result, indent=2, default=str)


@mcp.tool(
    name="notebooklm_auth_refresh",
    description="Refresh the authentication session. Opens a browser for Google login if needed. "
                "Only works in interactive mode — run notebooklm login manually for headless setup.",
)
def auth_refresh() -> str:
    result = _run_notebooklm("auth", "refresh")
    return json.dumps(result, indent=2, default=str)


# ─────────────────────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    """Run the MCP server."""
    # Check if storage state exists
    storage_files = list(STORAGE_DIR.glob("**/storage_state.json"))
    if not storage_files:
        print(
            "WARNING: No NotebookLM auth session found. Please run:\n"
            f"  {NOTEBOOKLM_CLI} login\n"
            "This will open a browser for Google authentication.\n",
            file=sys.stderr,
            flush=True,
        )
    else:
        print(
            f"INFO: Found {len(storage_files)} auth session(s) in {STORAGE_DIR}\n"
            f"INFO: Using CLI at {NOTEBOOKLM_CLI}\n",
            file=sys.stderr,
            flush=True,
        )

    # Check if --transport was passed
    if "--transport" in sys.argv:
        mcp.run()
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
