from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from yodawg.config import AppConfig
from yodawg.notifications import NotificationSink
from yodawg.providers.bluetooth_battery import BluetoothBatteryProvider


class Provider(Protocol):
    name: str

    async def run_forever(self) -> None: ...


def enabled_providers(config: AppConfig, sink: NotificationSink) -> Iterable[Provider]:
    if config.bluetooth_battery.enabled:
        yield BluetoothBatteryProvider(config.bluetooth_battery, sink)
