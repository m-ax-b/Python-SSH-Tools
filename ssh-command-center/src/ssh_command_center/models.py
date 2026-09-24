from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Device:
    host: str
    username: str
    port: int = 22
    device_type: str = "generic_termserver"
    name: str = ""

    @property
    def label(self) -> str:
        return self.name or self.host


@dataclass(slots=True)
class RunConfig:
    password: str = field(repr=False)
    commands: tuple[str, ...]
    timeout: int = 30
    workers: int = 4
    strict_host_keys: bool = False
    output_dir: Path = Path("output")


@dataclass(frozen=True, slots=True)
class CommandOutput:
    command: str
    output: str
    status: str = "Completed"
    error: str = ""


@dataclass(frozen=True, slots=True)
class DeviceResult:
    device: Device
    status: str
    output: str
    elapsed_seconds: float
    error: str = ""
    output_file: Path | None = None
    command_outputs: tuple[CommandOutput, ...] = ()
    skipped_commands: tuple[str, ...] = ()
    failure_category: str = ""

    @property
    def commands_attempted(self) -> int:
        return len(self.command_outputs)

    @property
    def commands_failed(self) -> int:
        return sum(command.status == "Failed" for command in self.command_outputs)

    @property
    def commands_completed(self) -> int:
        return sum(command.status == "Completed" for command in self.command_outputs)

