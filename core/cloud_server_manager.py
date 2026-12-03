"""
Sortify v3.0.0 - Cloud Server Process Manager & Async Launcher
Manages the lifecycle of the local Sortify Cloud Web Server (web/server.py).
Provides lazy subprocess startup on demand, duplicate instance prevention,
non-blocking readiness polling with PySide6 QThread, port conflict detection,
and graceful process cleanup on desktop application exit.
"""

import os
import sys
import time
import socket
import logging
import threading
import subprocess
import webbrowser
from enum import Enum
from pathlib import Path
from typing import Optional, Tuple

import requests
from PySide6.QtCore import QThread, Signal

from config import (
    BASE_DIR, LOGS_DIR, CLOUD_LOG_PATH,
    CLOUD_SERVER_HOST, CLOUD_SERVER_PORT, CLOUD_PORTAL_URL
)
from core.utils import logger


class CloudServerState(Enum):
    """Enumeration of server lifecycle states."""
    NOT_RUNNING = "NOT_RUNNING"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    FAILED = "FAILED"
    STOPPING = "STOPPING"


class CloudServerManager:
    """Singleton manager controlling the background web/server.py process."""

    _instance = None
    _instance_lock = threading.Lock()

    def __init__(self):
        self._state = CloudServerState.NOT_RUNNING
        self._process: Optional[subprocess.Popen] = None
        self._started_by_us = False
        self._host = CLOUD_SERVER_HOST
        self._port = CLOUD_SERVER_PORT
        self._lock = threading.Lock()
        self._log_file = None

    @classmethod
    def get_instance(cls) -> "CloudServerManager":
        """Returns the thread-safe singleton instance."""
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @property
    def state(self) -> CloudServerState:
        with self._lock:
            return self._state

    @property
    def host(self) -> str:
        return self._host

    @property
    def port(self) -> int:
        return self._port

    def get_server_url(self) -> str:
        """Returns the full HTTP URL for the active cloud web server."""
        return f"http://{self._host}:{self._port}"

    # --------------------------------------------------------------------------
    # Port & Health Utilities
    # --------------------------------------------------------------------------

    @staticmethod
    def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
        """Checks if a TCP port is currently occupied / bound by another process."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return False
            except OSError:
                return True

    @staticmethod
    def find_available_port(start_port: int = 5000, host: str = "127.0.0.1", max_attempts: int = 50) -> int:
        """Finds the next available open TCP port."""
        port = start_port
        for _ in range(max_attempts):
            if not CloudServerManager.is_port_in_use(port, host):
                return port
            port += 1
        return start_port

    def check_health(self, host: Optional[str] = None, port: Optional[int] = None, timeout: float = 0.8) -> bool:
        """Pings the /api/health endpoint to verify Sortify Cloud readiness."""
        h = host or self._host
        p = port or self._port
        url = f"http://{h}:{p}/api/health"
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                return data.get("app") == "Sortify Cloud" or "status" in data
            return False
        except Exception:
            # Fallback to /api/config
            try:
                cfg_url = f"http://{h}:{p}/api/config"
                cfg_resp = requests.get(cfg_url, timeout=timeout)
                return cfg_resp.status_code == 200
            except Exception:
                return False

    def is_running(self) -> bool:
        """Returns True if the cloud server is actively responding."""
        if self.check_health():
            with self._lock:
                self._state = CloudServerState.RUNNING
            return True
        return False

    # --------------------------------------------------------------------------
    # Subprocess Lifecycle: Start & Stop
    # --------------------------------------------------------------------------

    def start(self, desired_port: Optional[int] = None) -> Tuple[bool, str]:
        """
        Starts web/server.py as a background child process if not already running.
        Prevents duplicate processes and automatically handles port conflicts.
        """
        with self._lock:
            target_port = desired_port or self._port

            # 1. Check if already running on the target host:port
            if self.check_health(self._host, target_port):
                self._port = target_port
                self._state = CloudServerState.RUNNING
                logger.info(f"Sortify Cloud server is already active at {self.get_server_url()}")
                return True, "Server already running"

            # 2. Check if currently starting
            if self._state == CloudServerState.STARTING and self._process and self._process.poll() is None:
                return True, "Server already starting"

            self._state = CloudServerState.STARTING

            # 3. Resolve host and port conflicts
            if self.is_port_in_use(target_port, self._host):
                if self.check_health(self._host, target_port):
                    self._port = target_port
                    self._state = CloudServerState.RUNNING
                    return True, "Reused existing Sortify server"
                else:
                    open_port = self.find_available_port(target_port + 1, self._host)
                    logger.warning(f"Port {target_port} occupied by another app. Switching to open port {open_port}.")
                    target_port = open_port

            self._port = target_port

            # 4. Resolve absolute paths
            server_script = BASE_DIR / "web" / "server.py"
            if not server_script.exists():
                self._state = CloudServerState.FAILED
                err = f"Web server entry script not found: {server_script}"
                logger.error(err)
                return False, err

            # 5. Prepare log redirection
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            try:
                self._log_file = open(CLOUD_LOG_PATH, "a", encoding="utf-8", buffering=1)
                self._log_file.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Starting Sortify Cloud server on port {self._port}...\n")
            except Exception as e:
                logger.warning(f"Could not open cloud server log file: {e}")
                self._log_file = subprocess.DEVNULL

            # 6. Windows-specific flags (no popup terminal window)
            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW

            # 7. Launch subprocess with sys.executable
            cmd = [
                sys.executable,
                str(server_script),
                "--host", self._host,
                "--port", str(self._port)
            ]

            try:
                logger.info(f"Spawning cloud server: {' '.join(cmd)}")
                self._process = subprocess.Popen(
                    cmd,
                    cwd=str(BASE_DIR),
                    stdout=self._log_file,
                    stderr=self._log_file,
                    creationflags=creationflags
                )
                self._started_by_us = True
                logger.info(f"Cloud server subprocess started (PID: {self._process.pid})")
                return True, "Process started"

            except Exception as e:
                self._state = CloudServerState.FAILED
                err_msg = f"Failed to spawn cloud server subprocess: {e}"
                logger.error(err_msg)
                return False, err_msg

    def wait_until_ready(self, timeout: float = 12.0, poll_interval: float = 0.25) -> Tuple[bool, str]:
        """
        Polls server health until ready or timeout expires.
        Ensures process hasn't crashed during initialization.
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            # Check if subprocess exited unexpectedly
            with self._lock:
                if self._process and self._process.poll() is not None:
                    exit_code = self._process.poll()
                    self._state = CloudServerState.FAILED
                    err = f"Cloud server exited prematurely with code {exit_code}. Check logs at: {CLOUD_LOG_PATH}"
                    logger.error(err)
                    return False, err

            if self.check_health():
                with self._lock:
                    self._state = CloudServerState.RUNNING
                logger.info(f"Sortify Cloud server ready at {self.get_server_url()} (took {time.time() - start_time:.2f}s)")
                return True, "Server ready"

            time.sleep(poll_interval)

        with self._lock:
            self._state = CloudServerState.FAILED
        err_timeout = f"Timed out after {timeout}s waiting for Sortify Cloud at {self.get_server_url()}"
        logger.error(err_timeout)
        return False, err_timeout

    def open_browser(self):
        """Opens default web browser to the cloud server URL."""
        url = self.get_server_url()
        logger.info(f"Opening browser for Sortify Cloud: {url}")
        try:
            webbrowser.open(url)
        except Exception as e:
            logger.error(f"Error opening browser: {e}")

    def stop(self):
        """Gracefully terminates the child server process on application shutdown."""
        with self._lock:
            if not self._started_by_us or not self._process:
                return

            self._state = CloudServerState.STOPPING
            logger.info(f"Stopping managed Sortify Cloud server (PID: {self._process.pid})...")

            try:
                # 1. Attempt graceful termination
                self._process.terminate()
                try:
                    self._process.wait(timeout=2.5)
                    logger.info("Sortify Cloud server terminated gracefully.")
                except subprocess.TimeoutExpired:
                    # 2. Force kill if not exited
                    logger.warning("Cloud server did not exit in time; forcing kill...")
                    self._process.kill()
                    self._process.wait(timeout=1.0)
            except Exception as e:
                logger.warning(f"Error terminating cloud server process: {e}")

            finally:
                if self._log_file and self._log_file not in (subprocess.DEVNULL, None):
                    try:
                        self._log_file.close()
                    except Exception:
                        pass
                self._process = None
                self._started_by_us = False
                self._state = CloudServerState.NOT_RUNNING


