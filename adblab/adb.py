"""
Cross-platform ADB discovery and execution helper.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def find_adb() -> str | None:
    """Find the path to the adb binary across Linux, macOS, and Windows."""
    # 1. Check system PATH
    found = shutil.which("adb")
    if found:
        return found

    # 2. Check ANDROID_HOME / ANDROID_SDK_ROOT environment variables
    env_roots = [
        os.environ.get("ANDROID_HOME"),
        os.environ.get("ANDROID_SDK_ROOT"),
    ]
    for env in env_roots:
        if env:
            candidate = Path(env) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
            if candidate.is_file() and (os.name == "nt" or os.access(candidate, os.X_OK)):
                return str(candidate)

    # 3. Known standard installation paths
    home = Path.home()
    candidates = [
        home / "Android" / "Sdk" / "platform-tools" / "adb",  # Linux standard
        home / ".local" / "bin" / "adb",
        home / "Library" / "Android" / "sdk" / "platform-tools" / "adb",  # macOS standard
        Path("/opt/android-sdk/platform-tools/adb"),
        Path("/usr/lib/android-sdk/platform-tools/adb"),
    ]

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(Path(local_app_data) / "Android" / "Sdk" / "platform-tools" / "adb.exe")
        user_profile = os.environ.get("USERPROFILE")
        if user_profile:
            candidates.append(Path(user_profile) / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / "adb.exe")
            candidates.append(Path(user_profile) / "Downloads" / "platform-tools" / "adb.exe")
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            candidates.append(Path(program_files) / "Android" / "android-sdk" / "platform-tools" / "adb.exe")
            candidates.append(Path(program_files) / "Android" / "Sdk" / "platform-tools" / "adb.exe")
        program_files_x86 = os.environ.get("ProgramFiles(x86)")
        if program_files_x86:
            candidates.append(Path(program_files_x86) / "Android" / "android-sdk" / "platform-tools" / "adb.exe")
        system_drive = os.environ.get("SystemDrive", "C:")
        candidates.append(Path(f"{system_drive}\\platform-tools\\adb.exe"))
        candidates.append(Path(f"{system_drive}\\adb\\adb.exe"))

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    return None


def run_adb(args: list[str], timeout: int = 15) -> tuple[str, str, int]:
    """Execute an ADB command safely and return (stdout, stderr, returncode)."""
    adb_path = find_adb()
    if not adb_path:
        return "", "ADB binary not found. Please install Android Platform Tools.", 127

    cmd = [adb_path] + args
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return res.stdout.strip(), res.stderr.strip(), res.returncode
    except subprocess.TimeoutExpired:
        return "", f"ADB command timed out after {timeout} seconds", 1
    except OSError as err:
        return "", str(err), 1
