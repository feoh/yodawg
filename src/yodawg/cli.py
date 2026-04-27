from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from yodawg.config import ConfigError, default_config_path, load_config, write_starter_config
from yodawg.notifications import FreedesktopNotificationSink
from yodawg.providers import enabled_providers
from yodawg.providers.bluetooth_battery import BluetoothBatteryProvider, BlueZBatteryClient


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except FileExistsError as exc:
        print(f"Config already exists: {exc.filename}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="yodawg")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help=f"config file path (default: {default_config_path()})",
    )
    subparsers = parser.add_subparsers(required=True)

    daemon = subparsers.add_parser("daemon", help="run the notification daemon")
    daemon.add_argument(
        "--foreground",
        action="store_true",
        help="run attached to the current terminal instead of daemonizing",
    )
    daemon.set_defaults(func=_daemon)

    check = subparsers.add_parser("check", help="run one Bluetooth battery scan")
    check.set_defaults(func=_check)

    config = subparsers.add_parser("config", help="manage configuration")
    config_subparsers = config.add_subparsers(required=True)
    init = config_subparsers.add_parser("init", help="write a starter config")
    init.set_defaults(func=_config_init)

    return parser


def _daemon(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    sink = FreedesktopNotificationSink()
    providers = list(enabled_providers(config, sink))
    if not providers:
        print("No providers enabled.", file=sys.stderr)
        return 1

    if not args.foreground:
        _daemonize()

    async def run() -> None:
        await asyncio.gather(*(provider.run_forever() for provider in providers))

    asyncio.run(run())
    return 0


def _daemonize() -> None:
    if os.name != "posix":
        raise RuntimeError("daemon mode is only supported on POSIX systems")

    first_pid = os.fork()
    if first_pid > 0:
        raise SystemExit(0)

    os.setsid()

    second_pid = os.fork()
    if second_pid > 0:
        os._exit(0)

    os.chdir("/")
    os.umask(0o027)

    sys.stdout.flush()
    sys.stderr.flush()

    with Path(os.devnull).open("rb", buffering=0) as stdin:
        os.dup2(stdin.fileno(), sys.stdin.fileno())
    with Path(os.devnull).open("ab", buffering=0) as stdout:
        os.dup2(stdout.fileno(), sys.stdout.fileno())
    with Path(os.devnull).open("ab", buffering=0) as stderr:
        os.dup2(stderr.fileno(), sys.stderr.fileno())


def _check(args: argparse.Namespace) -> int:
    config = load_config(args.config)

    async def run() -> int:
        provider = BluetoothBatteryProvider(
            config.bluetooth_battery,
            sink=_PrintNotificationSink(),
            client=BlueZBatteryClient(),
        )
        devices = await provider.run_once()
        if not devices:
            print("No Bluetooth battery devices found.")
            return 0
        for device in devices:
            print(f"{device.name}: {device.percentage}% ({device.path})")
        return 0

    return asyncio.run(run())


def _config_init(args: argparse.Namespace) -> int:
    path = write_starter_config(args.config)
    print(f"Wrote {path}")
    return 0


class _PrintNotificationSink:
    async def notify(self, notification) -> None:
        print(f"Would notify: {notification.summary} - {notification.body}")
