from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from .inventory import InventoryError, load_devices, parse_commands, single_device
from .models import Device, DeviceResult, RunConfig
from .profiles import profile_by_label
from .runner import CommandRunner, export_summary
from .structured import export_collection


class ActionMixin:
    """Event handlers mixed into the window layout."""

    def _toggle_mode(self) -> None:
        single = self.target_mode.get() == "single"
        self.host_entry.configure(state="normal" if single else "disabled")
        self.port_entry.configure(state="normal" if single else "disabled")
        self.csv_entry.configure(state="disabled" if single else "normal")
        self.browse_button.configure(state="disabled" if single else "normal")

    def _toggle_password(self) -> None:
        self.password_entry.configure(show="" if self.show_password.get() else "●")

    def _browse_inventory(self) -> None:
        path = filedialog.askopenfilename(
            title="Select device inventory",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if path:
            self.inventory_path.set(path)

    def _apply_preset(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        profile = profile_by_label(self.preset.get())
        if profile.id == "adhoc":
            self.status.set(profile.description)
            return
        existing = self.commands.get("1.0", "end").strip()
        desired = "\n".join(profile.commands)
        if existing and existing != desired and not messagebox.askyesno(
            "Load profile commands?",
            "Replace the current command list with this collection profile?",
        ):
            self.preset.set("Ad hoc commands")
            return
        self.commands.delete("1.0", "end")
        self.commands.insert("1.0", desired)
        self.status.set(profile.description)

    def _collect(self) -> tuple[list[Device], RunConfig]:
        password = self.password.get()
        if not password:
            raise InventoryError("Password is required for this run.")

        username = self.username.get().strip()
        device_type = self.device_type.get().strip()
        batch_mode = self.target_mode.get() != "single"
        if not batch_mode:
            devices = [single_device(self.host.get(), username, self.port.get(), device_type)]
        else:
            devices = load_devices(
                self.inventory_path.get(),
                default_username=username,
                default_port=22,
                default_device_type=device_type,
            )
        commands = parse_commands(self.commands.get("1.0", "end"))

        workers = int(self.workers.get())
        timeout = int(self.timeout.get())
        if not 1 <= workers <= 20:
            raise InventoryError("Parallel devices must be between 1 and 20.")
        if not 5 <= timeout <= 300:
            raise InventoryError("Timeout must be between 5 and 300 seconds.")
        return devices, RunConfig(
            password=password,
            commands=commands,
            workers=workers,
            timeout=timeout,
            strict_host_keys=self.strict_keys.get(),
            output_dir=Path.cwd() / "output",
        )

    def _start(self) -> None:
        try:
            devices, config = self._collect()
        except (InventoryError, ValueError) as exc:
            messagebox.showerror("Check run details", str(exc))
            return

        profile = profile_by_label(self.preset.get())
        formats = ["JSON", "Excel batch execution report", "raw transcript"]
        preview_lines = []
        for command in config.commands:
            lines = command.splitlines()
            if len(lines) == 1:
                preview_lines.append(f"  • {command}")
            else:
                preview_lines.append(
                    f"  • {lines[0]} [multiline block: {len(lines)} lines, "
                    f"{len(command)} characters]"
                )
        preview = "\n".join(preview_lines)
        strict_note = (
            "Host-key verification is ON."
            if config.strict_host_keys
            else "Host-key verification is OFF."
        )
        if not messagebox.askyesno(
            "Confirm SSH run",
            f"Profile: {profile.label}\n"
            f"Outputs: {', '.join(formats)}\n\n"
            f"Run {len(config.commands)} command(s) on {len(devices)} device(s)?\n\n"
            f"{preview}\n\n{strict_note}",
        ):
            return

        self.password.set("")
        self.show_password.set(False)
        self._toggle_password()
        self._results.clear()
        self._result_by_id.clear()
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self._expected = len(devices)
        self._complete = 0
        self.progress.configure(maximum=self._expected, value=0)
        self.run_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.export_button.configure(state="disabled")
        self.status.set(f"Running 0 of {self._expected}…")
        self._runner = CommandRunner()
        def work() -> None:
            payload: dict[str, object] = {"paths": (), "error": ""}
            try:
                results = self._runner.run(
                    devices,
                    config,
                    lambda result: self._events.put(("result", result)),
                )
                exported = export_collection(
                    profile,
                    results,
                    config.output_dir,
                )
                payload["paths"] = exported.paths
            except Exception as exc:
                payload["error"] = f"{type(exc).__name__}: {exc}"
            finally:
                config.password = ""
                self._events.put(("done", payload))

        threading.Thread(target=work, name="ssh-run", daemon=True).start()

    def _stop(self) -> None:
        if self._runner:
            self._runner.cancel()
            self.status.set("Stopping after active SSH operations finish…")
            self.stop_button.configure(state="disabled")

    def _drain_events(self) -> None:
        try:
            while True:
                event, payload = self._events.get_nowait()
                if event == "result":
                    self._add_result(payload)
                elif event == "done":
                    self._finish(payload)
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def _add_result(self, result: DeviceResult) -> None:
        self._results.append(result)
        self._complete += 1
        detail = result.error or "Completed"
        item = self.results_tree.insert(
            "",
            "end",
            values=(
                f"{result.device.label} ({result.device.host})",
                result.status,
                f"{result.elapsed_seconds:.1f}s",
                detail,
            ),
        )
        self._result_by_id[item] = result
        self.progress.configure(value=self._complete)
        self.status.set(f"Running {self._complete} of {self._expected}…")

    def _finish(self, payload: object) -> None:
        completed = sum(result.status == "Completed" for result in self._results)
        failed = sum(result.status == "Failed" for result in self._results)
        cancelled = sum(result.status == "Cancelled" for result in self._results)
        suffix = f", {cancelled} cancelled" if cancelled else ""
        export_error = payload.get("error", "") if isinstance(payload, dict) else ""
        paths = payload.get("paths", ()) if isinstance(payload, dict) else ()
        export_note = f" — {len(paths)} collection file(s) saved" if paths else ""
        self.status.set(
            f"Finished — {completed} completed, {failed} failed{suffix}{export_note}"
        )
        self.run_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.export_button.configure(state="normal" if self._results else "disabled")
        self._runner = None
        if export_error:
            messagebox.showwarning(
                "Collection export issue",
                f"SSH execution finished, but structured export failed:\n\n{export_error}",
            )

    def _show_result(self, _event: tk.Event[tk.Misc]) -> None:
        selected = self.results_tree.selection()
        if not selected:
            return
        result = self._result_by_id.get(selected[0])
        if not result:
            return
        window = tk.Toplevel(self)
        window.title(f"Output — {result.device.label}")
        window.geometry("900x620")
        text = tk.Text(
            window,
            wrap="none",
            font=("Cascadia Mono", 10),
            padx=10,
            pady=10,
        )
        text.pack(fill="both", expand=True)
        text.insert("1.0", result.output or result.error or "No output was returned.")
        text.configure(state="disabled")

    def _export(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Export run summary",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"),),
            initialfile="ssh_run_summary.csv",
        )
        if path:
            export_summary(path, self._results)
            messagebox.showinfo("Summary exported", f"Saved to:\n{path}")

