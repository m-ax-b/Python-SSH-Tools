from pathlib import Path

import pytest

from ssh_command_center.models import Device, RunConfig
from ssh_command_center.runner import CommandRunner, export_summary


class FakeConnection:
    def send_command_timing(self, command: str, **_kwargs: object) -> str:
        return f"output for {command}"

    def disconnect(self) -> None:
        pass


def test_runner_executes_commands_and_does_not_persist_password(tmp_path: Path) -> None:
    captured: dict[str, object] = {}

    def connector(**kwargs: object) -> FakeConnection:
        captured.update(kwargs)
        return FakeConnection()

    config = RunConfig(
        password="do-not-store-me",
        commands=("show version", "show clock"),
        output_dir=tmp_path,
    )
    results = CommandRunner(connector).run(
        [Device("192.0.2.1", "admin", device_type="cisco_ios")],
        config,
        lambda _result: None,
    )
    assert results[0].status == "Completed"
    assert "$ show version" in results[0].output
    assert captured["password"] == "do-not-store-me"
    assert "do-not-store-me" not in repr(config)
    assert results[0].output_file is None


def test_summary_does_not_contain_password(tmp_path: Path) -> None:
    config = RunConfig(password="secret", commands=("show version",))
    result = CommandRunner(lambda **_kwargs: FakeConnection()).run(
        [Device("192.0.2.1", "admin")],
        config,
        lambda _result: None,
    )
    summary = tmp_path / "summary.csv"
    export_summary(summary, result)
    assert "secret" not in summary.read_text(encoding="utf-8-sig")


def test_runner_sends_multiline_block_as_one_command(tmp_path: Path) -> None:
    sent: list[str] = []

    class RecordingConnection(FakeConnection):
        def send_command_timing(self, command: str, **_kwargs: object) -> str:
            sent.append(command)
            return "macro saved"

    block = (
        "xCommand Macros Macro Save Name: \"Helpdesk\" Overwrite: True\n"
        "import xapi from 'xapi';\n"
        "\n"
        "  const panelId = 'HELPDESK';\n"
        "."
    )
    config = RunConfig(password="secret", commands=(block,))

    result = CommandRunner(lambda **_kwargs: RecordingConnection()).run(
        [Device("192.0.2.1", "admin")],
        config,
        lambda _result: None,
    )

    assert result[0].status == "Completed"
    assert sent == [block]


def test_runner_leaves_run_artifact_writing_to_exporter(tmp_path: Path) -> None:
    config = RunConfig(
        password="secret",
        commands=("show clock",),
        output_dir=tmp_path,
    )

    results = CommandRunner(lambda **_kwargs: FakeConnection()).run(
        [Device("192.0.2.1", "admin"), Device("192.0.2.2", "admin")],
        config,
        lambda _result: None,
    )

    assert all(result.output_file is None for result in results)
    assert list(tmp_path.rglob("*.txt")) == []


def test_cli_failure_stops_remaining_commands_for_only_that_target(tmp_path: Path) -> None:
    sent: dict[str, list[str]] = {}

    class PerDeviceConnection(FakeConnection):
        def __init__(self, host: str) -> None:
            self.host = host
            sent[host] = []

        def send_command_timing(self, command: str, **_kwargs: object) -> str:
            sent[self.host].append(command)
            if self.host == "192.0.2.1" and command == "scope chassis":
                return "% invalid command detected at '^' marker."
            return f"output for {command}"

    def connector(**kwargs: object) -> PerDeviceConnection:
        return PerDeviceConnection(str(kwargs["host"]))

    commands = ("show version", "scope chassis", "show cpu detail", "top")
    config = RunConfig(
        password="secret",
        commands=commands,
        workers=2,
    )
    results = CommandRunner(connector).run(
        [Device("192.0.2.1", "admin"), Device("192.0.2.2", "admin")],
        config,
        lambda _result: None,
    )
    by_host = {result.device.host: result for result in results}

    assert sent["192.0.2.1"] == ["show version", "scope chassis"]
    assert by_host["192.0.2.1"].status == "Failed"
    assert by_host["192.0.2.1"].commands_failed == 1
    assert by_host["192.0.2.1"].skipped_commands == ("show cpu detail", "top")
    assert sent["192.0.2.2"] == list(commands)
    assert by_host["192.0.2.2"].status == "Completed"


@pytest.mark.parametrize(
    ("response", "expected_reason"),
    (
        ("bad command\nCommand not recognized.\n", "Command not recognized"),
        (
            'xCommand Bad\n*r Result (status=Error):\n'
            '*r Result Reason: "Unknown command"\n** end\n\nERROR\n',
            "RoomOS reported an error result",
        ),
        ("% Ambiguous command: \"show con\"\n", "CLI rejected command"),
        ("% Incomplete command.\n", "CLI rejected command"),
        ("syntax error, expecting <command>.\n", "CLI syntax error"),
        ("Error: Unrecognized command found at '^' position.\n", "CLI rejected command"),
    ),
)
def test_common_cli_rejections_stop_the_target(
    response: str,
    expected_reason: str,
) -> None:
    sent: list[str] = []

    class RejectingConnection(FakeConnection):
        def send_command_timing(self, command: str, **_kwargs: object) -> str:
            sent.append(command)
            return response

    result = CommandRunner(lambda **_kwargs: RejectingConnection()).run(
        [Device("192.0.2.1", "admin")],
        RunConfig(password="secret", commands=("bad command", "show next")),
        lambda _result: None,
    )[0]

    assert result.status == "Failed"
    assert result.command_outputs[0].error == expected_reason
    assert result.skipped_commands == ("show next",)
    assert sent == ["bad command"]


def test_error_words_inside_valid_payload_do_not_imply_failure() -> None:
    class ValidConnection(FakeConnection):
        def send_command_timing(self, command: str, **_kwargs: object) -> str:
            return (
                "*c xConfiguration Macros Diagnostics JavascriptErrors: Off\n"
                "*c xConfiguration Security Audit OnError Action: Ignore\n"
            )

    result = CommandRunner(lambda **_kwargs: ValidConnection()).run(
        [Device("192.0.2.1", "admin")],
        RunConfig(password="secret", commands=("xconfig",)),
        lambda _result: None,
    )[0]

    assert result.status == "Completed"
    assert result.commands_completed == 1

