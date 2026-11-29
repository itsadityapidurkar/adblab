# adblab

[![PyPI version](https://img.shields.io/pypi/v/adblab.svg)](https://pypi.org/project/adblab/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

**adblab** is an all-in-one Android Debug Bridge (ADB) CLI and diagnostic laboratory designed to make ADB operations fast, automatic, and hassle-free.

Cross-platform support for **Linux**, **macOS**, and **Windows**.

---

## Features

- **Cybersecurity & Security Auditing**:
  - **App Permission Inspector**: Deep permission auditing for user and system APKs.
  - **MITM HTTP Proxy Switch**: Set and reset device-wide proxy (`settings put global http_proxy`) for Burp Suite & OWASP ZAP.
  - **Custom CA Certificate Installer**: Push CA certs directly to device security storage.
- **Forensics & Reverse Engineering**:
  - **APK Extractor & Puller**: Extract base APKs directly to PC for decompilation with `jadx`.
  - **SharedPrefs & Database Dumper**: Read application sandboxed preferences and databases (`run-as`).
  - **Root & Sandbox Integrity Check**: Instant detection of `su`, Magisk, `test-keys`, and SELinux enforcement status.
  - **Clipboard Monitor**: Check device clipboard buffer for sensitive data.
- **Hardware & Radio Reconnaissance**:
  - **Radio & Cellular Telemetry**: Inspect carrier, SIM state, operator numeric, and telephony signal metrics.
  - **Wi-Fi Reconnaissance**: Scan active Wi-Fi link parameters, SSID, BSSID, and RSSI levels.
- **System & Automation**:
  - **Package Freezer / Debloater**: Freeze (`pm disable-user`) and restore packages without uninstalling.
  - **Live Process Watchdog**: Inspect top CPU and memory consumers.
  - **Touch Macro Recorder & Replay**: Capture gesture events (`getevent`) and replay automated sequences (`sendevent`).
  - **Full-Screen Alternate Buffer**: Runs in an exclusive terminal buffer (like `htop`/`nano`) and cleans up on exit.

---

## Installation

### Via PyPI
```bash
pip install adblab
```

Or using `pipx` (recommended on Linux distributions):
```bash
pipx install adblab
```

---

## Usage

### 1. Interactive Auto-Connect (Default)
Simply run:
```bash
adblab
```
*(You can also use the shorthand command `adb-wifi`)*

The tool will:
1. Scan for Android devices with Wireless Debugging enabled on your Wi-Fi.
2. Present a menu of discovered phones.
3. Attempt instant connection.
4. If not paired yet, it automatically opens the pairing wizard and connects after you enter the 6-digit code.

---

### 2. Subcommands

- **Scan for broadcasting devices**:
  ```bash
  adblab scan
  ```

- **Show connected devices**:
  ```bash
  adblab status
  ```

- **Switch USB-connected phone to Wi-Fi mode**:
  ```bash
  adblab tcpip
  ```

- **Pair directly**:
  ```bash
  adblab pair 192.168.1.50:41235 123456
  ```

- **Connect directly**:
  ```bash
  adblab connect 192.168.1.50:38421
  ```

---

## Prerequisites (On Your Android Phone)

1. Connect your phone to the same Wi-Fi network as your computer.
2. Enable Developer Options:
   - Go to **Settings** -> **About Phone** -> Tap **Build Number** 7 times.
3. Open **Developer Options**:
   - Turn ON **Wireless debugging**.
   - For first-time pairing, tap on **Pair device with pairing code**.

---

## License

MIT License. Copyright (c) 2026 Aditya Pidurkar.
