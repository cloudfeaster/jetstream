"""Tests for the core pack's ``.vscode/settings.json``."""

import json
import re
import tomllib
from pathlib import Path
from typing import Any, Final

FILES: Final[Path] = Path(__file__).resolve().parent.parent / "src" / "jetstream" / "files" / "core"

# A JSON string, or a // comment outside one.
STRING_OR_COMMENT: Final[re.Pattern[str]] = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*')


def jsonc(text: str) -> Any:  # noqa: ANN401 (any JSON value)
    """Return the value of ``text``, JSON with // comments, as VS Code's settings files are."""
    return json.loads(STRING_OR_COMMENT.sub(lambda match: match.group(0) if match.group(0).startswith('"') else "", text))


def test_markdownlint_extension_checks_the_same_rules_as_mado() -> None:
    """VS Code's markdownlint extension turns every rule off but those mado.toml lists, with the same options, so the editor shows what the mado hook enforces."""
    settings: dict[str, Any] = jsonc((FILES / ".vscode" / "settings.json").read_text())
    lint: dict[str, Any] = tomllib.loads((FILES / "mado.toml").read_text())["lint"]
    assert settings["markdownlint.config"] == {"default": False} | {rule: lint.get(rule.lower(), True) for rule in lint["rules"]}
