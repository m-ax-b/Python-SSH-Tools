# Production deployment for C:\BulkSSH

This package is prepared for a production virtual environment whose root is exactly `C:\BulkSSH` and which therefore provides:

- `C:\BulkSSH\Scripts\python.exe`
- `C:\BulkSSH\Scripts\pythonw.exe`

## Deploy

1. Copy the complete `ssh-command-center` directory into `C:\BulkSSH\`.
2. The resulting launcher should be `C:\BulkSSH\ssh-command-center\launch-production.bat`.
3. Double-click `launch-production.bat`.

The launcher checks for Netmiko, XlsxWriter, and Tkinter, points `PYTHONPATH` at the copied `src` directory for this process, verifies that the application can be imported, and starts the GUI with `pythonw.exe`.

The launcher never invokes pip, build isolation, or the network and does not alter the production environment. If a dependency is missing, it stops and prints the exact corrective command rather than modifying the environment automatically.

Application output is written under `C:\BulkSSH\ssh-command-center\output\`. The folder is created automatically.

## Updating

To deploy a later version, close the application and replace the `ssh-command-center` directory with the new production bundle. No registration or installation step is required.

