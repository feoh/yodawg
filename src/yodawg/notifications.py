from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from dbus_next.aio import MessageBus
from dbus_next.constants import BusType
from dbus_next.signature import Variant


@dataclass(frozen=True)
class Notification:
    summary: str
    body: str
    urgency: int = 1
    app_icon: str = "battery-caution"
    expire_timeout_ms: int = -1
    actions: list[str] = field(default_factory=list)


class NotificationSink(Protocol):
    async def notify(self, notification: Notification) -> None: ...


class FreedesktopNotificationSink:
    def __init__(self, app_name: str = "Yodawg") -> None:
        self._app_name = app_name
        self._bus: MessageBus | None = None
        self._interface = None

    async def notify(self, notification: Notification) -> None:
        interface = await self._get_interface()
        hints = {"urgency": Variant("y", notification.urgency)}
        await interface.call_notify(
            self._app_name,
            0,
            notification.app_icon,
            notification.summary,
            notification.body,
            notification.actions,
            hints,
            notification.expire_timeout_ms,
        )

    async def _get_interface(self):
        if self._interface is not None:
            return self._interface

        self._bus = await MessageBus(bus_type=BusType.SESSION).connect()
        introspection = await self._bus.introspect(
            "org.freedesktop.Notifications",
            "/org/freedesktop/Notifications",
        )
        proxy = self._bus.get_proxy_object(
            "org.freedesktop.Notifications",
            "/org/freedesktop/Notifications",
            introspection,
        )
        self._interface = proxy.get_interface("org.freedesktop.Notifications")
        return self._interface
