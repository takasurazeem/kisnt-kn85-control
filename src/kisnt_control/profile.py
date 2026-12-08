"""The user's saved state (the keyboard cannot report most settings back)."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import protocol as P


def config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    d = base / "kisnt-control"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class HostAction:
    kind: str = "url"        # 'program' | 'url'
    target: str = ""


@dataclass
class Profile:
    name: str = "Default"
    effect: P.Effect = field(default_factory=P.Effect)
    perkey_brightness: int = 5
    perkey: dict[int, tuple[int, int, int]] = field(default_factory=dict)
    lighting_mode: str = "effect"            # 'effect' | 'perkey'
    keymap_base: dict[int, P.KeyAction] = field(default_factory=dict)
    keymap_fn: dict[int, P.KeyAction] = field(default_factory=dict)
    macros: list[P.Macro] = field(default_factory=list)
    config: P.Config = field(default_factory=P.Config)
    host_actions: dict[int, HostAction] = field(default_factory=dict)
    # Lighting and sleep timer from before "Lowest power" was applied, so it can be undone.
    power_backup: dict | None = None

    # -- (de)serialisation ------------------------------------------------
    def to_json(self) -> dict:
        def actions(d: dict[int, P.KeyAction]) -> dict:
            return {str(k): asdict(v) for k, v in d.items() if v.kind != "default"}

        return {
            "version": 1,
            "name": self.name,
            "effect": asdict(self.effect),
            "perkey_brightness": self.perkey_brightness,
            "perkey": {str(k): list(v) for k, v in self.perkey.items()},
            "lighting_mode": self.lighting_mode,
            "keymap_base": actions(self.keymap_base),
            "keymap_fn": actions(self.keymap_fn),
            "macros": [asdict(m) for m in self.macros],
            "config": asdict(self.config),
            "host_actions": {str(k): asdict(v) for k, v in self.host_actions.items()},
            "power_backup": self.power_backup,
        }

    @classmethod
    def from_json(cls, d: dict) -> "Profile":
        p = cls()
        p.name = d.get("name", p.name)
        if "effect" in d:
            e = dict(d["effect"])
            e["color"] = tuple(e.get("color", (255, 0, 0)))
            p.effect = P.Effect(**e)
        p.perkey_brightness = int(d.get("perkey_brightness", 5))
        p.perkey = {int(k): tuple(v) for k, v in d.get("perkey", {}).items()}  # type: ignore[misc]
        p.lighting_mode = d.get("lighting_mode", "effect")
        p.keymap_base = {int(k): P.KeyAction(**v) for k, v in d.get("keymap_base", {}).items()}
        p.keymap_fn = {int(k): P.KeyAction(**v) for k, v in d.get("keymap_fn", {}).items()}
        p.macros = [P.Macro(m.get("name", "Macro"),
                            [P.MacroEvent(**ev) for ev in m.get("events", [])])
                    for m in d.get("macros", [])]
        if "config" in d:
            p.config = P.Config(**d["config"])
        p.host_actions = {int(k): HostAction(**v) for k, v in d.get("host_actions", {}).items()}
        backup = d.get("power_backup")
        p.power_backup = backup if isinstance(backup, dict) else None
        return p

    def save(self, path: Path | None = None) -> Path:
        path = path or (config_dir() / "profile.json")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_json(), indent=2))
        tmp.replace(path)
        return path

    @classmethod
    def load(cls, path: Path | None = None) -> "Profile":
        path = path or (config_dir() / "profile.json")
        try:
            return cls.from_json(json.loads(path.read_text()))
        except FileNotFoundError:
            return cls()
        except Exception:
            # Keep a copy of an unreadable file and start fresh.
            try:
                path.replace(path.with_suffix(".broken.json"))
            except OSError:
                pass
            return cls()
