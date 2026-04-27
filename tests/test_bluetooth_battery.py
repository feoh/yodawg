from datetime import UTC, datetime, timedelta

import pytest

from yodawg.config import BluetoothBatteryConfig
from yodawg.notifications import Notification
from yodawg.providers.bluetooth_battery import BatteryDevice, BluetoothBatteryProvider


class FakeBatteryClient:
    def __init__(self, devices: list[BatteryDevice]) -> None:
        self.devices = devices

    async def list_devices(self) -> list[BatteryDevice]:
        return self.devices


class FakeSink:
    def __init__(self) -> None:
        self.notifications: list[Notification] = []

    async def notify(self, notification: Notification) -> None:
        self.notifications.append(notification)


@pytest.mark.asyncio
async def test_notifies_when_battery_is_below_threshold() -> None:
    sink = FakeSink()
    provider = BluetoothBatteryProvider(
        BluetoothBatteryConfig(threshold_percent=20),
        sink,
        FakeBatteryClient([BatteryDevice("/dev/headphones", "Headphones", 19)]),
    )

    await provider.run_once(datetime(2026, 1, 1, tzinfo=UTC))

    assert len(sink.notifications) == 1
    assert sink.notifications[0].summary == "Bluetooth battery low"
    assert "Headphones is at 19%" in sink.notifications[0].body


@pytest.mark.asyncio
async def test_suppresses_repeated_notification_during_cooldown() -> None:
    sink = FakeSink()
    client = FakeBatteryClient([BatteryDevice("/dev/headphones", "Headphones", 19)])
    provider = BluetoothBatteryProvider(
        BluetoothBatteryConfig(threshold_percent=20, repeat_cooldown_minutes=30),
        sink,
        client,
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)

    await provider.run_once(now)
    await provider.run_once(now + timedelta(minutes=10))

    assert len(sink.notifications) == 1


@pytest.mark.asyncio
async def test_repeats_after_cooldown() -> None:
    sink = FakeSink()
    client = FakeBatteryClient([BatteryDevice("/dev/headphones", "Headphones", 19)])
    provider = BluetoothBatteryProvider(
        BluetoothBatteryConfig(threshold_percent=20, repeat_cooldown_minutes=30),
        sink,
        client,
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)

    await provider.run_once(now)
    await provider.run_once(now + timedelta(minutes=30))

    assert len(sink.notifications) == 2


@pytest.mark.asyncio
async def test_resets_after_battery_recovers() -> None:
    sink = FakeSink()
    client = FakeBatteryClient([BatteryDevice("/dev/headphones", "Headphones", 19)])
    provider = BluetoothBatteryProvider(
        BluetoothBatteryConfig(threshold_percent=20),
        sink,
        client,
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)

    await provider.run_once(now)
    client.devices = [BatteryDevice("/dev/headphones", "Headphones", 80)]
    await provider.run_once(now + timedelta(minutes=1))
    client.devices = [BatteryDevice("/dev/headphones", "Headphones", 19)]
    await provider.run_once(now + timedelta(minutes=2))

    assert len(sink.notifications) == 2


@pytest.mark.asyncio
async def test_resets_after_disconnect() -> None:
    sink = FakeSink()
    client = FakeBatteryClient([BatteryDevice("/dev/headphones", "Headphones", 19)])
    provider = BluetoothBatteryProvider(
        BluetoothBatteryConfig(threshold_percent=20),
        sink,
        client,
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)

    await provider.run_once(now)
    client.devices = []
    await provider.run_once(now + timedelta(minutes=1))
    client.devices = [BatteryDevice("/dev/headphones", "Headphones", 19)]
    await provider.run_once(now + timedelta(minutes=2))

    assert len(sink.notifications) == 2
