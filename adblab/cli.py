"""
adblab: Arrow-driven Android Debug Bridge (ADB) suite.
Navigate through submenus with Arrow Keys (Up/Down), Enter, and Esc/Left.
"""

from __future__ import annotations
import os
import sys
import time
import subprocess
import shutil
from typing import Dict, List, Tuple

from adblab.adb import find_adb, run_adb
from adblab.ui import UIColors, run_interactive_menu


def press_enter_to_continue() -> None:
    input(f"\n{UIColors.DIM}Press Enter to return...{UIColors.RESET}")


def get_connected_devices() -> List[dict]:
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
    """Prompt user to choose an active target device using arrow navigation."""
    devices = [d for d in get_connected_devices() if d["status"] == "device"]
    if not devices:
        print(f"{UIColors.RED}[!] No authorized Android devices connected.{UIColors.RESET}")
        return None
    if len(devices) == 1:
        return devices[0]["id"]

    options = [{"label": f"{d['id']}", "desc": d["details"]} for d in devices]
    options.append({"label": "Cancel / Back", "desc": "Return to previous menu"})

    idx = run_interactive_menu("Select Target Device", "Multiple devices found. Pick target device:", options)
    if idx == -1 or idx == len(options) - 1:
        return None
    return devices[idx]["id"]


def run_on_device(cmd_args: list[str], target_device: str | None = None) -> tuple[str, str, int]:
    prefix = ["-s", target_device] if target_device else []
    return run_adb(prefix + cmd_args)


# -------------------------------------------------------------
# Category 1: Wireless & Networking
# -------------------------------------------------------------

def scan_mdns() -> Tuple[List[dict], List[dict]]:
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


def try_connect(addr: str) -> Tuple[bool, str]:
    out, err, _ = run_adb(["connect", addr], timeout=8)
    msg = out or err
    if "connected to" in msg.lower() and "cannot" not in msg.lower() and "failed" not in msg.lower():
        return True, msg
    return False, msg


def do_pair(pair_target: str) -> bool:
    print(f"\n{UIColors.BOLD}Phone Pairing Wizard{UIColors.RESET}")
    print(f"{UIColors.CYAN}1. On your phone, keep the 'Pair device with pairing code' popup OPEN.{UIColors.RESET}")
    print(f"{UIColors.CYAN}2. Enter the 6-digit Wi-Fi pairing code displayed on your phone.{UIColors.RESET}\n")

    code = input(f"{UIColors.YELLOW}Enter 6-digit pairing code: {UIColors.RESET}").strip()
    if not code:
        print(f"{UIColors.RED}Pairing cancelled: no code entered.{UIColors.RESET}")
        return False

    print(f"[*] Sending pairing request to {pair_target}...")
    out, err, _ = run_adb(["pair", pair_target, code], timeout=15)
    resp = out or err
    print(f"    {resp}")

    if "successfully paired" in resp.lower():
        print(f"{UIColors.GREEN}[+] Pairing successful!{UIColors.RESET}")
        return True
    else:
        print(f"{UIColors.RED}[-] Pairing failed: {resp}{UIColors.RESET}")
        return False


