# Network Asset Collection (TextFSM + Netmiko)

> Connect to devices listed in a CSV, run asset/inventory commands from a CSV, parse the output with a TextFSM template, and export a clean Excel report.

## Repository Overview

A quick map of what's here:

```
<root>/
├─ TextFSMTest.py           # main runner: connects, executes commands, parses, exports
├─ AssetCollection.textfsm  # TextFSM parsing template for the combined command output
├─ devices.csv              # device inventory (columns: host, username, password, port)
├─ assetcommands.csv        # CLI commands to run (column: command)
└─ README.md                # this document
```

## Components & Relationships

* **`TextFSMTest.py`** — Orchestrates the flow:

  1. reads **`devices.csv`** and **`assetcommands.csv`**;
  2. opens SSH sessions via **Netmiko** to each device;
  3. executes each command in order (timing-friendly) and concatenates outputs with `---` separators;
  4. parses the combined output using **`AssetCollection.textfsm`**;
  5. writes an Excel report named `assetcollection_<timestamp>.xlsx` using **xlsxwriter**.

* **`AssetCollection.textfsm`** — Template that extracts fields like `System_Name`, `Serial`, `Hardware_UDI`, `Product_Id`, `Software_Version`, camera details, and per‑device peripherals (`NAME`, `NETWORK_ADDRESS`, `SERIAL_NUMBER`). Variable names in this file become the Excel column headers.

* **`devices.csv`** — Device inventory. Sample header present in the repo: `host,username,password,port`.

* **`assetcommands.csv`** — Command list. Sample entries provided: `xconfig`, `xstatus` (one per row under the `command` column).

```
[devices.csv] + [assetcommands.csv]
           \           /
            v         v
              TextFSMTest.py  --(raw CLI)-->  [combined output]
                        |                      (--- separators)
                        v
              AssetCollection.textfsm  --(parse)-->  [rows, headers]
                        |
                        v
                 Excel report (.xlsx)
```

## How to Run

### Prerequisites

* **Python** 3.10+ recommended
* **Packages:** `netmiko`, `textfsm`, `xlsxwriter`
* **Network access:** to the targets listed in `devices.csv`
* **Credentials:** provided in `devices.csv`

> The script references **Windows paths** like `C:\TextFSM\...`. You can keep that layout or switch to relative paths (see Usage).

### Setup

```bash
# clone & enter
# git clone <repo-url>
# cd <repo>

# install dependencies
# Python
# python -m venv .venv && source .venv/bin/activate
# pip install -r requirements.txt

# Node
# npm ci
```

### Usage

**Option A — keep Windows paths (as in script):**

1. Place files under `C:\TextFSM\`:

   * `C:\TextFSM\TextFSMTest.py`
   * `C:\TextFSM\devices.csv`
   * `C:\TextFSM\assetcommands.csv`
   * `C:\TextFSM\AssetCollection.textfsm`
2. Run:

```bash
python C:\TextFSM\TextFSMTest.py
```

The script writes an Excel file like:

```
C:\TextFSM\assetcollection_YYYY-MM-DD HH-MM.xlsx
```

**Option B — use a project folder with relative paths (portable):**

1. Move the files into a repo folder (e.g., `./`).
2. Update `TextFSMTest.py` to reference `./devices.csv`, `./assetcommands.csv`, `./AssetCollection.textfsm`, and write `./assetcollection_<timestamp>.xlsx`.
3. Run:

```bash
python TextFSMTest.py
```

## Configuration

* **Inventory format:** `devices.csv` must include `host,username,password,port`.
* **Command list format:** `assetcommands.csv` requires a header `command` and one CLI per row (e.g., `xconfig`, `xstatus`).
* **Output separators:** script concatenates command outputs with `---`; the TextFSM template expects this.
* **Excel headers:** derived from variable names defined in `AssetCollection.textfsm` (e.g., `System_Name`, `Serial`, `Hardware_UDI`, etc.).

## Data Flow (High Level)

1. Load inventory and command list from CSVs.
2. For each device, open SSH with Netmiko.
3. Execute commands sequentially; capture + join outputs.
4. Parse joined output with the TextFSM template.
5. Write rows to an `.xlsx` file with headers.

## Testing

* **Template quick check:** Save a sample device output and run it through `AssetCollection.textfsm` to validate captures before hitting real devices.
* **Connectivity sanity check:** Try one device/one command first. Confirm SSH reachability and creds.
* **Evolving fields:** When adding variables to the template, verify new columns appear in the Excel.

## Project Structure Explained

* **`TextFSMTest.py`** — main runner; uses Netmiko + TextFSM; writes Excel via xlsxwriter.
* **`AssetCollection.textfsm`** — parsing rules; its `Value` definitions become result headers.
* **`devices.csv`** — hosts and credentials.
* **`assetcommands.csv`** — ordered commands to run.

## Notes & Tips

* Consider storing credentials securely (env vars, vault) rather than plaintext CSV.
* If prompts vary, `send_command_timing` is appropriate; if stable, you can switch to `send_command` with `expect_string`.
* For large fleets, throttle concurrent sessions and log per-device outputs for troubleshooting.

---

*This README was auto‑generated from the repository layout and inline docs.*
