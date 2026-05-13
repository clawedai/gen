"""WarRoomView — embeds the war-room Next.js app via QWebEngineView."""
from __future__ import annotations
import os
import subprocess

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QFont

import logging as _log
_log.basicConfig(filename="D:/PEAK/_wr_debug.log", level=_log.DEBUG,
                 format="[%(process)d] %(message)s")

WAR_ROOM_DIR = "D:/PEAK/war-room"
PORT = 3000
STARTUP_URL = f"http://localhost:{PORT}"


class WarRoomView(QWidget):
    """Full war-room Next.js app embedded via QWebEngineView."""

    def __init__(self, db=None):
        super().__init__()
        self._proc: subprocess.Popen | None = None
        self._web = None
        self._setup_ui()
        QTimer.singleShot(200, self._start_server)

    def _setup_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self._status = QLabel("Starting war-room...")
        self._status.setFont(QFont("Segoe UI", 14))
        self._status.setStyleSheet("color: #a855f7; background: #0a0a0f;")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._status)

        self._retry_btn = QPushButton("Retry")
        self._retry_btn.setFixedHeight(0)
        self._retry_btn.clicked.connect(self._start_server)
        self._retry_btn.setVisible(False)
        lay.addWidget(self._retry_btn)

    def _start_server(self):
        _log.debug("_start_server called")
        self._retry_btn.setVisible(False)
        self._status.setText("Starting war-room server...")
        self._status.setVisible(True)

        if self._proc:
            self._proc.terminate()
            self._proc = None

        env = os.environ.copy()
        env["NEXT_PUBLIC_SUPABASE_URL"] = \
            "https://xdhnbivgzzjtfmidgwlt.supabase.co"
        env["NEXT_PUBLIC_SUPABASE_ANON_KEY"] = \
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InhkaG5iaXZnenpqdGZtaWRnd2x0Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzU0NTU1NDEsImV4cCI6MjA5MTAzMTU0MX0.p7ACurWd_sGKEJD7OIUDPWDqvJ4hcs55tej_D7Trj-w"
        # Desktop build flag — middleware skips auth when this is set
        env["NEXT_PUBLIC_DESKTOP_BUILD"] = "1"

        self._proc = subprocess.Popen(
            ["node", "node_modules/next/dist/bin/next", "start", "-p", str(PORT)],
            cwd=WAR_ROOM_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        QTimer.singleShot(2000, self._poll_server_ready)

    def _poll_server_ready(self, attempt: int = 0):
        import urllib.request
        max_attempts = 15
        if attempt >= max_attempts:
            self._status.setText("Could not connect. Click Retry after a few seconds.")
            self._status.setVisible(True)
            self._retry_btn.setFixedHeight(36)
            self._retry_btn.setVisible(True)
            return

        try:
            req = urllib.request.Request(
                f"http://localhost:{PORT}/icp-reports",
                method="HEAD"
            )
            urllib.request.urlopen(req, timeout=2)
            _log.debug("server ready! calling _load_view")
        except Exception as e:
            _log.debug(f"_poll_server_ready attempt={attempt} error: {type(e).__name__} {e}")
            delay_ms = min(3000, 1000 + attempt * 200)
            QTimer.singleShot(delay_ms, lambda: self._poll_server_ready(attempt + 1))
            return

        self._load_view()

    def _load_view(self):
        from PySide6.QtWebEngineWidgets import QWebEngineView
        from PySide6.QtWebEngineCore import QWebEngineSettings

        if self._web:
            self._web.deleteLater()

        self._web = QWebEngineView()

        def _on_load_finished(ok: bool):
            _log.debug(f"loadFinished ok={ok} url={self._web.page().url().toString()}")
            if not ok:
                self._status.setText(
                    f"Failed: {self._web.page().url().toString()}")
                self._status.setVisible(True)
                self._retry_btn.setFixedHeight(36)
                self._retry_btn.setVisible(True)
                return
            # Only navigate if not already on /icp-reports
            current = self._web.page().url().toString()
            if "/icp-reports" not in current:
                _log.debug(f"navigating to /icp-reports from {current}")
                self._web.setUrl(QUrl(f"http://localhost:{PORT}/icp-reports"))

        settings = self._web.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)

        lay = self.layout()
        for i in range(lay.count()):
            w = lay.itemAt(i).widget()
            if w and w is not self._retry_btn:
                w.deleteLater()
        lay.addWidget(self._web)

        self._web.loadFinished.connect(_on_load_finished)
        self._web.page().setUrl(QUrl(STARTUP_URL))

    def cleanup(self):
        if self._proc:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=3)
            except Exception:
                self._proc.kill()
            self._proc = None
