from __future__ import annotations

import os
import tomllib
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any


APP_NAME = "yodawg"


class ConfigError(ValueError):
    """Raised when the user configuration is invalid."""


@dataclass(frozen=True)
class BluetoothBatteryConfig:
    enabled: bool = True
    threshold_percent: int = 20
    poll_interval_seconds: int = 60
    repeat_cooldown_minutes: int = 30
    device_filter: str = "all"


@dataclass(frozen=True)
class AppConfig:
    bluetooth_battery: BluetoothBatteryConfig


def default_config_path() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    if config_home:
        return Path(config_home) / APP_NAME / "config.toml"
    return Path.home() / ".config" / APP_NAME / "config.toml"


def load_config(path: Path | None = None) -> AppConfig:
    config_path = path or default_config_path()
    if not config_path.exists():
        return AppConfig(bluetooth_battery=BluetoothBatteryConfig())

    try:
        raw = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML in {config_path}: {exc}") from exc

    _warn_for_unknown_provider_sections(raw)
    section = _table(raw.get("bluetooth_battery", {}), "bluetooth_battery")
    return AppConfig(bluetooth_battery=_parse_bluetooth_battery(section))


def starter_config_text() -> str:
    return """[bluetooth_battery]
enabled = true
threshold_percent = 20
poll_interval_seconds = 60
repeat_cooldown_minutes = 30
device_filter = "all"
"""


def write_starter_config(path: Path | None = None) -> Path:
    config_path = path or default_config_path()
    if config_path.exists():
        raise FileExistsError(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(starter_config_text(), encoding="utf-8")
    return config_path


def _parse_bluetooth_battery(raw: dict[str, Any]) -> BluetoothBatteryConfig:
    defaults = BluetoothBatteryConfig()
    enabled = _bool(raw.get("enabled", defaults.enabled), "bluetooth_battery.enabled")
    threshold = _int(
        raw.get("threshold_percent", defaults.threshold_percent),
        "bluetooth_battery.threshold_percent",
        minimum=0,
        maximum=100,
    )
    poll_interval = _int(
        raw.get("poll_interval_seconds", defaults.poll_interval_seconds),
        "bluetooth_battery.poll_interval_seconds",
        minimum=1,
    )
    cooldown = _int(
        raw.get("repeat_cooldown_minutes", defaults.repeat_cooldown_minutes),
        "bluetooth_battery.repeat_cooldown_minutes",
        minimum=0,
    )
    device_filter = _str(
        raw.get("device_filter", defaults.device_filter),
        "bluetooth_battery.device_filter",
    )
    if device_filter != "all":
        raise ConfigError('bluetooth_battery.device_filter must be "all" in this version')

    return BluetoothBatteryConfig(
        enabled=enabled,
        threshold_percent=threshold,
        poll_interval_seconds=poll_interval,
        repeat_cooldown_minutes=cooldown,
        device_filter=device_filter,
    )


def _warn_for_unknown_provider_sections(raw: dict[str, Any]) -> None:
    known_sections = {"bluetooth_battery"}
    for section in sorted(raw.keys() - known_sections):
        if isinstance(raw[section], dict):
            warnings.warn(
                f'Ignoring unknown provider section "{section}"',
                stacklevel=2,
            )


def _table(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{name} must be a TOML table")
    return value


def _bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{name} must be a boolean")
    return value


def _int(value: Any, name: str, *, minimum: int, maximum: int | None = None) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ConfigError(f"{name} must be an integer")
    if value < minimum:
        raise ConfigError(f"{name} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ConfigError(f"{name} must be at most {maximum}")
    return value


def _str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{name} must be a string")
    return value