def action_wireless_autoconnect() -> None:
    print(f"\n{UIColors.BOLD}{UIColors.CYAN}Scanning local Wi-Fi for Android devices...{UIColors.RESET}")
    connect_devs, pair_devs = scan_mdns()
    if not connect_devs and not pair_devs:
        time.sleep(1.2)
        connect_devs, pair_devs = scan_mdns()

    devices_by_ip: Dict[str, dict] = {}
    for d in connect_devs:
        devices_by_ip.setdefault(d["ip"], {})["connect"] = d
    for d in pair_devs:
        devices_by_ip.setdefault(d["ip"], {})["pair"] = d

    if not devices_by_ip:
        print(f"\n{UIColors.RED}[!] No wireless Android devices detected on this Wi-Fi network.{UIColors.RESET}")
        print("  - Ensure phone & laptop are on the same Wi-Fi.")
        print("  - Enable 'Wireless debugging' in Developer options.")
        press_enter_to_continue()
        return

    options = []
    ip_list = list(devices_by_ip.keys())
    for ip in ip_list:
        info = devices_by_ip[ip]
        name = (info.get("connect") or info.get("pair") or {}).get("name", "Android Device")
        status_tag = "Ready to connect" if "connect" in info else "Pairing mode"
        options.append({"label": f"{ip} ({name})", "desc": status_tag})
    options.append({"label": "Cancel / Back", "desc": "Return to menu"})

    choice = run_interactive_menu("Discovered Wi-Fi Devices", "Select a device to connect:", options)
    if choice == -1 or choice == len(options) - 1:
        return

    selected_ip = ip_list[choice]
    dev_data = devices_by_ip[selected_ip]

    if "connect" in dev_data:
        target_addr = dev_data["connect"]["addr"]
        print(f"\n[*] Connecting to {target_addr}...")
        success, msg = try_connect(target_addr)
        if success:
            print(f"{UIColors.GREEN}[+] Connected successfully!{UIColors.RESET}")
            press_enter_to_continue()
            return
        else:
            print(f"{UIColors.YELLOW}[!] Direct connection failed: {msg}{UIColors.RESET}")
            print(f"{UIColors.YELLOW}[!] Needs one-time pairing.{UIColors.RESET}")

    # Pairing flow
    pair_addr = dev_data.get("pair", {}).get("addr")
    if not pair_addr:
        print(f"\n{UIColors.CYAN}[*] Please tap 'Pair device with pairing code' on your phone now.{UIColors.RESET}")
        for _ in range(5):
            time.sleep(1)
            _, new_pairs = scan_mdns()
            matched = [p for p in new_pairs if p["ip"] == selected_ip]
            if matched:
                pair_addr = matched[0]["addr"]
                break

    if not pair_addr:
        port = input("Enter the 5-digit port shown on your phone pairing dialog: ").strip()
        if port:
            pair_addr = f"{selected_ip}:{port}"

    if pair_addr and do_pair(pair_addr):
        time.sleep(1.5)
        c_devs, _ = scan_mdns()
        c_target = [d for d in c_devs if d["ip"] == selected_ip]
        connect_addr = c_target[0]["addr"] if c_target else input("Enter IP:Port shown under Wireless debugging: ").strip()
        s, m = try_connect(connect_addr)
        if s:
            print(f"{UIColors.GREEN}[+] Wireless debugging established!{UIColors.RESET}")
        else:
            print(f"{UIColors.RED}[-] {m}{UIColors.RESET}")

    press_enter_to_continue()


