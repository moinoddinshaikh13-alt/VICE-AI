"""Standalone startup recovery dialog for missing or invalid SQLCipher master keys.

This dialog intentionally does not construct the main VICE window: that window
loads chats and reminders during initialization, which requires a usable key.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .background_workers import FunctionWorker
from vice.action_feedback import safe_user_error
from vice.database_protection import recover_database_master_key


class DatabaseRecoveryDialog(QDialog):
    def __init__(self, parent=None, *, replace_invalid_key=False):
        super().__init__(parent)
        self.replace_invalid_key = bool(replace_invalid_key)
        self.setWindowTitle("Recover VICE database key")
        self.setModal(True)
        self.setMinimumWidth(520)
        self._worker = None
        self._pending_result = None
        self._pending_error = None

        layout = QVBoxLayout(self)
        heading = QLabel("VICE database recovery")
        heading.setStyleSheet("font-size: 18px; font-weight: 600;")
        layout.addWidget(heading)

        if self.replace_invalid_key:
            explanation_text = (
                "VICE detected that its existing protected Windows DPAPI key cannot unlock the "
                "encrypted database. Select the separate .vicekey recovery file created when "
                "database encryption was enabled. VICE will first prove that the recovery key "
                "opens the database and passes integrity validation. Only then may the invalid "
                "key be moved intact to a uniquely named quarantine file before the recovered "
                "key is installed. A key that still opens the database will never be replaced."
            )
        else:
            explanation_text = (
                "VICE detected an encrypted database whose protected Windows DPAPI key is missing. "
                "Select the separate .vicekey recovery file created when database encryption was "
                "enabled. VICE will verify the recovered key against the database before installing it. "
                "An existing key file is never overwritten."
            )
        explanation = QLabel(explanation_text)
        explanation.setWordWrap(True)
        layout.addWidget(explanation)

        path_row = QHBoxLayout()
        self.path_input = QLineEdit()
        self.path_input.setReadOnly(True)
        self.path_input.setPlaceholderText("Choose the separate .vicekey recovery file")
        self.browse_btn = QPushButton("Browse…")
        self.browse_btn.clicked.connect(self._browse)
        path_row.addWidget(self.path_input, 1)
        path_row.addWidget(self.browse_btn)
        layout.addLayout(path_row)

        self.passphrase_input = QLineEdit()
        self.passphrase_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.passphrase_input.setPlaceholderText("Recovery passphrase (minimum 12 characters)")
        layout.addWidget(self.passphrase_input)

        self.status_label = QLabel("No recovery operation has started.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        actions = QHBoxLayout()
        actions.addStretch()
        self.cancel_btn = QPushButton("Exit VICE")
        self.cancel_btn.clicked.connect(self.reject)
        self.recover_btn = QPushButton("Verify and recover key")
        self.recover_btn.setEnabled(False)
        self.recover_btn.clicked.connect(self._start_recovery)
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.recover_btn)
        layout.addLayout(actions)

        self.path_input.textChanged.connect(
            lambda value: self.recover_btn.setEnabled(bool(value.strip()) and self._worker is None)
        )
        self.passphrase_input.textChanged.connect(self._update_recover_enabled)

    def _update_recover_enabled(self, *_args):
        self.recover_btn.setEnabled(
            bool(self.path_input.text().strip())
            and len(self.passphrase_input.text()) >= 12
            and self._worker is None
        )

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select VICE master-key recovery file",
            "",
            "VICE master-key recovery (*.vicekey)",
        )
        if path:
            self.path_input.setText(path)

    def _start_recovery(self):
        if self._worker is not None:
            return
        path = self.path_input.text().strip()
        passphrase = self.passphrase_input.text()
        if not path or len(passphrase) < 12:
            QMessageBox.warning(
                self, "Recovery details required",
                "Select a .vicekey file and enter its passphrase (at least 12 characters).",
            )
            return

        self.browse_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.recover_btn.setEnabled(False)
        self.passphrase_input.clear()
        self.status_label.setText(
            "Verifying the recovery envelope and testing the key against the encrypted database…"
            if not self.replace_invalid_key else
            "Verifying the recovery envelope before preserving and replacing the invalid key…"
        )
        self._pending_result = None
        self._pending_error = None
        worker = FunctionWorker(
            "startup_database_key_recovery",
            lambda: recover_database_master_key(
                path, passphrase, replace_invalid_key=self.replace_invalid_key
            ),
            self,
        )
        self._worker = worker
        worker.completed.connect(self._on_recovery_completed)
        worker.failed.connect(self._on_recovery_failed)
        worker.finished.connect(self._on_worker_finished)
        worker.start()

    def _on_recovery_completed(self, _job_id: str, result):
        self._pending_result = result
        self.status_label.setText(
            "The recovered key passed SQLCipher integrity validation. Finalizing startup recovery…"
        )

    def _on_recovery_failed(self, _job_id: str, error: str):
        self._pending_error = error

    def _on_worker_finished(self):
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        if self._pending_result is not None:
            QMessageBox.information(
                self, "Database key recovered",
                "The recovery key was verified and installed using Windows DPAPI. "
                + (
                    "The invalid previous key was preserved in a separate quarantine file. "
                    if self._pending_result.get("quarantined_invalid_key_file") else ""
                )
                + "VICE can now load the encrypted database.",
            )
            self.accept()
            return
        self.browse_btn.setEnabled(True)
        self.cancel_btn.setEnabled(True)
        self.status_label.setText(
            "Recovery failed. The database and existing recovery files were preserved. "
            "Check the selected file and passphrase, then retry."
        )
        if self._pending_error:
            QMessageBox.critical(
                self, "Database recovery failed",
                safe_user_error(self._pending_error, fallback="The recovery key could not be verified."),
            )
        self._update_recover_enabled()

    def reject(self):
        if self._worker is not None:
            self.status_label.setText(
                "Key verification is still running. Wait for it to finish before exiting VICE."
            )
            return
        super().reject()

    def closeEvent(self, event):
        if self._worker is not None:
            self.status_label.setText(
                "Key verification is still running. Wait for it to finish before exiting VICE."
            )
            event.ignore()
            return
        event.accept()

