# Poly Endpoint Bulk Commands (Migration, Phonebooks, Ad‑hoc)

> A small suite of Netmiko-based scripts that read a device inventory and a list of Poly endpoint commands from CSVs, execute them over SSH, and log/export the results.

## Repository Overview

```
<root>/
├─ poly_migration.py           # run a fixed set of migration commands against devices
├─ poly_phonebooks.py         # export phonebook-related info; writes one XML per device
├─ poly_adhoc_commands.py     # run arbitrary ad‑hoc commands from CSV
├─ poly_migrationcommands.csv # commands for migration scenario (column: command)
├─ poly_phonebooksexport.csv  # commands to pull/export phonebook data (column: command)
├─ poly_adhoc_commands.csv    # user-provided ad‑hoc commands (column: command)
├─ devices.csv                # device inventory (columns: host, username, password, port)
├─ Poly_Migration_Script.bat  # convenience launcher (Windows)
├─ Poly_Phonebooks_Script.bat # convenience launcher (Windows)
├─ Poly_Adhoc_Script.bat      # convenience launcher (Windows)
└─ README.md                  # this document
```

## How It Works (Shared Flow)

1. Read **`devices.csv`** into a list of connection targets.
2. Read one of the CSV command lists (migration / phonebooks / ad‑hoc) with a header `command`.
3. For each device:

   * Open SSH with **Netmiko** using `device_type='generic_termserver'`, `fast_cli=False`, and a tolerant prompt match (`connection.expect_string = r'^\s*$'`).
   * Execute each command via `send_command_timing` and capture its output.
4. Write results:

   * **Migration / Ad‑hoc:** stream results to stdout (console/log).
   * **Phonebooks:** build an XML document containing each command and its output; write to `C:/EndpointPhoneBooks/<host>_output_<timestamp>.xml`.

## Scenarios

* **Migration (`poly_migration.py`)**

  * Purpose: run a curated set of migration commands across many endpoints.
  * Inputs: `devices.csv`, `poly_migrationcommands.csv`.
  * Output: console log of each command and its output per device.

* **Phonebook Export (`poly_phonebooks.py`)**

  * Purpose: fetch/export phonebook or directory‑related data from endpoints.
  * Inputs: `devices.csv`, `poly_phonebooksexport.csv`.
  * Output: one XML file per device under `C:/EndpointPhoneBooks/` containing timestamped command outputs.

* **Ad‑hoc (`poly_adhoc_commands.py`)**

  * Purpose: quickly run any arbitrary admin commands you list.
  * Inputs: `devices.csv`, `poly_adhoc_commands.csv`.
  * Output: console log of each command and its output per device.

## Usage

### Option A — Keep the original Windows paths

Place files as referenced by the scripts (e.g., `C:\\BulkSSH\\devices.csv`, `C:\\BulkSSH\\poly_*.csv`). Then run:

```bat
REM Migration
python poly_migration.py

REM Phonebooks
python poly_phonebooks.py

REM Ad‑hoc
python poly_adhoc_commands.py
```

Or double‑click the corresponding `Poly_*.bat` files.

### Option B — Use a portable project folder

If you prefer relative paths:

1. Move all files into a working folder/repo.
2. Update the CSV paths in the scripts to `./devices.csv`, `./poly_migrationcommands.csv`, etc.
3. Run the same `python <script>.py` commands from that folder.

## CSV Formats

* **`devices.csv`** (required columns):

  * `host`, `username`, `password`, `port`
* **Command CSVs** (one row per command):

  * header: `command`

## Notes & Tips

* **Prompt variability:** `send_command_timing` is used to tolerate variable prompts/echo; if your devices have a stable prompt, you may switch to `send_command` with an explicit `expect_string`.
* **Security:** avoid committing real credentials; prefer environment variables or a secret manager. If you must use CSV, keep it out of version control.
* **Batch size / throttling:** for large fleets, consider batching devices and/or adding basic retry/backoff.
* **Output capture:** pipe stdout to a log file for audit trails when running migration/ad‑hoc.
* **Error handling:** failures print to console; you can extend the scripts to write a per‑device status report.

---

*This README was generated from the uploaded scripts and CSVs; adjust names/paths as needed for your environment.*
