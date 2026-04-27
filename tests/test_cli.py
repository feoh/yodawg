from pathlib import Path

import pytest

from yodawg import cli
from yodawg.config import BluetoothBatteryConfig
from yodawg.cli import main


def test_config_init_writes_starter_config(tmp_path: Path, capsys) -> None:
    path = tmp_path / "config.toml"

    assert main(["--config", str(path), "config", "init"]) == 0

    assert path.exists()
    assert "threshold_percent = 20" in path.read_text(encoding="utf-8")
    assert str(path) in capsys.readouterr().out


def test_config_init_refuses_overwrite(tmp_path: Path, capsys) -> None:
    path = tmp_path / "config.toml"
    path.write_text("", encoding="utf-8")

    assert main(["--config", str(path), "config", "init"]) == 1

    assert "Config already exists" in capsys.readouterr().err


def test_daemon_help_documents_foreground_mode(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["daemon", "--help"])

    assert exc_info.value.code == 0
    assert "--foreground" in capsys.readouterr().out


def test_daemon_disabled_provider_exits_before_daemonizing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys,
) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """[bluetooth_battery]
enabled = false
""",
        encoding="utf-8",
    )
    daemonized = False

    def fake_daemonize() -> None:
        nonlocal daemonized
        daemonized = True

    monkeypatch.setattr(cli, "_daemonize", fake_daemonize)

    assert main(["--config", str(path), "daemon"]) == 1

    assert daemonized is False
    assert "No providers enabled." in capsys.readouterr().err


def test_daemon_daemonizes_by_default(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """[bluetooth_battery]
enabled = true
""",
        encoding="utf-8",
    )
    calls: list[str] = []

    class FakeProvider:
        async def run_forever(self) -> None:
            calls.append("run_forever")

    def fake_enabled_providers(config, sink):
        assert config.bluetooth_battery == BluetoothBatteryConfig()
        yield FakeProvider()

    def fake_daemonize() -> None:
        calls.append("daemonize")

    monkeypatch.setattr(cli, "enabled_providers", fake_enabled_providers)
    monkeypatch.setattr(cli, "_daemonize", fake_daemonize)

    assert main(["--config", str(path), "daemon"]) == 0

    assert calls == ["daemonize", "run_forever"]


def test_daemon_foreground_skips_daemonize(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """[bluetooth_battery]
enabled = true
""",
        encoding="utf-8",
    )
    calls: list[str] = []

    class FakeProvider:
        async def run_forever(self) -> None:
            calls.append("run_forever")

    monkeypatch.setattr(cli, "enabled_providers", lambda config, sink: [FakeProvider()])
    monkeypatch.setattr(cli, "_daemonize", lambda: calls.append("daemonize"))

    assert main(["--config", str(path), "daemon", "--foreground"]) == 0

    assert calls == ["run_forever"]
