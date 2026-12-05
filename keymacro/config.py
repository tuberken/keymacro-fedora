"""JSON configuration persistence for KeyMacro."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path

VALID_EXECUTION_MODES = ("sequential", "simultaneous")


@dataclass
class MacroConfig:
    """Persisted user configuration for trigger/execute combos and delays."""

    trigger_keys: list[int] = field(default_factory=list)
    execute_keys: list[int] = field(default_factory=list)
    execution_mode: str = "sequential"
    random_delay_enabled: bool = True
    min_delay_ms: int = 20
    max_delay_ms: int = 80
    micro_mouse_enabled: bool = False
    micro_mouse_px: int = 2


def default_config_path() -> Path:
    """Return the XDG-compliant configuration file path."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "keymacro-fedora" / "config.json"


def _int_list(value: object) -> list[int]:
    if not isinstance(value, list):
        return []
    result: list[int] = []
    for item in value:
        if isinstance(item, int) and not isinstance(item, bool) and item >= 0:
            result.append(item)
    return result


def load_config(path: Path | None = None) -> MacroConfig:
    """Load MacroConfig from JSON, falling back to defaults on missing/corrupt files."""
    target = path or default_config_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return MacroConfig()

    if not isinstance(data, dict):
        return MacroConfig()

    min_ms = data.get("min_delay_ms", 20)
    max_ms = data.get("max_delay_ms", 80)
    if not isinstance(min_ms, int) or isinstance(min_ms, bool):
        min_ms = 20
    if not isinstance(max_ms, int) or isinstance(max_ms, bool):
        max_ms = 80

    min_ms = max(0, min(5000, min_ms))
    max_ms = max(min_ms, min(5000, max_ms))

    random_enabled = data.get("random_delay_enabled", True)
    if not isinstance(random_enabled, bool):
        random_enabled = True

    mode = data.get("execution_mode", "sequential")
    if mode not in VALID_EXECUTION_MODES:
        mode = "sequential"

    micro_mouse_enabled = data.get("micro_mouse_enabled", False)
    if not isinstance(micro_mouse_enabled, bool):
        micro_mouse_enabled = False

    micro_mouse_px = data.get("micro_mouse_px", 2)
    if not isinstance(micro_mouse_px, int) or isinstance(micro_mouse_px, bool):
        micro_mouse_px = 2
    micro_mouse_px = max(1, min(10, micro_mouse_px))

    return MacroConfig(
        trigger_keys=_int_list(data.get("trigger_keys")),
        execute_keys=_int_list(data.get("execute_keys")),
        execution_mode=mode,
        random_delay_enabled=random_enabled,
        min_delay_ms=min_ms,
        max_delay_ms=max_ms,
        micro_mouse_enabled=micro_mouse_enabled,
        micro_mouse_px=micro_mouse_px,
    )


def save_config(cfg: MacroConfig, path: Path | None = None) -> None:
    """Persist MacroConfig as formatted JSON."""
    target = path or default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(cfg), indent=2) + "\n", encoding="utf-8")
