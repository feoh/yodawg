# yodawg

`yodawg` is a Linux desktop notification daemon for useful local alerts.

The first provider monitors Bluetooth devices exposed by BlueZ and sends a
desktop notification when a device battery drops below a configurable threshold.

## Development

Use `uv` for Python tooling:

```sh
uv sync
uv run pytest
uv run ruff check
```

## Usage

Create a starter config:

```sh
uv run yodawg config init
```

Run one Bluetooth battery scan:

```sh
uv run yodawg check
```

Run the daemon in the foreground:

```sh
uv run yodawg daemon --foreground
```

Or detach it from your current terminal:

```sh
uv run yodawg daemon
```
