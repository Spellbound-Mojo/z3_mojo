"""Expose release metadata from pixi.toml and z3-version.toml to the docs theme."""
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
