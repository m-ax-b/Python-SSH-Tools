from pathlib import Path

import pytest

from ssh_command_center.inventory import InventoryError, load_devices, parse_commands, single_device


def test_password_column_is_rejected(tmp_path: Path) -> None:
    inventory = tmp_path / "devices.csv"
    inventory.write_text("host,username,password\n192.0.2.1,admin,secret\n", encoding="utf-8")
    with pytest.raises(InventoryError, match="Remove the 'password' column"):
        load_devices(inventory, default_username="")


def test_csv_uses_defaults_and_row_overrides(tmp_path: Path) -> None:
    inventory = tmp_path / "devices.csv"
    inventory.write_text(
        "name,host,username,port,device_type\n"
        "Room A,192.0.2.1,,,\n"
        "Room B,room-b.example.net,bob,2222,cisco_ios\n",
        encoding="utf-8",
    )
    devices = load_devices(
        inventory,
        default_username="alice",
        default_device_type="generic_termserver",
    )
    assert devices[0].username == "alice"
    assert devices[0].port == 22
    assert devices[1].username == "bob"
    assert devices[1].port == 2222


def test_duplicate_targets_are_rejected(tmp_path: Path) -> None:
    inventory = tmp_path / "devices.csv"
    inventory.write_text("host\n192.0.2.1\n192.0.2.1\n", encoding="utf-8")
    with pytest.raises(InventoryError, match="duplicate target"):
        load_devices(inventory, default_username="admin")


def test_parse_commands_ignores_comments_and_blank_lines() -> None:
    assert parse_commands("# note\nshow version\n\nshow clock\n") == (
        "show version",
        "show clock",
    )


def test_parse_commands_preserves_mixed_multiline_block() -> None:
    text = (
        "xCommand Macros Runtime Status\n"
        ":::multiline\n"
        "xCommand Macros Macro Save Name: \"Helpdesk\" Overwrite: True\n"
        "import xapi from 'xapi';\n"
        "\n"
        "  const panelId = 'HELPDESK';\n"
        ".\n"
        ":::end\n"
        "xCommand Macros Macro Activate Name: \"Helpdesk\"\n"
    )

    assert parse_commands(text) == (
        "xCommand Macros Runtime Status",
        "xCommand Macros Macro Save Name: \"Helpdesk\" Overwrite: True\n"
        "import xapi from 'xapi';\n"
        "\n"
        "  const panelId = 'HELPDESK';\n"
        ".",
        "xCommand Macros Macro Activate Name: \"Helpdesk\"",
    )


@pytest.mark.parametrize(
    ("text", "message"),
    (
        (":::multiline\nshow clock\n", "missing its closing"),
        (":::end\n", "without :::multiline"),
        (":::multiline\n:::end\n", "block is empty"),
        (":::multiline\n:::multiline\n:::end\n", "cannot be nested"),
    ),
)
def test_parse_commands_rejects_malformed_multiline_blocks(text: str, message: str) -> None:
    with pytest.raises(InventoryError, match=message):
        parse_commands(text)


def test_single_device_validates_port() -> None:
    with pytest.raises(InventoryError, match="between 1 and 65535"):
        single_device("192.0.2.1", "admin", "70000", "cisco_ios")

