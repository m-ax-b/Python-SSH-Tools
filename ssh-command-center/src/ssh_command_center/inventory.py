from __future__ import annotations

import csv
import ipaddress
import re
from pathlib import Path

from .models import Device


class InventoryError(ValueError):
    """Raised when an inventory file is unsafe or malformed."""


_HOSTNAME = re.compile(
    r"^(?=.{1,253}\.?$)(?!-)(?:[a-zA-Z0-9-]{1,63}(?<!-)\.)*[a-zA-Z0-9-]{1,63}(?<!-)$"
)
_HOST_ALIASES = ("host", "ip", "ip_address", "address")
MULTILINE_START = ":::multiline"
MULTILINE_END = ":::end"


def validate_host(value: str) -> str:
    host = value.strip()
    if not host:
        raise InventoryError("Host is required.")
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    if not _HOSTNAME.fullmatch(host):
        raise InventoryError(f"Invalid host or IP address: {host!r}")
    return host


def parse_port(value: str | int | None, default: int = 22) -> int:
    if value is None or str(value).strip() == "":
        return default
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise InventoryError(f"Invalid SSH port: {value!r}") from exc
    if not 1 <= port <= 65535:
        raise InventoryError(f"SSH port must be between 1 and 65535: {port}")
    return port


def single_device(host: str, username: str, port: str | int, device_type: str) -> Device:
    if not username.strip():
        raise InventoryError("Username is required.")
    if not device_type.strip():
        raise InventoryError("Device type is required.")
    return Device(
        host=validate_host(host),
        username=username.strip(),
        port=parse_port(port),
        device_type=device_type.strip(),
    )


def load_devices(
    path: str | Path,
    *,
    default_username: str,
    default_port: int = 22,
    default_device_type: str = "generic_termserver",
) -> list[Device]:
    inventory_path = Path(path)
    if not inventory_path.is_file():
        raise InventoryError(f"Inventory file was not found: {inventory_path}")

    with inventory_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise InventoryError("Inventory CSV is empty or has no header row.")
        headers = {header.strip().lower(): header for header in reader.fieldnames if header}
        if "password" in headers:
            raise InventoryError(
                "Remove the 'password' column from the inventory. Passwords must be entered in the app."
            )
        host_column = next((headers[name] for name in _HOST_ALIASES if name in headers), None)
        if host_column is None:
            raise InventoryError("Inventory CSV needs a 'host' or 'ip' column.")

        devices: list[Device] = []
        seen: set[tuple[str, int]] = set()
        for row_number, row in enumerate(reader, start=2):
            if not any((value or "").strip() for value in row.values()):
                continue
            try:
                host = validate_host(row.get(host_column, ""))
                port = parse_port(_get(row, headers, "port"), default_port)
                username = (_get(row, headers, "username") or default_username).strip()
                device_type = (_get(row, headers, "device_type") or default_device_type).strip()
                name = (_get(row, headers, "name") or "").strip()
                if not username:
                    raise InventoryError("username is missing and no default was entered")
                if not device_type:
                    raise InventoryError("device_type is missing and no default was selected")
            except InventoryError as exc:
                raise InventoryError(f"Row {row_number}: {exc}") from exc

            key = (host.casefold(), port)
            if key in seen:
                raise InventoryError(f"Row {row_number}: duplicate target {host}:{port}")
            seen.add(key)
            devices.append(Device(host, username, port, device_type, name))

    if not devices:
        raise InventoryError("Inventory CSV contains no devices.")
    return devices


def _get(row: dict[str, str], headers: dict[str, str], key: str) -> str:
    original = headers.get(key)
    return (row.get(original, "") if original else "") or ""


def parse_commands(text: str) -> tuple[str, ...]:
    commands: list[str] = []
    block: list[str] | None = None

    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        marker = stripped.casefold()

        if block is not None:
            if marker == MULTILINE_START:
                raise InventoryError(
                    f"Line {line_number}: multiline command blocks cannot be nested."
                )
            if marker == MULTILINE_END:
                if not any(block_line.strip() for block_line in block):
                    raise InventoryError(
                        f"Line {line_number}: multiline command block is empty."
                    )
                commands.append("\n".join(block))
                block = None
                continue
            block.append(line)
            continue

        if marker == MULTILINE_START:
            block = []
        elif marker == MULTILINE_END:
            raise InventoryError(
                f"Line {line_number}: found {MULTILINE_END} without {MULTILINE_START}."
            )
        elif stripped and not line.lstrip().startswith("#"):
            commands.append(stripped)

    if block is not None:
        raise InventoryError(
            f"Multiline command block is missing its closing {MULTILINE_END} marker."
        )
    if not commands:
        raise InventoryError("Enter at least one command (one command per line).")
    return tuple(commands)