# ==============================================================================
# PySide6 Async Launcher Worker (Non-Blocking GUI)
# ==============================================================================

class CloudServerLauncherWorker(QThread):
    """
    Background worker that starts the cloud server, waits for readiness,
    and opens the default browser without freezing the desktop GUI.
    """
    status_changed = Signal(str, str)     # (state_name, human_message)
    server_ready = Signal(str)            # (server_url)
    startup_failed = Signal(str)          # (error_message)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = CloudServerManager.get_instance()

    def run(self):
        self.status_changed.emit("STARTING", "Checking Sortify Cloud server status...")

        # 1. If already running, launch immediately
        if self.manager.is_running():
            url = self.manager.get_server_url()
            self.status_changed.emit("RUNNING", f"Sortify Cloud is running at {url}")
            self.manager.open_browser()
            self.server_ready.emit(url)
            return

        # 2. Start subprocess
        self.status_changed.emit("STARTING", "Starting local cloud web server in background...")
        ok, msg = self.manager.start()
        if not ok:
            self.status_changed.emit("FAILED", f"Startup failed: {msg}")
            self.startup_failed.emit(msg)
            return

        # 3. Wait for readiness
        self.status_changed.emit("STARTING", "Waiting for server to become ready...")
        ready, r_msg = self.manager.wait_until_ready(timeout=12.0)
        if ready:
            url = self.manager.get_server_url()
            self.status_changed.emit("RUNNING", f"Server ready! Opening default browser...")
            self.manager.open_browser()
            self.server_ready.emit(url)
        else:
            self.status_changed.emit("FAILED", f"Server readiness error: {r_msg}")
            self.startup_failed.emit(r_msg)
