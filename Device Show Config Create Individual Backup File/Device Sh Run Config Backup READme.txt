# Poly Endpoint Profile Backup

> A Netmiko-based utility for backing up configuration profiles from Poly devices over SSH.

## Repository Overview

```
<root>/
├─ poly_profile.py           # main script; connects to each device and runs backup/export commands
├─ poly_profilebackup.csv    # list of CLI commands to perform profile backup (column: command)
├─ Poly_Profile_Script.bat   # Windows launcher for quick execution
└─ README.md                 # this document
```

## Purpose

This script automates the **profile backup process** for Poly endpoints by connecting to a list of devices, executing a defined set of export commands, and writing each device's captured configuration to timestamped `.profile` files.

## How It Works

1. **Read input CSVs**:

   * `devices.csv` — network inventory with `host`, `username`, `password`, `port`.
   * `poly_profilebackup.csv` — commands to run on each device.
2. **Open SSH connections** via Netmiko with parameters:

   * `device_type='generic_termserver'`
   * `fast_cli=False`
   * `expect_string=r'^\s*$'` to handle blank prompts.
3. **Execute commands sequentially** with `send_command_timing()`.
4. **Filter output** to exclude unneeded lines (e.g., `Executed on`, `Output:`) once `-> exportprofile started` is detected.
5. **Write logs** per device under `C:/EndpointBackups/` in files named like:

   ```
   <hostname>_backup_YYYYMMDD_HHMMSS.profile
   ```

## Example Run

```
python poly_profile.py
```

Expected output in console:

```
Connected to 10.10.10.5
Executed on 10.10.10.5: xCommand Backup Profile
Output: -> exportprofile started
Disconnected from 10.10.10.5
```

Generated file:

```
C:\EndpointBackups\10.10.10.5_backup_20251204_093015.profile
```

## CSV Formats

**devices.csv**

```
host,username,password,port
10.10.10.5,admin,password,22
10.10.10.6,admin,password,22
```

**poly_profilebackup.csv**

```
command
xCommand ExportProfile
```

## Batch Launcher

On Windows, double‑click or call:

```
Poly_Profile_Script.bat
```

which runs `python poly_profile.py` with the correct environment.

## Notes & Tips

* **Output filtering** removes repetitive metadata lines for cleaner backups.
* **Error handling:** connection or command failures are printed but the script continues with the next device.
* **Path customization:** change `C:/EndpointBackups` in the script to your preferred directory.
* **Prompt sensitivity:** for stable prompts, you can switch to `send_command()` with an explicit `expect_string`.
* **Security:** credentials in `devices.csv` should be protected—consider using environment variables or secrets management.

---

*This README was generated from analysis of the uploaded `poly_profile.py`, CSV, and BAT files.*
