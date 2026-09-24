import json
import zipfile
from pathlib import Path

from ssh_command_center.models import CommandOutput, Device, DeviceResult
from ssh_command_center.profiles import profile_by_id
from ssh_command_center.structured import export_collection


def successful_result(output: str = "runtime payload") -> DeviceResult:
    return DeviceResult(
        device=Device("192.0.2.10", "admin", name="Device 10"),
        status="Completed",
        output="captured transcript",
        elapsed_seconds=1.25,
        command_outputs=(CommandOutput("show version", output),),
    )


def xlsx_xml(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        return "\n".join(
            archive.read(name).decode("utf-8", errors="ignore")
            for name in archive.namelist()
            if name.endswith(".xml")
        )


def test_all_three_run_artifacts_are_mandatory(tmp_path: Path) -> None:
    marker = "PAYLOAD-MUST-NOT-APPEAR-IN-EXCEL"
    exported = export_collection(
        profile_by_id("adhoc"),
        [successful_result(marker)],
        tmp_path,
    )

    assert exported.json_path.name == "collection.json"
    assert exported.excel_path.name == "batch-execution-report.xlsx"
    assert exported.transcript_path.name == "batch-transcript.txt"
    assert exported.json_path.is_file()
    assert exported.excel_path.is_file()
    assert exported.transcript_path.is_file()
    assert len(exported.paths) == 3
    payload = json.loads(exported.json_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 3
    assert payload["summary"]["completed"] == 1
    assert payload["devices"][0]["commands"][0]["output"] == marker
    assert "cmdb_records" not in payload["devices"][0]
    assert marker in exported.transcript_path.read_text(encoding="utf-8")

    workbook_xml = xlsx_xml(exported.excel_path)
    assert "Batch Execution" in workbook_xml
    assert marker not in workbook_xml
    assert "CMDB Import" not in workbook_xml


def test_excel_reports_command_failure_without_response_payload(tmp_path: Path) -> None:
    result = DeviceResult(
        device=Device("192.0.2.11", "admin", name="Device 11"),
        status="Failed",
        output="sensitive response payload",
        elapsed_seconds=2.5,
        error="Command failed: bad command (CLI rejected command)",
        command_outputs=(
            CommandOutput(
                "bad command",
                "% invalid command detected",
                status="Failed",
                error="CLI rejected command",
            ),
        ),
        skipped_commands=("show next",),
        failure_category="CLI rejection",
    )
    exported = export_collection(
        profile_by_id("adhoc"),
        [result],
        tmp_path,
    )
    workbook_xml = xlsx_xml(exported.excel_path)
    assert "bad command" in workbook_xml
    assert "CLI rejection" in workbook_xml
    assert "% invalid command detected" not in workbook_xml
    assert "sensitive response payload" not in workbook_xml


def test_batch_raw_output_is_one_file_with_all_devices(tmp_path: Path) -> None:
    successful = DeviceResult(
        Device("192.0.2.20", "admin", name="Room 20"),
        "Completed",
        "output for show clock",
        1.0,
        command_outputs=(CommandOutput("show clock", "12:00:00"),),
    )
    failed = DeviceResult(
        Device("192.0.2.21", "admin", name="Room 21"),
        "Failed",
        "",
        2.0,
        error="Connection timed out",
        skipped_commands=("show clock",),
        failure_category="Timeout",
    )

    exported = export_collection(
        profile_by_id("adhoc"),
        [successful, failed],
        tmp_path,
    )

    transcript = exported.transcript_path
    assert transcript.name == "batch-transcript.txt"
    content = transcript.read_text(encoding="utf-8")
    assert "Devices: 2" in content
    assert "Room 20" in content and "192.0.2.20" in content
    assert "Command 1 of 1:" in content and "12:00:00" in content
    assert "Room 21" in content and "Connection timed out" in content

    payload = json.loads(exported.json_path.read_text(encoding="utf-8"))
    assert len(payload["devices"]) == 2
    assert {item["raw_output_file"] for item in payload["devices"]} == {
        str(transcript)
    }


def test_cimc_profile_preserves_scope_navigation_order() -> None:
    commands = profile_by_id("cisco_ucs_cimc_fleet_snapshot").commands
    assert commands[3:9] == (
        "scope chassis",
        "show cpu detail",
        "show dimm detail",
        "show hdd detail",
        "show psu detail",
        "top",
    )
    assert commands[9:14] == (
        "scope cimc",
        "show firmware detail",
        "show network detail",
        "top",
        "scope sensor",
    )
