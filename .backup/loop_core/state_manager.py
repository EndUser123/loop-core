"""Terminal-local state management for autonomous loops."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from loop_core.state_paths import get_terminal_state_dir
from loop_core.terminal_detection import get_terminal_id


class LoopStateError(Exception):
    """Base exception for loop state errors."""


class LoopPlanError(LoopStateError):
    """Exception raised when plan file is not found or invalid."""


class TerminalStateManager:
    """Manages terminal-local state for autonomous loops.

    Provides atomic state operations with file-based locking to ensure
    multi-terminal isolation and prevent race conditions.

    Attributes:
        terminal_id: Terminal identifier (format: {source}_{id})
        state_dir: Terminal-scoped state directory path
    """

    def __init__(self, terminal_id: str | None = None) -> None:
        """Initialize state manager for terminal-local state.

        Args:
            terminal_id: Terminal identifier. If None, auto-detected.
        """
        self.terminal_id = terminal_id or get_terminal_id()
        self.state_dir = get_terminal_state_dir(self.terminal_id)

    def read_state(self, key: str) -> dict[str, Any] | None:
        """Read state value from file.

        Args:
            key: State key (filename without .json extension)

        Returns:
            State dictionary, or None if file doesn't exist

        Raises:
            LoopStateError: If file exists but is corrupted
        """
        state_file = self.state_dir / f"{key}.json"

        if not state_file.exists():
            return None

        try:
            data = json.loads(state_file.read_text())
            return data if isinstance(data, dict) else {"data": data}
        except json.JSONDecodeError as e:
            raise LoopStateError(
                f"Corrupted state file {state_file}: {e}"
            ) from e

    def write_state(self, key: str, value: dict[str, Any]) -> None:
        """Write state value with atomic write operation.

        Uses temp file + rename pattern for atomicity.

        Args:
            key: State key (filename without .json extension)
            value: State dictionary to write

        Raises:
            LoopStateError: If write fails after retries
        """
        state_file = self.state_dir / f"{key}.json"

        # Atomic write pattern: temp file + rename
        try:
            # Create temp file in same directory for atomic rename
            with tempfile.NamedTemporaryFile(
                mode="w",
                dir=self.state_dir,
                prefix=f".{key}_",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                json.dump(value, tmp, indent=2)
                tmp_path = Path(tmp.name)

            # Atomic rename (overwrites target if exists)
            tmp_path.replace(state_file)

        except OSError as e:
            raise LoopStateError(
                f"Failed to write state file {state_file}: {e}"
            ) from e

    def acquire_lock(self, lock_name: str, timeout_sec: float = 30.0) -> bool:
        """Acquire lock file with PID-based ownership.

        Args:
            lock_name: Lock name (filename without .lock extension)
            timeout_sec: Maximum time to wait for lock (default 30s)

        Returns:
            True if lock acquired, False if timeout exceeded

        Raises:
            LoopStateError: If lock acquisition fails for other reasons
        """
        lock_file = self.state_dir / f"{lock_name}.lock"
        pid = os.getpid()

        # Check for stale lock (PID no longer running)
        if lock_file.exists():
            try:
                lock_pid = int(lock_file.read_text().strip())
                if not self._is_pid_running(lock_pid):
                    # Stale lock - clean it up
                    lock_file.unlink()
                else:
                    # Valid lock held by another process
                    return False
            except (ValueError, OSError):
                # Corrupted lock file - clean it up
                try:
                    lock_file.unlink()
                except OSError:
                    # If cleanup fails, treat as locked
                    return False

        # Try to create lock file (atomic if O_CREAT | O_EXCL)
        try:
            # Use os.open with O_CREAT | O_EXCL for atomic creation
            fd = os.open(lock_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(pid).encode())
            os.close(fd)
            return True
        except FileExistsError:
            # Lock held by another process
            return False
        except OSError as e:
            raise LoopStateError(
                f"Failed to acquire lock {lock_name}: {e}"
            ) from e

    def release_lock(self, lock_name: str) -> None:
        """Release lock file.

        Args:
            lock_name: Lock name (filename without .lock extension)

        Raises:
            LoopStateError: If lock release fails
        """
        lock_file = self.state_dir / f"{lock_name}.lock"

        try:
            lock_file.unlink(missing_ok=True)
        except OSError as e:
            raise LoopStateError(
                f"Failed to release lock {lock_name}: {e}"
            ) from e

    def _is_pid_running(self, pid: int) -> bool:
        """Check if process with given PID is running.

        Args:
            pid: Process ID to check

        Returns:
            True if process is running, False otherwise
        """
        if pid <= 0:
            return False

        try:
            # Send signal 0 to check if process exists
            os.kill(pid, 0)
            return True
        except OSError:
            return False
