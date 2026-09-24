# SSH Command Center

A single desktop application for the workflows that were previously spread across the Python SSH Tools scripts. It runs an ad-hoc list of CLI commands against one device or a CSV inventory and captures clear per-device results.

## Why this is safer and easier

- Passwords are entered immediately before a run. They are never accepted in inventory CSVs, logged, or exported, and the password field is cleared when execution starts.
- Every run has a review screen showing the device count, exact commands, and host-key verification state.
- Single-device and CSV batch work use the same screen and execution engine.
- Batch work runs in parallel with a configurable limit, while results appear as each device finishes.
- Each device gets a completed/failed row, elapsed time, detailed output, and a timestamped run transcript.
- Built-in presets cover common RoomOS and Cisco IOS workflows, but the command box is always editable.
- A Stop button prevents further commands from being issued after the current SSH operation returns.
- Summary CSV exports are protected against spreadsheet formula injection.

> Python cannot guarantee that an immutable string is physically overwritten in process memory. The app minimizes exposure by keeping the password only in the active run object and clearing the visible field immediately. It does not persist the value anywhere.

## Quick start on Windows

Install [Python 3.10 or newer](https://www.python.org/downloads/), then double-click `launch.bat`. The first launch creates a private `.venv` and installs Netmiko; later launches open the app directly.

For a developer setup:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m ssh_command_center
```

Run tests with:

```powershell
pytest
```

## Inventory CSV

Use `examples/devices.csv` as the template:

```csv
name,host,username,port,device_type
Room 101,192.0.2.10,admin,22,generic_termserver
Branch Router,router.example.net,netadmin,22,cisco_ios
```

Only `host` is required if the UI supplies the username, port, and device type defaults. `ip`, `ip_address`, and `address` are also accepted as the host column. Blank rows are ignored and duplicate host/port pairs are rejected.

Do not add a `password` column. The application deliberately rejects inventories containing one, even if its cells are blank. This prevents the old insecure format from returning.

## Device types

The default `generic_termserver` deliberately preserves the connection behavior proven by the existing scripts. The editable dropdown also exposes Netmiko's installed SSH platform types for advanced users who intentionally need another driver.

## Host-key verification

The advanced host-key checkbox uses the current user's OpenSSH `known_hosts` file. Turn it on when the team's device keys are managed there. A missing or changed key will fail safely instead of connecting. It is off by default to ease migration from the legacy scripts, and its state is always shown on the confirmation screen.

## Output

The collection-profile dropdown includes ad hoc commands and fleet snapshots for Cisco RoomOS, Poly TelePresence, Cisco UCS CIMC, and Cisco IOS. A Cisco IOS running-config capture is also included. `generic_termserver` remains the default connection type regardless of profile.

Every run creates three files beneath `output/<run timestamp>/`:

- `collection.json` is the canonical machine-readable result and contains complete command responses.
- `batch-execution-report.xlsx` contains target status, duration, command counts, failed command names, failure categories, and concise errors. It contains no command-response payload data.
- `batch-transcript.txt` contains the readable combined transcript for every target.

There are no output-format checkboxes. These folders are ignored by Git. The manual summary export contains target metadata, status, duration, output path, and sanitized error text — never credentials.

If any command fails for a target, all later commands for that target are skipped because ordered CLI sequences may depend on earlier state. Other targets in the batch continue independently.

Netmiko confirms that a command was transmitted and a response was received; it does not provide a universal device-side exit status. The application therefore uses conservative terminology:

- **Completed** means the response returned without a recognized CLI rejection. It does not prove that the command produced the intended device state.
- **Failed** means the SSH operation raised an exception or the response contained a high-confidence rejection marker, including RoomOS error results, `Command not recognized.`, Cisco-style invalid/ambiguous/incomplete markers, or common syntax-error forms.
- **Skipped** means the command was not sent because an earlier command failed for that target.

Unfamiliar vendor wording remains in JSON and the transcript even if it is not yet classified. Add new failure markers only from sanitized real-device evidence to avoid false positives in ordinary command output.

See [Collection profiles and output](COLLECTION_PROFILES.md) for profile boundaries, artifacts, and the process for adding tested device profiles.

Double-click any result row to inspect its full CLI transcript without opening a file.

## Multiline command blocks

Ad hoc input normally treats each non-empty line as a separate CLI command. For a stateful multiline payload—such as `xCommand Macros Macro Save` followed by JavaScript—wrap only that operation with `:::multiline` and `:::end`. The markers are not sent to the device; every line between them is preserved and submitted as one Netmiko operation. Commands before and after the block remain independent.

```text
xCommand Macros Runtime Status
:::multiline
xCommand Macros Macro Save Name: "NTT VNOC Helpdesk" Overwrite: True
import xapi from 'xapi';

// JavaScript continues here. Blank lines and indentation are preserved.
.
:::end
xCommand Macros Macro Activate Name: "NTT VNOC Helpdesk"
```

An unclosed, nested, stray, or empty block is rejected before any device connection begins.

## Suggested rollout

1. Test one known device with a harmless command such as `xStatus SystemUnit` or `show clock`.
2. Copy `examples/devices.csv`, replace the sample documentation addresses, and test a two-device batch.
3. Add verified SSH keys to `known_hosts` and enable strict host-key verification.
4. Package the app for non-Python users after the team confirms its device types and command presets. PyInstaller is a good follow-up, but keeping the first release as source makes field troubleshooting much easier.

