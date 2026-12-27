"""KDE welcome and control center for AllieOS."""

from __future__ import annotations

import argparse
from datetime import datetime
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .profiles import default_profile_dir, discover_profiles


def run_readonly(command: list[str], timeout: int = 8) -> str:
    """Run a fixed argv command and return useful output without a shell."""
    try:
        result = subprocess.run(
            command, check=False, capture_output=True, text=True, timeout=timeout
        )
        return (result.stdout or result.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)


def storage_summary() -> str:
    if not shutil.which("df"):
        return "Disk usage tool (df) is unavailable."
    return run_readonly(["df", "-h", "--", str(Path.home())]) or "No disk usage data."


def backup_user_settings(destination: Path | None = None) -> Path:
    """Archive only KDE appearance preferences, excluding private app settings."""
    import tarfile

    home = Path.home()
    dest = destination or home / "AllieOS-Recovery"
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / datetime.now().strftime("kde-appearance-%Y%m%d-%H%M%S-%f.tar.gz")
    candidates = [
        home / ".config" / "kdeglobals",
        home / ".config" / "plasmarc",
        home / ".config" / "kcminputrc",
    ]
    with (
        open(archive, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream,
        tarfile.open(fileobj=stream, mode="w:gz") as tar,
    ):
        for item in candidates:
            if item.is_file() and not item.is_symlink():
                tar.add(item, arcname=item.relative_to(home))
    return archive


def _qt_main(first_run: bool = False) -> int:
    try:
        from PySide6.QtCore import QProcess
        from PySide6.QtWidgets import (
            QApplication,
            QComboBox,
            QHBoxLayout,
            QLabel,
            QMainWindow,
            QMessageBox,
            QPushButton,
            QTabWidget,
            QTextEdit,
            QVBoxLayout,
            QWidget,
            QFileDialog,
        )
    except ImportError:
        print("AllieOS Control Center requires PySide6.", file=sys.stderr)
        return 2

    profiles = discover_profiles(default_profile_dir())

    class Window(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("AllieOS Welcome and Control Center")
            self.resize(860, 620)
            self.setStyleSheet("""
              QTabWidget::pane {border: 0}
              QTabBar::tab {padding: 12px 16px}
              QTabBar::tab:selected {border-bottom: 3px solid #ba5267}
              QPushButton, QComboBox {padding: 7px 12px}
              QTextEdit {padding: 12px; border-radius: 6px}
            """)
            tabs = QTabWidget()
            self.setCentralWidget(tabs)
            welcome = QWidget()
            layout = QVBoxLayout(welcome)
            layout.setContentsMargins(20, 16, 20, 16)
            layout.setSpacing(12)
            heading = QLabel(
                "<span style='font-size:21pt'><b>Welcome to AllieOS</b></span>"
                "<br>Rainbow Dress &nbsp; / &nbsp; 0.1.0"
            )
            heading.setStyleSheet(
                "background:#5b1f2d;color:white;padding:20px;border-radius:8px;"
            )
            layout.addWidget(heading)
            layout.addWidget(
                QLabel("Choose a profile to review its software before installation.")
            )
            if Path("/usr/local/bin/allie-pathology-launch").exists():
                open_cases = QPushButton("Open pathology worklist")
                open_cases.clicked.connect(
                    lambda: QProcess.startDetached(
                        "/usr/local/bin/allie-pathology-launch", []
                    )
                )
                layout.addWidget(open_cases)
            self.profile = QComboBox()
            for pid, p in profiles.items():
                self.profile.addItem(p.name, pid)
            layout.addWidget(self.profile)
            self.preview = QTextEdit()
            self.preview.setReadOnly(True)
            layout.addWidget(self.preview)
            row = QHBoxLayout()
            row.addStretch()
            apply_btn = QPushButton("Apply profile…")
            apply_btn.setStyleSheet(
                "background:#5b1f2d;color:white;padding:10px 24px;border-radius:5px;"
            )
            row.addWidget(apply_btn)
            layout.addLayout(row)
            apply_btn.clicked.connect(self.apply_profile)
            self.profile.currentIndexChanged.connect(self.show_profile)
            self.show_profile()
            tabs.addTab(welcome, "Welcome and profiles")

            services = QWidget()
            sv = QVBoxLayout(services)
            sv.addWidget(
                QLabel(
                    "Service status (read only). Service changes need administrator authorization."
                )
            )
            self.service_text = QTextEdit()
            self.service_text.setReadOnly(True)
            sv.addWidget(self.service_text)
            refresh = QPushButton("Refresh service status")
            refresh.clicked.connect(self.refresh_services)
            sv.addWidget(refresh)
            tabs.addTab(services, "Services")

            diag = QWidget()
            dv = QVBoxLayout(diag)
            self.diag_text = QTextEdit()
            self.diag_text.setReadOnly(True)
            dv.addWidget(self.diag_text)
            run_diag = QPushButton("Run diagnostics")
            run_diag.clicked.connect(self.diagnostics)
            dv.addWidget(run_diag)
            updates = QPushButton("Open Discover for updates")
            updates.clicked.connect(
                lambda: QProcess.startDetached(
                    "/usr/bin/plasma-discover", ["--mode", "Update"]
                )
            )
            updates.setEnabled(Path("/usr/bin/plasma-discover").is_file())
            dv.addWidget(updates)
            tabs.addTab(diag, "Diagnostics and updates")

            recovery = QWidget()
            rv = QVBoxLayout(recovery)
            self.storage = QTextEdit()
            self.storage.setReadOnly(True)
            rv.addWidget(self.storage)
            refresh_storage = QPushButton("Refresh storage")
            refresh_storage.clicked.connect(self.refresh_storage)
            backup = QPushButton("Back up user settings")
            backup.clicked.connect(self.backup)
            pathology_backup = QPushButton("Back up pathology database…")
            pathology_backup.clicked.connect(self.pathology_backup)
            rv.addWidget(refresh_storage)
            rv.addWidget(backup)
            rv.addWidget(pathology_backup)
            tabs.addTab(recovery, "Storage and recovery")
            self.refresh_services()
            self.diagnostics()
            self.refresh_storage()

        def show_profile(self):
            p = profiles[self.profile.currentData()]
            self.preview.setPlainText(
                f"{p.name}\n\n{p.description}\n\nPackages ({len(p.packages)}):\n"
                + "\n".join(f"• {x}" for x in p.packages)
                + (
                    "\n\nComponents:\n" + "\n".join(p.components)
                    if p.components
                    else ""
                )
            )

        def apply_profile(self):
            pid = self.profile.currentData()
            answer = QMessageBox.question(
                self,
                "Apply profile",
                f"Install the packages and components for {profiles[pid].name}? This requires administrator authorization.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.launch(
                ["/usr/bin/pkexec", "/usr/local/bin/alliectl", "apply", pid, "--yes"],
                "Profile application",
            )

        def refresh_services(self):
            workflow = run_readonly(
                ["systemctl", "--user", "is-active", "allie-pathology.service"]
            )
            archive = run_readonly(["systemctl", "is-active", "allie-orthanc.service"])
            self.service_text.setPlainText(
                f"Pathology workflow   {workflow}\nOrthanc archive   {archive}"
            )

        def diagnostics(self):
            bits = [
                "AllieOS release: " + run_readonly(["alliectl", "--version"]),
                "\nProfile status:\n" + run_readonly(["alliectl", "status"]),
                "\nSystem:\n" + run_readonly(["uname", "-a"]),
                "\nUpdate check:\nUpdates are managed by Ubuntu Discover or `sudo apt update`. No changes were made.",
            ]
            self.diag_text.setPlainText("\n".join(bits))

        def refresh_storage(self):
            self.storage.setPlainText(storage_summary())

        def backup(self):
            try:
                result = backup_user_settings()
                QMessageBox.information(self, "Recovery backup", f"Saved {result}")
            except OSError as exc:
                QMessageBox.warning(self, "Recovery backup", str(exc))

        def pathology_backup(self):
            default = str(Path.home() / "AllieOS-Recovery" / "pathology-backup.db")
            filename, _ = QFileDialog.getSaveFileName(
                self, "Save pathology database backup", default, "Database files (*.db)"
            )
            if not filename:
                return
            self.launch(
                ["/usr/local/bin/allie-recovery", "backup", filename],
                "Pathology backup",
            )

        def launch(self, command, title):
            if (
                hasattr(self, "active_process")
                and self.active_process.state() != QProcess.ProcessState.NotRunning
            ):
                QMessageBox.information(
                    self, title, "Another AllieOS operation is still running."
                )
                return
            process = QProcess(self)
            self.active_process = process
            process.finished.connect(
                lambda code, _status: self.operation_finished(process, code, title)
            )
            process.errorOccurred.connect(
                lambda _error: self.operation_finished(process, 127, title)
            )
            process.start(command[0], command[1:])

        def operation_finished(self, process, code, title):
            output = (
                bytes(process.readAllStandardOutput()).decode(errors="replace").strip()
            )
            errors = (
                bytes(process.readAllStandardError()).decode(errors="replace").strip()
            )
            message = (
                "Finished successfully."
                if code == 0
                else f"Operation failed (exit {code})."
            )
            message += "\n" + (output if code == 0 else errors or output)[-1200:]
            box = QMessageBox.information if code == 0 else QMessageBox.warning
            box(self, title, message)

    marker = (
        Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
        / "allieos"
        / "welcome-shown"
    )
    if first_run and marker.exists():
        return 0
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    if first_run:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch(exist_ok=True)
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="allieos-welcome")
    parser.add_argument("--first-run", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    return _qt_main(args.first_run)


if __name__ == "__main__":
    raise SystemExit(main())
