"""
adblab: Neo-minimalist Android Debug Bridge (ADB) suite.
Driven by arrow keys with Vercel/Raycast clean styling and deep submenus.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

from adblab import __version__
from adblab.adb import find_adb, run_adb
from adblab.ui import (
    AltScreenBuffer,
    UIColors,
    enter_alt_screen,
    leave_alt_screen,
    read_key,
    render_neo_menu,
)


def press_enter_to_continue() -> None:
    sys.stdout.write(f"\n  {UIColors.DIM}Press Enter or any key to return...{UIColors.RESET}")
    sys.stdout.flush()
    while True:
        k = read_key()
        if k in ("ENTER", "ESC", "UP", "DOWN", "LEFT", "RIGHT", " "):
            break
        elif k == "CTRL_C":
            sys.exit(0)
        elif k:  # Any other typed key cleanly returns without printing escape sequences
            break


def get_connected_devices() -> list[dict]:
    out, _, _ = run_adb(["devices", "-l"])
    devices = []
    lines = out.splitlines()
    if len(lines) > 1:
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2:
                devices.append({
                    "id": parts[0],
                    "status": parts[1],
                    "details": " ".join(parts[2:]) if len(parts) > 2 else ""
                })
    return devices


def select_target_device() -> str | None:
    """Prompt user to choose target device if multiple devices are active."""
    devices = [d for d in get_connected_devices() if d["status"] == "device"]
    if not devices:
        print(f"\n  {UIColors.RED}[!] No authorized Android devices connected.{UIColors.RESET}")
        return None
    if len(devices) == 1:
        return devices[0]["id"]

    items = [{"label": d["id"], "desc": d["details"]} for d in devices]
    items.append({"label": "Cancel", "desc": "Return to previous menu"})
    cats = [{"header": "CONNECTED DEVICES", "items": items}]

    idx = render_neo_menu("adblab · target selection", "Select active target device:", cats)
    if idx == -1 or idx == len(items) - 1:
        return None
    return devices[idx]["id"]


def run_on_device(cmd_args: list[str], target_device: str | None = None) -> tuple[str, str, int]:
    prefix = ["-s", target_device] if target_device else []
    return run_adb(prefix + cmd_args)


# -------------------------------------------------------------
# Module: Wireless & Pairing
# -------------------------------------------------------------

def scan_mdns() -> tuple[list[dict], list[dict]]:
    out, _, _ = run_adb(["mdns", "services"])
    connect_devices = []
    pairing_devices = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of discovered"):
            continue
        parts = line.split()
        if len(parts) >= 3:
            name, svc_type, addr = parts[0], parts[1], parts[2]
            ip = addr.split(":")[0] if ":" in addr else addr
            port = addr.split(":")[1] if ":" in addr else ""
            item = {"name": name, "ip": ip, "port": port, "addr": addr}
            if "_adb-tls-connect" in svc_type or "_adb._tcp" in svc_type:
                connect_devices.append(item)
            elif "_adb-tls-pairing" in svc_type:
                pairing_devices.append(item)
    return connect_devices, pairing_devices


def try_connect(addr: str) -> tuple[bool, str]:
    out, err, _ = run_adb(["connect", addr], timeout=8)
    msg = out or err
    if "connected to" in msg.lower() and "cannot" not in msg.lower() and "failed" not in msg.lower():
        return True, msg
    return False, msg


def do_pair(pair_target: str) -> bool:
    print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Phone Pairing Wizard{UIColors.RESET}")
    print(f"  {UIColors.CYAN}1. On your phone, keep 'Pair device with pairing code' OPEN.{UIColors.RESET}")
    print(f"  {UIColors.CYAN}2. Enter the 6-digit Wi-Fi pairing code displayed on screen.{UIColors.RESET}\n")

    code = input(f"  {UIColors.YELLOW}Enter 6-digit pairing code: {UIColors.RESET}").strip()
    if not code:
        print(f"  {UIColors.RED}Pairing cancelled.{UIColors.RESET}")
        return False

    print(f"  [*] Pairing with {pair_target}...")
    out, err, _ = run_adb(["pair", pair_target, code], timeout=15)
    resp = out or err
    print(f"      {resp}")

    if "successfully paired" in resp.lower():
        print(f"  {UIColors.GREEN}[+] Pairing successful!{UIColors.RESET}")
        return True
    else:
        print(f"  {UIColors.RED}[-] Pairing failed: {resp}{UIColors.RESET}")
        return False


def action_wireless_autoconnect() -> None:
    print(f"\n  {UIColors.CYAN}[*] Scanning local Wi-Fi for Android broadcasts...{UIColors.RESET}")
    connect_devs, pair_devs = scan_mdns()
    if not connect_devs and not pair_devs:
        time.sleep(1.2)
        connect_devs, pair_devs = scan_mdns()

    devices_by_ip: dict[str, dict] = {}
    for d in connect_devs:
        devices_by_ip.setdefault(d["ip"], {})["connect"] = d
    for d in pair_devs:
        devices_by_ip.setdefault(d["ip"], {})["pair"] = d

    if not devices_by_ip:
        print(f"\n  {UIColors.RED}[!] No wireless Android devices detected.{UIColors.RESET}")
        print(f"  {UIColors.DIM}Ensure phone & PC are on the same Wi-Fi and Wireless Debugging is ON.{UIColors.RESET}")
        press_enter_to_continue()
        return

    items = []
    ip_list = list(devices_by_ip.keys())
    for ip in ip_list:
        info = devices_by_ip[ip]
        name = (info.get("connect") or info.get("pair") or {}).get("name", "Android Device")
        status = "Ready to connect" if "connect" in info else "Pairing mode"
        items.append({"label": f"{ip}", "desc": f"{name} ({status})"})
    items.append({"label": "Cancel", "desc": "Return to menu"})

    choice = render_neo_menu(
        "adblab · wireless discovery",
        f"DEVICE  {UIColors.CYAN}Scanning completed{UIColors.RESET}",
        [{"header": "DISCOVERED DEVICES", "items": items}]
    )
    if choice == -1 or choice == len(items) - 1:
        return

    selected_ip = ip_list[choice]
    dev_data = devices_by_ip[selected_ip]

    if "connect" in dev_data:
        target_addr = dev_data["connect"]["addr"]
        print(f"\n  [*] Connecting to {target_addr}...")
        success, msg = try_connect(target_addr)
        if success:
            print(f"  {UIColors.GREEN}[+] {msg}{UIColors.RESET}")
            press_enter_to_continue()
            return
        else:
            print(f"  {UIColors.YELLOW}[!] Direct connection failed: {msg}{UIColors.RESET}")
            print(f"  {UIColors.YELLOW}[!] Device requires one-time pairing.{UIColors.RESET}")

    # Pairing flow
    pair_addr = dev_data.get("pair", {}).get("addr")
    if not pair_addr:
        print(f"\n  {UIColors.CYAN}[*] Please tap 'Pair device with pairing code' on your phone now.{UIColors.RESET}")
        for _ in range(5):
            time.sleep(1)
            _, new_pairs = scan_mdns()
            matched = [p for p in new_pairs if p["ip"] == selected_ip]
            if matched:
                pair_addr = matched[0]["addr"]
                break

    if not pair_addr:
        port = input("  Enter the 5-digit port shown on your phone pairing popup: ").strip()
        if port:
            pair_addr = f"{selected_ip}:{port}"

    if pair_addr and do_pair(pair_addr):
        time.sleep(1.5)
        c_devs, _ = scan_mdns()
        c_target = [d for d in c_devs if d["ip"] == selected_ip]
        connect_addr = c_target[0]["addr"] if c_target else input("  Enter IP:Port shown under Wireless debugging: ").strip()
        s, m = try_connect(connect_addr)
        if s:
            print(f"  {UIColors.GREEN}[+] Wireless debugging established!{UIColors.RESET}")
        else:
            print(f"  {UIColors.RED}[-] {m}{UIColors.RESET}")

    press_enter_to_continue()


def submenu_wireless() -> None:
    cats = [
        {
            "header": "WIRELESS CONTROLS",
            "items": [
                {"label": "Auto-Connect & Pair", "desc": "Scan local Wi-Fi and connect to device"},
                {"label": "Switch USB to TCP/IP", "desc": "Run adb tcpip 5555 to detach USB cable"},
                {"label": "Disconnect Sessions", "desc": "Sever all active wireless ADB connections"},
                {"label": "Manual Connect", "desc": "Connect directly to a specific IP:Port"},
                {"label": "Back to Main Menu", "desc": "Return to primary dashboard"},
            ]
        }
    ]
    while True:
        idx = render_neo_menu("adblab · wireless networking", "Zero-cable pairing and wireless operations", cats)
        if idx in (-1, 4):
            break
        elif idx == 0:
            action_wireless_autoconnect()
        elif idx == 1:
            port = input("\n  Enter TCP port [default: 5555]: ").strip() or "5555"
            out, err, _ = run_adb(["tcpip", port])
            print(f"  {out or err}")
            press_enter_to_continue()
        elif idx == 2:
            out, err, _ = run_adb(["disconnect"])
            print(f"  {out or err}")
            press_enter_to_continue()
        elif idx == 3:
            addr = input("\n  Enter IP:Port (e.g. 192.168.1.50:38243): ").strip()
            if addr:
                _, m = try_connect(addr)
                print(f"  {m}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Module: Device Telemetry & Reboot
# -------------------------------------------------------------

def submenu_device_info() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    cats = [
        {
            "header": "DEVICE HARDWARE & POWER",
            "items": [
                {"label": "System & Hardware Specs", "desc": "Model, Android version, CPU, security patch"},
                {"label": "Battery Health & Status", "desc": "Level, temperature, voltage, charge state"},
                {"label": "Display & Resolution", "desc": "Screen density (DPI) and physical resolution"},
                {"label": "Network & IP Information", "desc": "Interfaces, local subnet IP, routing table"},
                {"label": "Power & Reboot Controls", "desc": "Normal restart, recovery, bootloader/fastboot"},
                {"label": "Back to Main Menu", "desc": "Return to primary dashboard"},
            ]
        }
    ]

    while True:
        idx = render_neo_menu("adblab · telemetry", f"DEVICE  {UIColors.GREEN}● {target}{UIColors.RESET}", cats)
        if idx in (-1, 5):
            break
        elif idx == 0:
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}System Specifications{UIColors.RESET}")
            props = {
                "Model": ["shell", "getprop", "ro.product.model"],
                "Manufacturer": ["shell", "getprop", "ro.product.manufacturer"],
                "Brand": ["shell", "getprop", "ro.product.brand"],
                "Android Version": ["shell", "getprop", "ro.build.version.release"],
                "SDK API Level": ["shell", "getprop", "ro.build.version.sdk"],
                "Security Patch": ["shell", "getprop", "ro.build.version.security_patch"],
                "CPU Architecture": ["shell", "getprop", "ro.product.cpu.abi"],
            }
            for k, cmd in props.items():
                val, _, _ = run_on_device(cmd, target)
                print(f"  {k:20}: {UIColors.BOLD}{val}{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 1:
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Battery Status{UIColors.RESET}")
            bat, _, _ = run_on_device(["shell", "dumpsys", "battery"], target)
            for line in bat.splitlines():
                if any(x in line for x in ("level", "status", "health", "temperature", "voltage")):
                    print(f"  {line.strip()}")
            press_enter_to_continue()

        elif idx == 2:
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Display Metrics{UIColors.RESET}")
            wm_size, _, _ = run_on_device(["shell", "wm", "size"], target)
            wm_density, _, _ = run_on_device(["shell", "wm", "density"], target)
            print(f"  {wm_size}")
            print(f"  {wm_density}")
            press_enter_to_continue()

        elif idx == 3:
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Network Configuration{UIColors.RESET}")
            ip_info, _, _ = run_on_device(["shell", "ip", "-brief", "address"], target)
            print(f"  {ip_info}")
            press_enter_to_continue()

        elif idx == 4:
            sub_cats = [
                {
                    "header": "REBOOT MODES",
                    "items": [
                        {"label": "Normal Reboot", "desc": "Clean operating system restart"},
                        {"label": "Reboot to Recovery", "desc": "Boot into recovery (TWRP/stock)"},
                        {"label": "Reboot to Bootloader", "desc": "Boot into Fastboot mode"},
                        {"label": "Cancel", "desc": "Do not restart"},
                    ]
                }
            ]
            c2 = render_neo_menu("adblab · power options", f"DEVICE  {UIColors.YELLOW}Rebooting {target}{UIColors.RESET}", sub_cats)
            if c2 == 0:
                run_on_device(["reboot"], target)
                print(f"\n  {UIColors.GREEN}[+] Reboot command sent.{UIColors.RESET}")
                press_enter_to_continue()
            elif c2 == 1:
                run_on_device(["reboot", "recovery"], target)
                press_enter_to_continue()
            elif c2 == 2:
                run_on_device(["reboot", "bootloader"], target)
                press_enter_to_continue()


# -------------------------------------------------------------
# Module: Application Manager
# -------------------------------------------------------------

def submenu_app_manager() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    cats = [
        {
            "header": "APPLICATION OPERATIONS",
            "items": [
                {"label": "List 3rd-Party Apps", "desc": "Inspect all user-installed applications"},
                {"label": "List System Apps", "desc": "Inspect pre-installed system packages"},
                {"label": "Install APK", "desc": "Deploy an .apk from your PC to the device"},
                {"label": "Uninstall Package", "desc": "Remove an app completely by package name"},
                {"label": "Launch App", "desc": "Trigger an application's launcher activity"},
                {"label": "Force Stop App", "desc": "Terminate a running app process instantly"},
                {"label": "Clear App Data", "desc": "Reset app storage and cache (pm clear)"},
                {"label": "Back to Main Menu", "desc": "Return to primary dashboard"},
            ]
        }
    ]

    while True:
        idx = render_neo_menu("adblab · application manager", f"DEVICE  {UIColors.GREEN}● {target}{UIColors.RESET}", cats)
        if idx in (-1, 7):
            break
        elif idx == 0:
            out, _, _ = run_on_device(["shell", "pm", "list", "packages", "-3"], target)
            pkgs = sorted([p.replace("package:", "").strip() for p in out.splitlines() if p.strip()])
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Installed User Apps ({len(pkgs)} total):{UIColors.RESET}")
            for p in pkgs:
                print(f"  · {p}")
            press_enter_to_continue()

        elif idx == 1:
            out, _, _ = run_on_device(["shell", "pm", "list", "packages", "-s"], target)
            pkgs = sorted([p.replace("package:", "").strip() for p in out.splitlines() if p.strip()])
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}System Packages ({len(pkgs)} total, showing 50):{UIColors.RESET}")
            for p in pkgs[:50]:
                print(f"  · {p}")
            if len(pkgs) > 50:
                print(f"  {UIColors.DIM}... and {len(pkgs) - 50} more.{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 2:
            apk = os.path.expanduser(input("\n  Enter local path to APK: ").strip())
            if not os.path.isfile(apk):
                print(f"  {UIColors.RED}[!] File not found: {apk}{UIColors.RESET}")
            else:
                print(f"  [*] Installing {os.path.basename(apk)}...")
                out, err, _ = run_on_device(["install", "-r", apk], target)
                print(f"  {out or err}")
            press_enter_to_continue()

        elif idx == 3:
            pkg = input("\n  Enter exact package name to uninstall: ").strip()
            if pkg:
                out, err, _ = run_on_device(["uninstall", pkg], target)
                print(f"  {out or err}")
            press_enter_to_continue()

        elif idx == 4:
            pkg = input("\n  Enter package name to launch: ").strip()
            if pkg:
                run_on_device(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], target)
                print(f"  {UIColors.GREEN}[+] Launch dispatched for {pkg}.{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 5:
            pkg = input("\n  Enter package name to force stop: ").strip()
            if pkg:
                run_on_device(["shell", "am", "force-stop", pkg], target)
                print(f"  {UIColors.GREEN}[+] Stopped {pkg}.{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 6:
            pkg = input("\n  Enter package name to clear data: ").strip()
            if pkg:
                out, err, _ = run_on_device(["shell", "pm", "clear", pkg], target)
                print(f"  {out or err}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Module: File Manager
# -------------------------------------------------------------

def submenu_file_manager() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    cats = [
        {
            "header": "FILE TRANSFERS & STORAGE",
            "items": [
                {"label": "Push to Phone", "desc": "Send a file or folder from PC -> /sdcard/Download/"},
                {"label": "Pull from Phone", "desc": "Download a file or directory from Phone -> PC"},
                {"label": "Browse /sdcard/ Storage", "desc": "View files and folders in shared storage"},
                {"label": "Storage Partition Usage", "desc": "Inspect storage capacity and free space (df -h)"},
                {"label": "Back to Main Menu", "desc": "Return to primary dashboard"},
            ]
        }
    ]

    while True:
        idx = render_neo_menu("adblab · file manager", f"DEVICE  {UIColors.GREEN}● {target}{UIColors.RESET}", cats)
        if idx in (-1, 4):
            break
        elif idx == 0:
            local = os.path.expanduser(input("\n  Enter local path on PC: ").strip())
            if not os.path.exists(local):
                print(f"  {UIColors.RED}[!] Local file not found.{UIColors.RESET}")
            else:
                dest = input("  Enter destination on phone [/sdcard/Download/]: ").strip() or "/sdcard/Download/"
                print(f"  [*] Transferring {local} -> {dest}...")
                out, err, _ = run_on_device(["push", local, dest], target)
                print(f"  {out or err}")
            press_enter_to_continue()

        elif idx == 1:
            remote = input("\n  Enter path on phone (e.g. /sdcard/Download/doc.pdf): ").strip()
            if remote:
                dest = input("  Enter destination folder on PC [.]: ").strip() or "."
                print(f"  [*] Downloading {remote} -> {dest}...")
                out, err, _ = run_on_device(["pull", remote, dest], target)
                print(f"  {out or err}")
            press_enter_to_continue()

        elif idx == 2:
            path = input("\n  Enter phone directory [/sdcard/]: ").strip() or "/sdcard/"
            out, _, _ = run_on_device(["shell", "ls", "-lh", path], target)
            print(f"\n  {UIColors.BOLD}{path}{UIColors.RESET}\n{out}")
            press_enter_to_continue()

        elif idx == 3:
            out, _, _ = run_on_device(["shell", "df", "-h", "/sdcard"], target)
            print(f"\n  {out}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Module: Screen & Media
# -------------------------------------------------------------

def submenu_screen_tools() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    cats = [
        {
            "header": "SCREEN & OPTICAL TOOLS",
            "items": [
                {"label": "Take Instant Screenshot", "desc": "Capture screen and save directly to current PC folder"},
                {"label": "Record Video Screen (MP4)", "desc": "Record phone screen activity for a set duration"},
                {"label": "Live Screen Mirror (scrcpy)", "desc": "Launch low-latency mirror session (if scrcpy is installed)"},
                {"label": "Back to Main Menu", "desc": "Return to primary dashboard"},
            ]
        }
    ]

    while True:
        idx = render_neo_menu("adblab · screen tools", f"DEVICE  {UIColors.GREEN}● {target}{UIColors.RESET}", cats)
        if idx in (-1, 3):
            break
        elif idx == 0:
            ts = int(time.time())
            r_path = f"/sdcard/screen_{ts}.png"
            l_path = f"./screenshot_{ts}.png"
            print("\n  [*] Capturing display...")
            run_on_device(["shell", "screencap", "-p", r_path], target)
            run_on_device(["pull", r_path, l_path], target)
            run_on_device(["shell", "rm", r_path], target)
            print(f"  {UIColors.GREEN}[+] Saved to: {os.path.abspath(l_path)}{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 1:
            ts = int(time.time())
            r_path = f"/sdcard/record_{ts}.mp4"
            l_path = f"./screenrecord_{ts}.mp4"
            duration = input("\n  Enter recording duration in seconds [10]: ").strip() or "10"
            print(f"\n  {UIColors.YELLOW}[*] Recording for {duration} seconds... Interact with phone now.{UIColors.RESET}")
            run_on_device(["shell", "screenrecord", "--time-limit", duration, r_path], target)
            print("  [*] Downloading to PC...")
            run_on_device(["pull", r_path, l_path], target)
            run_on_device(["shell", "rm", r_path], target)
            print(f"  {UIColors.GREEN}[+] Video saved to: {os.path.abspath(l_path)}{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 2:
            scrcpy_path = shutil.which("scrcpy")
            if scrcpy_path:
                print(f"\n  {UIColors.GREEN}[*] Launching scrcpy for {target}...{UIColors.RESET}")
                subprocess.Popen([scrcpy_path, "-s", target])
            else:
                print(f"\n  {UIColors.RED}[!] scrcpy not found.{UIColors.RESET} Install via: sudo apt install scrcpy")
            press_enter_to_continue()


# -------------------------------------------------------------
# Module: Shell & Diagnostics
# -------------------------------------------------------------

def submenu_diagnostics() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    cats = [
        {
            "header": "DIAGNOSTICS & SYSTEM LOGS",
            "items": [
                {"label": "Interactive ADB Shell", "desc": "Drop directly into device Linux sh/bash prompt"},
                {"label": "Stream Real-time Logcat", "desc": "Live output of system and application logs"},
                {"label": "Dump Recent Crash Errors", "desc": "Show error-level logs from logcat (*:E)"},
                {"label": "Clear Logcat Buffer", "desc": "Clear old logs on device buffer"},
                {"label": "Top Processes (CPU/RAM)", "desc": "View live process CPU and memory utilization"},
                {"label": "Back to Main Menu", "desc": "Return to primary dashboard"},
            ]
        }
    ]

    while True:
        idx = render_neo_menu("adblab · diagnostics", f"DEVICE  {UIColors.GREEN}● {target}{UIColors.RESET}", cats)
        if idx in (-1, 5):
            break
        elif idx == 0:
            adb_path = find_adb()
            leave_alt_screen()
            print(f"\n  {UIColors.GREEN}[*] Spawning shell on {target}... (Type 'exit' to return){UIColors.RESET}\n")
            try:
                subprocess.run([adb_path, "-s", target, "shell"], check=False)
            except OSError as e:
                print(f"  Shell error: {e}")
            press_enter_to_continue()
            enter_alt_screen()

        elif idx == 1:
            adb_path = find_adb()
            filter_tag = input("\n  Filter tag/keyword (leave blank for all): ").strip()
            print(f"  {UIColors.YELLOW}[*] Streaming logcat... Press Ctrl+C to return.{UIColors.RESET}\n")
            cmd = [adb_path, "-s", target, "logcat", "-v", "time"]
            if filter_tag:
                cmd.extend(["-s", filter_tag])
            try:
                subprocess.run(cmd, check=False)
            except KeyboardInterrupt:
                print("\n  [*] Stream stopped.")
            press_enter_to_continue()

        elif idx == 2:
            print("\n  [*] Fetching crash errors...")
            out, _, _ = run_on_device(["logcat", "-d", "*:E"], target)
            lines = out.splitlines()
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Recent Errors:{UIColors.RESET}")
            for l in lines[-30:]:
                print(f"  {UIColors.RED}· {l}{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 3:
            run_on_device(["logcat", "-c"], target)
            print(f"\n  {UIColors.GREEN}[+] Logcat buffer cleared.{UIColors.RESET}")
            press_enter_to_continue()

        elif idx == 4:
            out, _, _ = run_on_device(["shell", "top", "-n", "1", "-b"], target)
            lines = out.splitlines()
            print(f"\n  {UIColors.BOLD}{UIColors.WHITE}Top Processes:{UIColors.RESET}")
            for l in lines[:25]:
                print(f"  {l}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Primary Modern Neo-Minimalist Dashboard
# -------------------------------------------------------------

def main_dashboard() -> None:
    adb_path = find_adb()
    if not adb_path:
        print(f"\n  {UIColors.RED}[!] 'adb' executable not found on this computer.{UIColors.RESET}")
        print("  Please install Android SDK platform-tools or add adb to PATH.")
        sys.exit(1)

    selected_index = 0

    while True:
        devices = get_connected_devices()
        active = [d for d in devices if d["status"] == "device"]
        if active:
            model, _, _ = run_on_device(["shell", "getprop", "ro.product.model"], active[0]["id"])
            battery, _, _ = run_on_device(["shell", "dumpsys", "battery"], active[0]["id"])
            level = "80%"
            for l in battery.splitlines():
                if "level:" in l:
                    level = l.split(":")[-1].strip() + "%"
            model_str = f" [{model.strip()} · Battery {level}]" if model else ""
            device_line = f"{UIColors.WHITE}DEVICE  {UIColors.BRIGHT_GREEN}● {active[0]['id']}{model_str}{UIColors.RESET}"
        else:
            device_line = f"{UIColors.WHITE}DEVICE  {UIColors.BRIGHT_RED}○ No device connected (select Wireless Debugging below){UIColors.RESET}"

        categories = [
            {
                "header": "CONNECTIVITY",
                "items": [
                    {"label": "Wireless Debugging", "desc": "Scan Wi-Fi, pair code & connect", "action": "wireless"},
                    {"label": "Switch USB to TCP/IP", "desc": "Detach cable (port 5555)", "action": "tcpip"},
                    {"label": "Disconnect Sessions", "desc": "Reset active wireless links", "action": "disconnect"},
                ]
            },
            {
                "header": "SYSTEM & OPS",
                "items": [
                    {"label": "Device Telemetry", "desc": "Hardware specs, thermals, reboot", "action": "telemetry"},
                    {"label": "Application Manager", "desc": "Install APK, uninstall, freeze, clear", "action": "apps"},
                    {"label": "Storage & File Transfer", "desc": "Push / pull files to /sdcard/", "action": "files"},
                    {"label": "Screen Recording", "desc": "Capture PNG, stream scrcpy, MP4", "action": "screen"},
                ]
            },
            {
                "header": "DIAGNOSTICS",
                "items": [
                    {"label": "Interactive Shell", "desc": "Drop into Android Linux prompt", "action": "shell"},
                    {"label": "Live Logcat & Crashes", "desc": "Realtime buffer stream & error dump", "action": "logcat"},
                    {"label": "Restart ADB Server", "desc": "Kill daemon and reload server socket", "action": "restart_adb"},
                    {"label": "Exit", "desc": "Close adblab", "action": "exit"},
                ]
            }
        ]

        choice = render_neo_menu(
            f"adblab {__version__} · android diagnostics suite",
            device_line,
            categories,
            selected_flat_idx=selected_index
        )

        if choice in (-1, 10):
            print(f"\n  {UIColors.DIM}Exiting adblab.{UIColors.RESET}\n")
            break

        selected_index = choice

        if choice == 0:
            submenu_wireless()
        elif choice == 1:
            port = input("\n  Enter TCP port [default: 5555]: ").strip() or "5555"
            out, err, _ = run_adb(["tcpip", port])
            print(f"  {out or err}")
            press_enter_to_continue()
        elif choice == 2:
            out, err, _ = run_adb(["disconnect"])
            print(f"  {out or err}")
            press_enter_to_continue()
        elif choice == 3:
            submenu_device_info()
        elif choice == 4:
            submenu_app_manager()
        elif choice == 5:
            submenu_file_manager()
        elif choice == 6:
            submenu_screen_tools()
        elif choice == 7:
            # Directly spawn shell
            target = select_target_device()
            if target:
                adb_path = find_adb()
                leave_alt_screen()
                print(f"\n  {UIColors.GREEN}[*] Spawning shell on {target}... (Type 'exit' to return){UIColors.RESET}\n")
                subprocess.run([adb_path, "-s", target, "shell"], check=False)
                press_enter_to_continue()
                enter_alt_screen()
            else:
                press_enter_to_continue()
        elif choice == 8:
            submenu_diagnostics()
        elif choice == 9:
            print(f"\n  {UIColors.YELLOW}[*] Restarting ADB server...{UIColors.RESET}")
            run_adb(["kill-server"])
            time.sleep(1)
            run_adb(["start-server"])
            print(f"  {UIColors.GREEN}[+] ADB server restarted successfully.{UIColors.RESET}")
            press_enter_to_continue()


def cli_main() -> None:
    import argparse
    parser = argparse.ArgumentParser(
        prog="adblab",
        description="Neo-minimalist Android Debug Bridge (ADB) suite."
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")
    subparsers.add_parser("menu", help="Launch interactive neo-minimalist menu (default)")
    subparsers.add_parser("scan", help="Scan local network for wireless debugging broadcasts")
    subparsers.add_parser("status", help="List active ADB devices and their state")

    args = parser.parse_args()

    if not args.command or args.command == "menu":
        with AltScreenBuffer():
            main_dashboard()
        return

    if args.command == "scan":
        print("  [*] Scanning local network for wireless ADB broadcasts...")
        c_devs, p_devs = scan_mdns()
        for d in c_devs:
            print(f"    [Connect] {d['name']:30} {d['addr']}")
        for d in p_devs:
            print(f"    [Pairing] {d['name']:30} {d['addr']}")

    elif args.command == "status":
        devs = get_connected_devices()
        for d in devs:
            print(f"    - {d['id']:25} {d['status']:12} {d['details']}")


if __name__ == "__main__":
    cli_main()
