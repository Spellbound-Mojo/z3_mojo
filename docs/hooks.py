"""Expose release metadata and verified examples to the documentation site."""
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parent.parent


def on_config(config):
    pixi = tomllib.loads((ROOT / "pixi.toml").read_text())
    mojo = re.match(r"[=<>~^ ]*(\d+\.\d+)", pixi["dependencies"]["mojo"])
    config.extra["version"] = pixi["workspace"]["version"]
    config.extra["mojo"] = mojo[1] if mojo else pixi["dependencies"]["mojo"]
    config.extra["z3"] = tomllib.loads((ROOT / "z3-version.toml").read_text())["version"]
    return config


def on_page_markdown(markdown, **kwargs):
    """Keep the landing page in sync with the example run by docs-test."""
    marker = "<!-- example: quickstart.mojo -->"
    if marker in markdown:
        example = (ROOT / "docs/examples/quickstart.mojo").read_text(encoding="utf-8")
        return markdown.replace(marker, f"```mojo\n{example.rstrip()}\n```")
    return markdown
