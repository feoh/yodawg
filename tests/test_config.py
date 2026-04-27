from pathlib import Path

import pytest

from yodawg.config import ConfigError, default_config_path, load_config, write_starter_config


def test_load_config_defaults_when_file_missing(tmp_path: Path) -> None:
    config = load_config(tmp_path / "missing.toml")

    assert config.bluetooth_battery.enabled is True
    assert config.bluetooth_battery.threshold_percent == 20
    assert config.bluetooth_battery.poll_interval_seconds == 60
    assert config.bluetooth_battery.repeat_cooldown_minutes == 30
    assert config.bluetooth_battery.device_filter == "all"


def test_load_config_overrides_values(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """[bluetooth_battery]
enabled = false
threshold_percent = 35
poll_interval_seconds = 10
repeat_cooldown_minutes = 5
device_filter = "all"
""",
        encoding="utf-8",
    )

    config = load_config(path)

    assert config.bluetooth_battery.enabled is False
    assert config.bluetooth_battery.threshold_percent == 35
    assert config.bluetooth_battery.poll_interval_seconds == 10
    assert config.bluetooth_battery.repeat_cooldown_minutes == 5


@pytest.mark.parametrize("value", [-1, 101])
def test_load_config_rejects_invalid_threshold(tmp_path: Path, value: int) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        f"""[bluetooth_battery]
threshold_percent = {value}
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError):
        load_config(path)


def test_write_starter_config_refuses_to_overwrite(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("", encoding="utf-8")

    with pytest.raises(FileExistsError):
        write_starter_config(path)


def test_load_config_warns_for_unknown_provider_sections(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """[bluetooth_battery]
threshold_percent = 20

[disk_space]
threshold_percent = 10
""",
        encoding="utf-8",
    )

    with pytest.warns(UserWarning, match='Ignoring unknown provider section "disk_space"'):
        load_config(path)


def test_default_config_path_uses_xdg_config_home(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert default_config_path() == tmp_path / "yodawg" / "config.toml"
