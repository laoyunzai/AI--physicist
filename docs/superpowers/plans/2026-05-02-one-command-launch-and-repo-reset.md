# One Command Launch and Repo Reset Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make AI-Physicist launchable from one root-level main program, refresh project documentation, then reset Git history.

**Architecture:** Add a small Python process supervisor at the repository root. It starts the FastAPI backend with the current Python interpreter, starts the Vite frontend from `web/frontend`, waits for both HTTP endpoints, opens the frontend URL, and shuts both child processes down on Ctrl-C.

**Tech Stack:** Python 3.11, FastAPI/Uvicorn, React/Vite, pytest, npm.

---

### Task 1: Add One-Command Launcher

**Files:**
- Create: `main.py`
- Test: `tests/test_main_launcher.py`

- [ ] Add tests for backend/frontend command construction and default URLs.
- [ ] Implement `main.py` with argument parsing, dependency install option, process launch, readiness polling, browser opening, and graceful shutdown.
- [ ] Run `pytest tests/test_main_launcher.py -q`.

### Task 2: Rewrite README

**Files:**
- Modify: `README.md`

- [ ] Replace the upstream AI-Scientist README with AI-Physicist-specific documentation.
- [ ] Document setup, one-command launch, frontend workflow, run modes, skills, outputs, safety notes, and tests.

### Task 3: Verify

**Files:**
- No source edits expected.

- [ ] Run launcher unit tests.
- [ ] Run backend/frontend smoke tests already covering the current framework.
- [ ] Run frontend build.
- [ ] Run `python main.py --help`.

### Task 4: Reset Git

**Files:**
- Delete: `.git/`
- Create: new `.git/`

- [ ] Remove the old repository metadata.
- [ ] Initialize a fresh Git repository.
- [ ] Show `git status --short` so the new repository state is visible.