def submenu_wireless() -> None:
    while True:
        options = [
            {"label": "Auto-Connect & Pair", "desc": "Scan local Wi-Fi and connect to device"},
            {"label": "Switch USB Device to Wi-Fi", "desc": "Run adb tcpip 5555 to disconnect USB cable"},
            {"label": "Disconnect Wireless Devices", "desc": "Disconnect all currently connected wireless sessions"},
            {"label": "Manual Connect", "desc": "Specify IP:Port directly"},
            {"label": "Back to Main Menu", "desc": "Return to main screen"},
        ]
        choice = run_interactive_menu("Wireless & Networking", "Zero-cable connection management", options)
        if choice in (-1, 4):
            break
        elif choice == 0:
            action_wireless_autoconnect()
        elif choice == 1:
            port = input("Enter TCP port [default: 5555]: ").strip() or "5555"
            out, err, _ = run_adb(["tcpip", port])
            print(f"\n{out or err}")
            press_enter_to_continue()
        elif choice == 2:
            out, err, _ = run_adb(["disconnect"])
            print(f"\n{out or err}")
            press_enter_to_continue()
        elif choice == 3:
            addr = input("Enter device IP:Port (e.g. 192.168.1.50:38243): ").strip()
            if addr:
                s, m = try_connect(addr)
                print(f"\n{m}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Category 2: Device Telemetry & Hardware
# -------------------------------------------------------------

def submenu_device_info() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    while True:
        options = [
            {"label": "System & Hardware Overview", "desc": "Model, Android version, CPU, security patch"},
            {"label": "Battery Health & Status", "desc": "Current level, temperature, voltage, charge state"},
            {"label": "Display & Resolution", "desc": "Screen density, resolution, refresh rate"},
            {"label": "Network & IP Information", "desc": "Wi-Fi interface, internal IP, routing tables"},
            {"label": "Reboot Device Options", "desc": "Standard reboot, recovery, bootloader/fastboot"},
            {"label": "Back to Main Menu", "desc": "Return to main screen"},
        ]
        choice = run_interactive_menu(f"Device Info: {target}", "Hardware and system telemetry", options)
        if choice in (-1, 5):
            break
        elif choice == 0:
            print(f"\n{UIColors.BOLD}--- Hardware Specs ---{UIColors.RESET}")
            props = {
                "Model": ["shell", "getprop", "ro.product.model"],
                "Manufacturer": ["shell", "getprop", "ro.product.manufacturer"],
                "Brand": ["shell", "getprop", "ro.product.brand"],
                "Android Version": ["shell", "getprop", "ro.build.version.release"],
                "SDK API Level": ["shell", "getprop", "ro.build.version.sdk"],
                "Security Patch": ["shell", "getprop", "ro.build.version.security_patch"],
                "CPU ABI": ["shell", "getprop", "ro.product.cpu.abi"],
            }
            for k, cmd in props.items():
                val, _, _ = run_on_device(cmd, target)
                print(f"  {k:20}: {UIColors.BOLD}{val}{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 1:
            print(f"\n{UIColors.BOLD}--- Battery Telemetry ---{UIColors.RESET}")
            bat, _, _ = run_on_device(["shell", "dumpsys", "battery"], target)
            for line in bat.splitlines():
                if any(x in line for x in ("level", "status", "health", "temperature", "voltage")):
                    print(f"  {line.strip()}")
            press_enter_to_continue()

        elif choice == 2:
            print(f"\n{UIColors.BOLD}--- Display Metrics ---{UIColors.RESET}")
            wm_size, _, _ = run_on_device(["shell", "wm", "size"], target)
            wm_density, _, _ = run_on_device(["shell", "wm", "density"], target)
            print(f"  {wm_size}")
            print(f"  {wm_density}")
            press_enter_to_continue()

        elif choice == 3:
            print(f"\n{UIColors.BOLD}--- Network Interfaces ---{UIColors.RESET}")
            ip_info, _, _ = run_on_device(["shell", "ip", "-brief", "address"], target)
            print(ip_info)
            press_enter_to_continue()

        elif choice == 4:
            sub = [
                {"label": "Normal Reboot", "desc": "Restart system cleanly"},
                {"label": "Reboot to Recovery", "desc": "Reboot into TWRP/stock recovery"},
                {"label": "Reboot to Bootloader", "desc": "Reboot into Fastboot mode"},
                {"label": "Cancel", "desc": "Do not reboot"},
            ]
            c2 = run_interactive_menu("Reboot Device", "Choose target power mode:", sub)
            if c2 == 0:
                run_on_device(["reboot"], target)
                print(f"\n{UIColors.GREEN}[+] Reboot command sent.{UIColors.RESET}")
                press_enter_to_continue()
            elif c2 == 1:
                run_on_device(["reboot", "recovery"], target)
                press_enter_to_continue()
            elif c2 == 2:
                run_on_device(["reboot", "bootloader"], target)
                press_enter_to_continue()


# -------------------------------------------------------------
# Category 3: Application Manager
# -------------------------------------------------------------

def submenu_app_manager() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    while True:
        options = [
            {"label": "List User Installed Apps", "desc": "Display all 3rd-party installed packages"},
            {"label": "List System Apps", "desc": "Inspect pre-installed system packages"},
            {"label": "Install APK", "desc": "Install APK package from your computer"},
            {"label": "Uninstall Package", "desc": "Remove an app by its package name"},
            {"label": "Launch App", "desc": "Start an application's launcher activity"},
            {"label": "Force Stop App", "desc": "Kill running app process instantly"},
            {"label": "Clear App Storage / Cache", "desc": "Wipe user data and caches for an app"},
            {"label": "Back to Main Menu", "desc": "Return to main screen"},
        ]
        choice = run_interactive_menu(f"App Manager: {target}", "Manage device applications", options)
        if choice in (-1, 7):
            break
        elif choice == 0:
            out, _, _ = run_on_device(["shell", "pm", "list", "packages", "-3"], target)
            pkgs = sorted([p.replace("package:", "").strip() for p in out.splitlines() if p.strip()])
            print(f"\n{UIColors.BOLD}User Apps ({len(pkgs)} total):{UIColors.RESET}")
            for p in pkgs:
                print(f"  - {p}")
            press_enter_to_continue()

        elif choice == 1:
            out, _, _ = run_on_device(["shell", "pm", "list", "packages", "-s"], target)
            pkgs = sorted([p.replace("package:", "").strip() for p in out.splitlines() if p.strip()])
            print(f"\n{UIColors.BOLD}System Apps ({len(pkgs)} total, showing first 50):{UIColors.RESET}")
            for p in pkgs[:50]:
                print(f"  - {p}")
            if len(pkgs) > 50:
                print(f"  ... and {len(pkgs) - 50} more system apps.")
            press_enter_to_continue()

        elif choice == 2:
            apk = os.path.expanduser(input("\nEnter path to APK on PC: ").strip())
            if not os.path.isfile(apk):
                print(f"{UIColors.RED}[!] File not found: {apk}{UIColors.RESET}")
            else:
                print(f"[*] Installing {os.path.basename(apk)}...")
                out, err, _ = run_on_device(["install", "-r", apk], target)
                print(f"{out or err}")
            press_enter_to_continue()

        elif choice == 3:
            pkg = input("\nEnter exact package name to uninstall: ").strip()
            if pkg:
                out, err, _ = run_on_device(["uninstall", pkg], target)
                print(f"{out or err}")
            press_enter_to_continue()

        elif choice == 4:
            pkg = input("\nEnter package name to launch: ").strip()
            if pkg:
                run_on_device(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], target)
                print(f"{UIColors.GREEN}[+] Launch command dispatched for {pkg}.{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 5:
            pkg = input("\nEnter package name to force stop: ").strip()
            if pkg:
                run_on_device(["shell", "am", "force-stop", pkg], target)
                print(f"{UIColors.GREEN}[+] Stopped {pkg}.{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 6:
            pkg = input("\nEnter package name to clear data: ").strip()
            if pkg:
                out, err, _ = run_on_device(["shell", "pm", "clear", pkg], target)
                print(f"{out or err}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Category 4: File Operations
# -------------------------------------------------------------

def submenu_file_manager() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    while True:
        options = [
            {"label": "Push to Phone (PC -> Phone)", "desc": "Send a file or directory to /sdcard/Download/"},
            {"label": "Pull from Phone (Phone -> PC)", "desc": "Download a file or directory from the device"},
            {"label": "Browse /sdcard/ Storage", "desc": "View files in the device shared storage"},
            {"label": "Disk Space Usage", "desc": "Inspect partition capacities with df -h"},
            {"label": "Back to Main Menu", "desc": "Return to main screen"},
        ]
        choice = run_interactive_menu(f"Files: {target}", "Manage storage and transfer files", options)
        if choice in (-1, 4):
            break
        elif choice == 0:
            local = os.path.expanduser(input("\nEnter local path on PC: ").strip())
            if not os.path.exists(local):
                print(f"{UIColors.RED}[!] Local file not found.{UIColors.RESET}")
            else:
                dest = input("Enter destination on phone [default: /sdcard/Download/]: ").strip() or "/sdcard/Download/"
                print(f"[*] Pushing {local} -> {dest}...")
                out, err, _ = run_on_device(["push", local, dest], target)
                print(out or err)
            press_enter_to_continue()

        elif choice == 1:
            remote = input("\nEnter file path on phone (e.g. /sdcard/Download/document.pdf): ").strip()
            if remote:
                dest = input("Enter destination directory on PC [default: .]: ").strip() or "."
                print(f"[*] Pulling {remote} -> {dest}...")
                out, err, _ = run_on_device(["pull", remote, dest], target)
                print(out or err)
            press_enter_to_continue()

        elif choice == 2:
            path = input("\nEnter phone directory to list [default: /sdcard/]: ").strip() or "/sdcard/"
            out, _, _ = run_on_device(["shell", "ls", "-lh", path], target)
            print(f"\n{UIColors.BOLD}Listing for {path}:{UIColors.RESET}\n{out}")
            press_enter_to_continue()

        elif choice == 3:
            out, _, _ = run_on_device(["shell", "df", "-h", "/sdcard"], target)
            print(f"\n{out}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Category 5: Screen & Media Tools
# -------------------------------------------------------------

def submenu_screen_tools() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    while True:
        options = [
            {"label": "Take Screenshot", "desc": "Capture screen and save directly to current PC folder"},
            {"label": "Record Video Screen (MP4)", "desc": "Record phone screen activity for a set duration"},
            {"label": "Screen Mirroring (scrcpy)", "desc": "Launch low-latency mirror session if scrcpy is installed"},
            {"label": "Back to Main Menu", "desc": "Return to main screen"},
        ]
        choice = run_interactive_menu(f"Screen Tools: {target}", "Display and capture utilities", options)
        if choice in (-1, 3):
            break
        elif choice == 0:
            ts = int(time.time())
            r_path = f"/sdcard/screen_{ts}.png"
            l_path = f"./screenshot_{ts}.png"
            print("\n[*] Capturing screen...")
            run_on_device(["shell", "screencap", "-p", r_path], target)
            run_on_device(["pull", r_path, l_path], target)
            run_on_device(["shell", "rm", r_path], target)
            print(f"{UIColors.GREEN}[+] Screenshot saved to: {os.path.abspath(l_path)}{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 1:
            ts = int(time.time())
            r_path = f"/sdcard/record_{ts}.mp4"
            l_path = f"./screenrecord_{ts}.mp4"
            duration = input("\nEnter recording duration in seconds [10]: ").strip() or "10"
            print(f"\n{UIColors.YELLOW}[*] Recording screen for {duration} seconds... Interact with phone now.{UIColors.RESET}")
            run_on_device(["shell", "screenrecord", "--time-limit", duration, r_path], target)
            print(f"[*] Downloading {l_path}...")
            run_on_device(["pull", r_path, l_path], target)
            run_on_device(["shell", "rm", r_path], target)
            print(f"{UIColors.GREEN}[+] Screen recording saved to: {os.path.abspath(l_path)}{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 2:
            scrcpy_path = shutil.which("scrcpy")
            if scrcpy_path:
                print(f"\n{UIColors.GREEN}[*] Launching scrcpy for {target}...{UIColors.RESET}")
                subprocess.Popen([scrcpy_path, "-s", target])
            else:
                print(f"\n{UIColors.RED}[!] scrcpy not found.{UIColors.RESET} Install via: sudo apt install scrcpy")
            press_enter_to_continue()


# -------------------------------------------------------------
# Category 6: Terminal Shell & Diagnostics
# -------------------------------------------------------------

def submenu_diagnostics() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    while True:
        options = [
            {"label": "Interactive ADB Shell", "desc": "Drop directly into device Linux sh/bash prompt"},
            {"label": "Stream Real-time Logcat", "desc": "Live output of system and application logs"},
            {"label": "Dump Recent Crash Errors (*:E)", "desc": "Show error-level logs from logcat"},
            {"label": "Clear Device Logcat Buffer", "desc": "Clear old logs on device"},
            {"label": "Top Processes (top)", "desc": "View live CPU/memory usage of phone processes"},
            {"label": "Back to Main Menu", "desc": "Return to main screen"},
        ]
        choice = run_interactive_menu(f"Diagnostics: {target}", "Low-level system and process inspection", options)
        if choice in (-1, 5):
            break
        elif choice == 0:
            adb_path = find_adb()
            print(f"\n{UIColors.GREEN}[*] Spawning shell on {target}... (Type 'exit' to return){UIColors.RESET}\n")
            try:
                subprocess.run([adb_path, "-s", target, "shell"])
            except Exception as e:
                print(f"Shell error: {e}")
            press_enter_to_continue()

        elif choice == 1:
            adb_path = find_adb()
            filter_tag = input("\nFilter tag/keyword (leave blank for all): ").strip()
            print(f"{UIColors.YELLOW}[*] Streaming logcat... Press Ctrl+C to stop.{UIColors.RESET}\n")
            cmd = [adb_path, "-s", target, "logcat", "-v", "time"]
            if filter_tag:
                cmd.extend(["-s", filter_tag])
            try:
                subprocess.run(cmd)
            except KeyboardInterrupt:
                print("\n[*] Stopped logcat stream.")
            press_enter_to_continue()

        elif choice == 2:
            print("\n[*] Fetching recent crash logs...")
            out, _, _ = run_on_device(["logcat", "-d", "*:E"], target)
            lines = out.splitlines()
            print(f"\n{UIColors.BOLD}Last 30 Error Logs:{UIColors.RESET}")
            for l in lines[-30:]:
                print(f"  {UIColors.RED}{l}{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 3:
            run_on_device(["logcat", "-c"], target)
            print(f"\n{UIColors.GREEN}[+] Logcat buffer cleared.{UIColors.RESET}")
            press_enter_to_continue()

        elif choice == 4:
            out, _, _ = run_on_device(["shell", "top", "-n", "1", "-b"], target)
            lines = out.splitlines()
            print(f"\n{UIColors.BOLD}Top 25 Processes:{UIColors.RESET}")
            for l in lines[:25]:
                print(f"  {l}")
            press_enter_to_continue()


# -------------------------------------------------------------
# Main Arrow-Key Dashboard
# -------------------------------------------------------------

def main_dashboard() -> None:
    adb_path = find_adb()
    if not adb_path:
        print(f"{UIColors.RED}[!] 'adb' executable not found on this computer.{UIColors.RESET}")
        print("Please install Android SDK platform-tools or add adb to PATH.")
        sys.exit(1)

    selected_index = 0
    while True:
        devices = get_connected_devices()
        active = [d for d in devices if d["status"] == "device"]
        if active:
            status = f"{UIColors.GREEN}● {len(active)} Device(s) Online: {', '.join(d['id'] for d in active)}{UIColors.RESET}"
        else:
            status = f"{UIColors.YELLOW}○ No Devices Connected (Select Wireless Debugging below){UIColors.RESET}"

        main_options = [
            {"label": "Wireless Debugging", "desc": "Auto-scan Wi-Fi, pair with code, and connect"},
            {"label": "Device & Hardware Telemetry", "desc": "Specs, battery health, display, network, reboot"},
            {"label": "Application Manager", "desc": "Install, uninstall, launch, freeze, clear apps"},
            {"label": "File Manager & Transfer", "desc": "Push/pull files, browse internal storage"},
            {"label": "Screen Capture & Recording", "desc": "Instant screenshots, screenrecord, scrcpy mirror"},
            {"label": "Terminal Shell & Diagnostics", "desc": "Interactive shell, logcat stream, process top"},
            {"label": "Restart ADB Server Daemon", "desc": "Kill and restart local ADB server process"},
            {"label": "Exit", "desc": "Close adblab"},
        ]

        choice = run_interactive_menu("adblab", status, main_options, selected_idx=selected_index)
        if choice in (-1, 7):
            print(f"\n{UIColors.DIM}Exiting adblab.{UIColors.RESET}")
            break

        selected_index = choice
        if choice == 0:
            submenu_wireless()
        elif choice == 1:
            submenu_device_info()
        elif choice == 2:
            submenu_app_manager()
        elif choice == 3:
            submenu_file_manager()
        elif choice == 4:
            submenu_screen_tools()
        elif choice == 5:
            submenu_diagnostics()
        elif choice == 6:
            print(f"\n{UIColors.YELLOW}[*] Restarting ADB server...{UIColors.RESET}")
            run_adb(["kill-server"])
            time.sleep(1)
            run_adb(["start-server"])
            print(f"{UIColors.GREEN}[+] ADB daemon restarted successfully.{UIColors.RESET}")
            press_enter_to_continue()


def cli_main() -> None:
    import argparse
    parser = argparse.ArgumentParser(
        prog="adblab",
        description="Arrow-key driven Android Debug Bridge (ADB) suite."
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")
    subparsers.add_parser("menu", help="Launch interactive menu (default)")
    subparsers.add_parser("scan", help="Scan local network for wireless debugging broadcasts")
    subparsers.add_parser("status", help="List active ADB devices and their state")

    args = parser.parse_args()

    if not args.command or args.command == "menu":
        main_dashboard()
        return

    if args.command == "scan":
        print("[*] Scanning local network for wireless ADB broadcasts...")
        c_devs, p_devs = scan_mdns()
        for d in c_devs:
            print(f"  [Connect] {d['name']:30} {d['addr']}")
        for d in p_devs:
            print(f"  [Pairing] {d['name']:30} {d['addr']}")

    elif args.command == "status":
        devs = get_connected_devices()
        for d in devs:
            print(f"  - {d['id']:25} {d['status']:12} {d['details']}")


if __name__ == "__main__":
    cli_main()
