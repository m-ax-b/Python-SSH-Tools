# Collection profiles and output

Collection profiles support a deliberately small device ecosystem. Each profile supplies an ordered command sequence. It never changes the selected Netmiko driver; `generic_termserver` remains the team's default.

Commands run sequentially over one SSH session per target. If a command raises an exception or returns a recognized high-confidence CLI rejection, the application marks that command failed and skips every later command for that target. Other devices in the batch continue independently.

## Included profiles

### Ad hoc commands

Runs commands supplied by the user. Each non-empty line is normally one command. Use the documented multiline markers only when one Netmiko operation must contain an embedded multiline payload.

### Cisco RoomOS — fleet snapshot

Collects `xconfig`, `xstatus`, macro runtime and inventory state, and UI extension inventory. Macro source code and runtime logs are not requested by the profile.

### Poly TelePresence — fleet snapshot

Runs `exportprofile` as a configuration snapshot. This output is not described as a tested or restore-ready backup. The response is retained in canonical JSON and the run transcript.

### Cisco UCS CIMC — fleet snapshot

Collects read-only C-Series inventory, fault, firmware, network, and sensor responses. The command list uses `scope` and `top` as ordinary ordered commands in the same session. It defaults to the application's existing `generic_termserver` behavior.

### Cisco IOS — fleet snapshot

Runs `show version`, `show inventory`, and `show ip interface brief`.

### Cisco IOS — running-config capture

Disables terminal pagination and captures `show running-config`. The name deliberately avoids promising a complete vendor-native restore package.

## Run artifacts

Every completed run writes these files under `output/<run timestamp>/`:

- `collection.json` is the canonical machine-readable artifact. It contains device metadata, complete command responses, command status, errors, and skipped commands.
- `batch-execution-report.xlsx` is a human-readable execution report. It contains profile and run counts plus one row per target with connection status, duration, command counts, the failed command name, failure category, and concise error. It never contains command-response payloads.
- `batch-transcript.txt` contains all target transcripts in one readable text artifact.

All three artifacts are mandatory and the UI has no output-format selectors.

## Command result terminology

- **Completed** means a response returned without a recognized rejection marker. It does not prove the intended device-side change occurred.
- **Failed** means the SSH operation raised an exception or the response contained a high-confidence CLI rejection.
- **Skipped** means an earlier command failed for that target, so the command was not sent.

Recognized failures include observed RoomOS `status=Error` results and `Command not recognized.`, Cisco-style percent-prefixed invalid/ambiguous/incomplete messages, and conservative common syntax-error forms. The application does not treat every occurrence of words such as `error` or `failed` as a command failure because those words commonly appear in valid status and configuration payloads.

CMDB transformation is downstream from the canonical JSON. The application contains no TextFSM templates or CMDB-specific workbook logic.

## Adding or revising a profile

1. Define a narrow, ordered, read-only command sequence where possible.
2. Validate it against sanitized output from supported device and firmware versions.
3. Confirm that scope-changing commands stay in the same SSH session.
4. Confirm that a failed command stops later commands for only that target.
5. Keep response interpretation downstream unless generic execution status is sufficient.
