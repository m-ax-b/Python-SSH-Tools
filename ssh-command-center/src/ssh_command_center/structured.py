from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import xlsxwriter

from .models import DeviceResult
from .profiles import CollectionProfile


@dataclass(frozen=True, slots=True)
class ExportedCollection:
    json_path: Path
    excel_path: Path
    transcript_path: Path

    @property
    def paths(self) -> tuple[Path, ...]:
        return (self.json_path, self.excel_path, self.transcript_path)


def export_collection(
    profile: CollectionProfile,
    results: list[DeviceResult],
    output_dir: Path,
) -> ExportedCollection:
    now = datetime.now().astimezone()
    generated_at = now.isoformat(timespec="seconds")
    stamp = now.strftime("%Y-%m-%d_%H-%M-%S_%f")
    run_dir = output_dir / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    collected = tuple(results)

    json_path = run_dir / "collection.json"
    excel_path = run_dir / "batch-execution-report.xlsx"
    transcript_path = run_dir / "batch-transcript.txt"
    _write_consolidated_raw(transcript_path, profile, collected, generated_at)
    payload = _json_payload(profile, collected, generated_at, transcript_path)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_excel(
        excel_path,
        profile,
        collected,
        generated_at,
        transcript_path,
    )

    return ExportedCollection(json_path, excel_path, transcript_path)


def _json_payload(
    profile: CollectionProfile,
    results: tuple[DeviceResult, ...],
    generated_at: str,
    transcript_path: Path,
) -> dict[str, Any]:
    return {
        "schema_version": 3,
        "generated_at": generated_at,
        "profile": {
            "id": profile.id,
            "label": profile.label,
        },
        "summary": {
            "targets": len(results),
            "completed": sum(result.status == "Completed" for result in results),
            "failed": sum(result.status == "Failed" for result in results),
            "cancelled": sum(result.status == "Cancelled" for result in results),
        },
        "devices": [
            {
                "name": result.device.name,
                "host": result.device.host,
                "port": result.device.port,
                "device_type": result.device.device_type,
                "status": result.status,
                "elapsed_seconds": round(result.elapsed_seconds, 3),
                "failure_category": result.failure_category,
                "error": result.error,
                "commands_attempted": result.commands_attempted,
                "commands_completed": result.commands_completed,
                "commands_failed": result.commands_failed,
                "commands_skipped": list(result.skipped_commands),
                "commands": [
                    {
                        "command": command.command,
                        "status": command.status,
                        "error": command.error,
                        "output": command.output,
                    }
                    for command in result.command_outputs
                ],
                "raw_output_file": str(transcript_path),
            }
            for result in results
        ],
    }


