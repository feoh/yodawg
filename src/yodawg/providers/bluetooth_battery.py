from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from dbus_next.aio import MessageBus
from dbus_next.constants import BusType

from yodawg.config import BluetoothBatteryConfig
from yodawg.notifications import Notification, NotificationSink


BLUEZ_SERVICE = "org.bluez"
OBJECT_MANAGER_INTERFACE = "org.freedesktop.DBus.ObjectManager"
BATTERY_INTERFACE = "org.bluez.Battery1"
DEVICE_INTERFACE = "org.bluez.Device1"


@dataclass(frozen=True)
class BatteryDevice:
    path: str
    name: str
    percentage: int


class BatteryClient(Protocol):
    async def list_devices(self) -> list[BatteryDevice]: ...


class BlueZBatteryClient:
    def __init__(self) -> None:
        self._bus: MessageBus | None = None
        self._object_manager = None

    async def list_devices(self) -> list[BatteryDevice]:
        object_manager = await self._get_object_manager()
        managed_objects = await object_manager.call_get_managed_objects()
        devices: list[BatteryDevice] = []

        for path, interfaces in managed_objects.items():
            battery = interfaces.get(BATTERY_INTERFACE)
            if battery is None:
                continue

            raw_percentage = battery.get("Percentage")
            if raw_percentage is None:
                continue

            device_props = interfaces.get(DEVICE_INTERFACE, {})
            alias = _variant_value(device_props.get("Alias"))
            name = _variant_value(device_props.get("Name"))
            label = str(alias or name or path.rsplit("/", maxsplit=1)[-1])
            devices.append(
                BatteryDevice(
                    path=str(path),
                    name=label,
                    percentage=int(_variant_value(raw_percentage)),
                )
            )

        return devices

    async def _get_object_manager(self):
        if self._object_manager is not None:
            return self._object_manager

        self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        introspection = await self._bus.introspect(BLUEZ_SERVICE, "/")
        proxy = self._bus.get_proxy_object(BLUEZ_SERVICE, "/", introspection)
        self._object_manager = proxy.get_interface(OBJECT_MANAGER_INTERFACE)
        return self._object_manager


@dataclass
class _AlertState:
    last_seen_low: bool = False
    last_notification_at: datetime | None = None


class BluetoothBatteryProvider:
    name = "bluetooth_battery"

    def __init__(
        self,
        config: BluetoothBatteryConfig,
        sink: NotificationSink,
        client: BatteryClient | None = None,
    ) -> None:
        self._config = config
        self._sink = sink
        self._client = client or BlueZBatteryClient()
        self._state_by_path: dict[str, _AlertState] = {}

    async def run_once(self, now: datetime | None = None) -> list[BatteryDevice]:
        current_time = now or datetime.now(UTC)
        devices = await self._client.list_devices()
        seen_paths = {device.path for device in devices}

        for stale_path in set(self._state_by_path) - seen_paths:
            del self._state_by_path[stale_path]

        for device in devices:
            await self._maybe_notify(device, current_time)

        return devices

    async def run_forever(self) -> None:
        while True:
            await self.run_once()
            await asyncio.sleep(self._config.poll_interval_seconds)

    async def _maybe_notify(self, device: BatteryDevice, now: datetime) -> None:
        state = self._state_by_path.setdefault(device.path, _AlertState())
        is_low = device.percentage <= self._config.threshold_percent

        if not is_low:
            state.last_seen_low = False
            state.last_notification_at = None
            return

        should_notify = not state.last_seen_low or self._cooldown_elapsed(state, now)
        state.last_seen_low = True

        if not should_notify:
            return

        await self._sink.notify(
            Notification(
                summary="Bluetooth battery low",
                body=(
                    f"{device.name} is at {device.percentage}% battery "
                    f"(threshold: {self._config.threshold_percent}%)."
                ),
            )
        )
        state.last_notification_at = now

    def _cooldown_elapsed(self, state: _AlertState, now: datetime) -> bool:
        if state.last_notification_at is None:
            return True
        cooldown = timedelta(minutes=self._config.repeat_cooldown_minutes)
        return now - state.last_notification_at >= cooldown


def _variant_value(value):
    return getattr(value, "value", value)
