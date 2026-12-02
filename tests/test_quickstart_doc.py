"""docs/quickstart.md: every `plane ...` command in a fenced block must name a real subcommand."""
from __future__ import annotations

import re
from pathlib import Path

from click.testing import CliRunner

from hangar.cli import cli

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "quickstart.md"

FENCE = re.compile(r"^```(\w*)\s*$")
SHELL_LANGS = {"bash", "sh", "shell", "console", "powershell"}


def _plane_commands(text: str) -> list[str]:
    """`plane ...` lines inside shell fenced blocks (```text output blocks are skipped)."""
    cmds: list[str] = []
    lang = None
    for line in text.splitlines():
        m = FENCE.match(line.strip())
        if m:
            lang = None if lang is not None else m.group(1).lower()
            continue
        if lang in SHELL_LANGS and line.lstrip().startswith("plane "):
            cmds.append(line.strip())
    return cmds


def _subcommand_words(cmd: str) -> list[str]:
    words: list[str] = []
    for tok in cmd.split()[1:]:
        if tok.startswith(("-", "<", "$", "#", "[", ".")) or not re.fullmatch(r"[a-z][a-z-]*", tok):
            break
        words.append(tok)
        if len(words) == 2:
            break
    return words


def test_quickstart_has_plane_commands():
    assert len(_plane_commands(DOC.read_text(encoding="utf-8"))) >= 8


def test_every_plane_command_in_quickstart_is_a_real_subcommand():
    cmds = _plane_commands(DOC.read_text(encoding="utf-8"))
    assert cmds, "no `plane ...` lines found in a fenced block"
    bad = []
    for cmd in cmds:
        words = _subcommand_words(cmd)
        res = CliRunner().invoke(cli, [*words, "--help"])
        if res.exit_code != 0:
            bad.append(f"{cmd!r} -> exit {res.exit_code}: {res.output.strip()[:120]}")
    assert not bad, "\n".join(bad)


FLAG = re.compile(r"(?<=\s)(--[a-z][a-z-]*)")


def test_every_flag_in_quickstart_exists_on_its_subcommand():
    cmds = _plane_commands(DOC.read_text(encoding="utf-8"))
    bad = []
    for cmd in cmds:
        words = _subcommand_words(cmd)
        help_text = CliRunner().invoke(cli, [*words, "--help"]).output
        for flag in FLAG.findall(cmd):
            if flag not in help_text:
                bad.append(f"{cmd!r}: {flag} not in `plane {' '.join(words)} --help`")
    assert not bad, "\n".join(bad)