def _write_excel(
    path: Path,
    profile: CollectionProfile,
    results: tuple[DeviceResult, ...],
    generated_at: str,
    transcript_path: Path,
) -> None:
    workbook = xlsxwriter.Workbook(path)
    try:
        sheet = workbook.add_worksheet("Batch Execution")
        sheet.hide_gridlines(2)
        title_format = workbook.add_format(
            {"bold": True, "font_size": 14, "font_color": "#183153"}
        )
        label_format = workbook.add_format({"bold": True, "font_color": "#183153"})
        header_format = workbook.add_format(
            {
                "bold": True,
                "font_color": "#FFFFFF",
                "bg_color": "#183153",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
            }
        )
        status_failed = workbook.add_format(
            {"bg_color": "#FCE8E6", "font_color": "#B3261E"}
        )
        status_cancelled = workbook.add_format(
            {"bg_color": "#FFF4CE", "font_color": "#7A4D00"}
        )

        sheet.write_string(1, 0, "SSH Command Center batch execution report", title_format)
        metadata = (
            ("Profile", profile.label),
            ("Generated", generated_at),
            ("Targets", len(results)),
            ("Completed", sum(result.status == "Completed" for result in results)),
            ("Failed", sum(result.status == "Failed" for result in results)),
            ("Cancelled", sum(result.status == "Cancelled" for result in results)),
            ("JSON artifact", "collection.json"),
            ("Excel artifact", "batch-execution-report.xlsx"),
            ("Raw artifact", transcript_path.name),
        )
        for row, (label, value) in enumerate(metadata, start=3):
            sheet.write_string(row, 0, label, label_format)
            if isinstance(value, int):
                sheet.write_number(row, 1, value)
            else:
                sheet.write_string(row, 1, value)

        headers = (
            "Name",
            "Host",
            "Port",
            "Device Type",
            "Status",
            "Seconds",
            "Attempted",
            "Completed",
            "Failed",
            "Skipped",
            "Failed Command",
            "Failure Category",
            "Error",
        )
        header_row = 13
        for column, header in enumerate(headers):
            sheet.write_string(header_row, column, header, header_format)

        for row, result in enumerate(results, start=header_row + 1):
            failed_commands = "; ".join(
                _command_label(command.command)
                for command in result.command_outputs
                if command.status == "Failed"
            )
            values: tuple[str | int | float, ...] = (
                result.device.name,
                result.device.host,
                result.device.port,
                result.device.device_type,
                result.status,
                round(result.elapsed_seconds, 2),
                result.commands_attempted,
                result.commands_completed,
                result.commands_failed,
                len(result.skipped_commands),
                failed_commands,
                result.failure_category,
                result.error,
            )
            for column, value in enumerate(values):
                if isinstance(value, (int, float)):
                    sheet.write_number(row, column, value)
                elif value == "":
                    sheet.write_blank(row, column, None)
                else:
                    sheet.write_string(row, column, value)

        last_row = max(header_row, header_row + len(results))
        sheet.autofilter(header_row, 0, last_row, len(headers) - 1)
        sheet.freeze_panes(header_row + 1, 0)
        sheet.set_column(0, 0, 20)
        sheet.set_column(1, 1, 18)
        sheet.set_column(2, 2, 8)
        sheet.set_column(3, 4, 20)
        sheet.set_column(5, 9, 11)
        sheet.set_column(10, 10, 34)
        sheet.set_column(11, 11, 20)
        sheet.set_column(12, 12, 46)
        sheet.conditional_format(
            header_row + 1,
            4,
            last_row,
            4,
            {
                "type": "text",
                "criteria": "containing",
                "value": "Failed",
                "format": status_failed,
            },
        )
        sheet.conditional_format(
            header_row + 1,
            4,
            last_row,
            4,
            {
                "type": "text",
                "criteria": "containing",
                "value": "Cancelled",
                "format": status_cancelled,
            },
        )
    finally:
        workbook.close()


def _write_consolidated_raw(
    path: Path,
    profile: CollectionProfile,
    results: tuple[DeviceResult, ...],
    generated_at: str,
) -> None:
    lines = [
        "SSH Command Center batch transcript",
        f"Generated: {generated_at}",
        f"Profile: {profile.label} ({profile.id})",
        f"Devices: {len(results)}",
        "",
    ]
    for index, result in enumerate(results, start=1):
        lines.extend(
            (
                "=" * 80,
                f"Device {index} of {len(results)}",
                f"Name: {result.device.name}",
                f"Host: {result.device.host}",
                f"Port: {result.device.port}",
                f"Device type: {result.device.device_type}",
                f"Status: {result.status}",
                f"Elapsed seconds: {result.elapsed_seconds:.3f}",
                f"Failure category: {result.failure_category}",
                f"Error: {result.error}",
                f"Commands skipped: {len(result.skipped_commands)}",
                "",
            )
        )
        if result.command_outputs:
            for command_index, command in enumerate(result.command_outputs, start=1):
                lines.extend(
                    (
                        "-" * 80,
                        f"Command {command_index} of {len(result.command_outputs)}:",
                        command.command,
                        f"Status: {command.status}",
                        f"Error: {command.error}",
                        "",
                        "Output:",
                        command.output.rstrip(),
                        "",
                    )
                )
        elif result.output:
            lines.extend(("Output:", result.output.rstrip(), ""))
        else:
            lines.extend(("No command output was returned.", ""))

    path.write_text("\n".join(lines), encoding="utf-8")


def _command_label(command: str) -> str:
    first_line = command.splitlines()[0].strip() if command else "<empty command>"
    return first_line if len(first_line) <= 120 else first_line[:117] + "..."
