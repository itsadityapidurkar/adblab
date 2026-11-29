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

    # 4. Check user adblab home directory (~/.adblab/platform-tools)
    adblab_bin = home / ".adblab" / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
    if adblab_bin.is_file():
        return str(adblab_bin)

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    return None


def get_platform_tools_download_url() -> tuple[str, str]:
    """Return (download_url, platform_name) for the active operating system."""
    import platform
    system = platform.system().lower()
    if "windows" in system:
        return "https://dl.google.com/android/repository/platform-tools-latest-windows.zip", "windows"
    elif "darwin" in system:
        return "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip", "darwin"
    else:
        return "https://dl.google.com/android/repository/platform-tools-latest-linux.zip", "linux"


def ensure_adb() -> str | None:
    """
    Find adb, or automatically download and install official Google platform-tools
    into ~/.adblab/platform-tools if not found.
    """
    existing = find_adb()
    if existing:
        return existing

    url, plat_name = get_platform_tools_download_url()
    dest_dir = Path.home() / ".adblab"
    dest_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dest_dir / f"platform-tools-{plat_name}.zip"
    target_bin = dest_dir / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")

    if target_bin.is_file():
        return str(target_bin)

    print("\n  [*] ADB executable not found on this system.")
    print(f"  [*] Automatically downloading official Android platform-tools ({plat_name})...")
    print(f"  [*] Source: {url}")

    try:
        import urllib.request
        import zipfile

        # Download with clean progress indicator
        def _report(block_num, block_size, total_size):
            if total_size > 0:
                percent = min(100, int((block_num * block_size * 100) / total_size))
                bar = "█" * (percent // 5) + "░" * (20 - (percent // 5))
                sys.stdout.write(f"\r  [{bar}] {percent}% Downloading...")
                sys.stdout.flush()

        import sys
        urllib.request.urlretrieve(url, zip_path, _report)
        print("\n  [+] Download complete! Extracting archive...")

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(dest_dir)

        # Cleanup zip file
        try:
            zip_path.unlink()
        except OSError:
            pass

        # Ensure executable permissions on POSIX
        if target_bin.is_file():
            if os.name != "nt":
                target_bin.chmod(0o755)
            print(f"  [+] Platform-tools configured at: {target_bin}\n")
            return str(target_bin)
        else:
            print("  [-] Error: Extracted platform-tools does not contain adb executable.\n")
            return None

    except Exception as err:
        print(f"  [-] Automatic download failed: {err}")
        print("  Please download manually from: https://developer.android.com/tools/releases/platform-tools\n")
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
