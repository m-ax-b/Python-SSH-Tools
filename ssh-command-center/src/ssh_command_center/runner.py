from __future__ import annotations

import csv
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Protocol

from .models import CommandOutput, Device, DeviceResult, RunConfig


class Connection(Protocol):
    def send_command_timing(self, command: str, **kwargs: object) -> str: ...
    def disconnect(self) -> None: ...


Connector = Callable[..., Connection]
ResultCallback = Callable[[DeviceResult], None]

_CLI_FAILURE_PATTERNS = (
    (
        "RoomOS reported an error result",
        re.compile(r"\(\s*status\s*=\s*error\s*\)", re.IGNORECASE),
    ),
    (
        "Command not recognized",
        re.compile(r"^\s*command\s+(?:not recognized|not found)\.?\s*$", re.IGNORECASE | re.MULTILINE),
    ),
    (
        "CLI rejected command",
        re.compile(
            r"^\s*%\s*(?:invalid|incomplete|ambiguous|unknown|unrecognized|error)\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "CLI rejected command",
        re.compile(
            r"^\s*(?:invalid|incomplete|ambiguous|unknown|unrecognized|unsupported)\s+command\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "CLI syntax error",
        re.compile(r"^\s*(?:syntax|parse)\s+error\b", re.IGNORECASE | re.MULTILINE),
    ),
    (
        "CLI rejected command",
        re.compile(
            r"^\s*(?:error|minor|major):.*\b(?:invalid|incomplete|ambiguous|unknown|unrecognized|unsupported)\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)


class CommandRunner:
    def __init__(self, connector: Connector | None = None) -> None:
        self._connector = connector
        self._cancelled = threading.Event()

    def cancel(self) -> None:
        """Stop scheduling work; active SSH calls finish their current operation."""
        self._cancelled.set()

    def run(
        self,
        devices: list[Device],
        config: RunConfig,
        on_result: ResultCallback,
    ) -> list[DeviceResult]:
        self._cancelled.clear()
        results: list[DeviceResult] = []
        max_workers = max(1, min(config.workers, len(devices)))
        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ssh") as pool:
            futures: dict[Future[DeviceResult], Device] = {}
            for device in devices:
                if self._cancelled.is_set():
                    break
                futures[pool.submit(self._run_device, device, config)] = device

            for future in as_completed(futures):
                result = future.result()
                results.append(result)
                on_result(result)
        return results

    def _run_device(self, device: Device, config: RunConfig) -> DeviceResult:
        if self._cancelled.is_set():
            return DeviceResult(
                device,
                "Cancelled",
                "",
                0.0,
                "Run cancelled",
                skipped_commands=config.commands,
                failure_category="Cancelled",
            )

        started = time.monotonic()
        connection: Connection | None = None
        transcript: list[str] = []
        command_outputs: list[CommandOutput] = []
        active_index = -1
        try:
            connector = self._connector or _netmiko_connector()
            connection = connector(
                device_type=device.device_type,
                host=device.host,
                username=device.username,
                password=config.password,
                port=device.port,
                fast_cli=False,
                conn_timeout=config.timeout,
                auth_timeout=config.timeout,
                banner_timeout=config.timeout,
                ssh_strict=config.strict_host_keys,
                system_host_keys=config.strict_host_keys,
            )
            for index, command in enumerate(config.commands):
                active_index = index
                if self._cancelled.is_set():
                    elapsed = time.monotonic() - started
                    return DeviceResult(
                        device,
                        "Cancelled",
                        "\n\n".join(transcript),
                        elapsed,
                        "Stopped before all commands completed",
                        command_outputs=tuple(command_outputs),
                        skipped_commands=config.commands[index:],
                        failure_category="Cancelled",
                    )
                output = connection.send_command_timing(
                    command,
                    read_timeout=config.timeout,
                    strip_prompt=False,
                    strip_command=False,
                )
                transcript.append(f"$ {command}\n{output.rstrip()}")
                failure_reason = _cli_failure_reason(output)
                if failure_reason:
                    command_outputs.append(
                        CommandOutput(
                            command,
                            output,
                            status="Failed",
                            error=failure_reason,
                        )
                    )
                    elapsed = time.monotonic() - started
                    combined = "\n\n".join(transcript)
                    return DeviceResult(
                        device=device,
                        status="Failed",
                        output=combined,
                        elapsed_seconds=elapsed,
                        error=(
                            f"Command failed: {_command_label(command)} "
                            f"({failure_reason})"
                        ),
                        command_outputs=tuple(command_outputs),
                        skipped_commands=config.commands[index + 1 :],
                        failure_category="CLI rejection",
                    )
                command_outputs.append(CommandOutput(command, output))

            elapsed = time.monotonic() - started
            combined = "\n\n".join(transcript)
            return DeviceResult(
                device,
                "Completed",
                combined,
                elapsed,
                command_outputs=tuple(command_outputs),
            )
        except Exception as exc:  # Netmiko exposes several vendor-specific exception types.
            elapsed = time.monotonic() - started
            safe_error = _safe_error(exc, config.password)
            if connection is not None and 0 <= active_index < len(config.commands):
                failed_command = config.commands[active_index]
                command_outputs.append(
                    CommandOutput(
                        failed_command,
                        "",
                        status="Failed",
                        error=safe_error,
                    )
                )
                transcript.append(f"$ {failed_command}\n[command error] {safe_error}")
                skipped_commands = config.commands[active_index + 1 :]
            else:
                skipped_commands = config.commands
            combined = "\n\n".join(transcript)
            return DeviceResult(
                device=device,
                status="Failed",
                output=combined,
                elapsed_seconds=elapsed,
                error=safe_error,
                command_outputs=tuple(command_outputs),
                skipped_commands=skipped_commands,
                failure_category=_exception_category(exc, connection is not None),
            )
        finally:
            if connection is not None:
                try:
                    connection.disconnect()
                except Exception:
                    pass


def export_summary(path: str | Path, results: list[DeviceResult]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=("name", "host", "port", "device_type", "status", "seconds", "output_file", "error"),
        )
        writer.writeheader()
        for result in results:
            writer.writerow(
                {
                    "name": _csv_safe(result.device.name),
                    "host": _csv_safe(result.device.host),
                    "port": result.device.port,
                    "device_type": _csv_safe(result.device.device_type),
                    "status": result.status,
                    "seconds": f"{result.elapsed_seconds:.2f}",
                    "output_file": str(result.output_file or ""),
                    "error": _csv_safe(result.error),
                }
            )


def _netmiko_connector() -> Connector:
    from netmiko import ConnectHandler

    return ConnectHandler


def _cli_failure_reason(output: str) -> str | None:
    for reason, pattern in _CLI_FAILURE_PATTERNS:
        if pattern.search(output):
            return reason
    return None


def _command_label(command: str) -> str:
    first_line = command.splitlines()[0].strip() if command else "<empty command>"
    return first_line if len(first_line) <= 120 else first_line[:117] + "..."


def _exception_category(exc: Exception, command_started: bool) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(token in text for token in ("auth", "password", "permission denied")):
        return "Authentication"
    if "timeout" in text or "timed out" in text:
        return "Timeout"
    if any(token in text for token in ("connection", "socket", "dns", "refused", "unreachable")):
        return "Connection"
    return "Command exception" if command_started else "Connection"


def _safe_error(exc: Exception, password: str) -> str:
    message = f"{type(exc).__name__}: {exc}"
    if password:
        message = message.replace(password, "[REDACTED]")
    return message


def _csv_safe(value: str) -> str:
    """Prevent spreadsheet formula execution when a summary CSV is opened."""
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value

