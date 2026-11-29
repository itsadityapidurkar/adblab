"""
Interactive menu-driven laboratory for Android Debug Bridge (ADB).
Provides categorized options for wireless debugging, device management,
app manager, file operations, screen tools, and logcat diagnostics.
"""

from __future__ import annotations
import os
import sys
import time
import subprocess
from typing import Dict, List, Tuple

from adblab.adb import find_adb, run_adb


class Colors:
    ENABLED = sys.stdout.isatty() and (os.name != "nt" or "WT_SESSION" in os.environ or "TERM" in os.environ)
    CYAN = "\033[96m" if ENABLED else ""
    GREEN = "\033[92m" if ENABLED else ""
    YELLOW = "\033[93m" if ENABLED else ""
    RED = "\033[91m" if ENABLED else ""
    BOLD = "\033[1m" if ENABLED else ""
    DIM = "\033[2m" if ENABLED else ""
    RESET = "\033[0m" if ENABLED else ""


def clear_screen() -> None:
    """Clear terminal screen cleanly across OSes."""
    os.system("cls" if os.name == "nt" else "clear")


def press_enter_to_continue() -> None:
    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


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
    """If multiple devices are connected, prompt user to select one."""
    devices = [d for d in get_connected_devices() if d["status"] == "device"]
    if not devices:
        print(f"{Colors.RED}[!] No authorized Android devices connected.{Colors.RESET}")
        return None
    if len(devices) == 1:
        return devices[0]["id"]

    print(f"\n{Colors.BOLD}Multiple devices connected. Select target:{Colors.RESET}")
    for idx, d in enumerate(devices, 1):
        print(f"  [{idx}] {d['id']:22} {d['details']}")
    choice = input(f"Select device [1-{len(devices)}]: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(devices):
        return devices[int(choice) - 1]["id"]
    return None


def run_on_device(cmd_args: list[str], target_device: str | None = None) -> tuple[str, str, int]:
    """Run an ADB command, optionally targeted at a specific device ID."""
    prefix = ["-s", target_device] if target_device else []
    return run_adb(prefix + cmd_args)


# -------------------------------------------------------------
# Module 1: Wireless Debugging & Pairing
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


def do_pair(pair_target: str, default_code: str | None = None) -> bool:
    print(f"\n{Colors.BOLD}Phone Pairing Wizard{Colors.RESET}")
    print(f"{Colors.CYAN}1. On your phone, keep the 'Pair device with pairing code' popup OPEN.{Colors.RESET}")
    print(f"{Colors.CYAN}2. Enter the 6-digit Wi-Fi pairing code displayed on your phone.{Colors.RESET}\n")

    code = default_code or input(f"{Colors.YELLOW}Enter 6-digit pairing code: {Colors.RESET}").strip()
    if not code:
        print(f"{Colors.RED}Pairing cancelled: no code entered.{Colors.RESET}")
        return False

    print(f"[*] Sending pairing request to {pair_target}...")
    out, err, _ = run_adb(["pair", pair_target, code], timeout=15)
    resp = out or err
    print(f"    {resp}")

    if "successfully paired" in resp.lower():
        print(f"{Colors.GREEN}[+] Pairing successful!{Colors.RESET}")
        return True
    else:
        print(f"{Colors.RED}[-] Pairing failed: {resp}{Colors.RESET}")
        return False


def menu_wireless_connect() -> None:
    print(f"\n{Colors.BOLD}{Colors.CYAN}--- Wireless Debugging Auto-Connect & Pairing ---{Colors.RESET}\n")
    print(f"[*] Scanning local Wi-Fi for Android Wireless Debugging...")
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
        print(f"\n{Colors.RED}[!] No wireless Android devices detected on this Wi-Fi network.{Colors.RESET}")
        print(f"\n{Colors.YELLOW}Checklist:{Colors.RESET}")
        print("  1. Make sure phone and PC are on the same Wi-Fi subnet.")
        print("  2. Turn ON 'Wireless debugging' in Developer options.")
        print("  3. For first-time pairing, tap 'Pair device with pairing code'.")
        press_enter_to_continue()
        return

    ip_list = list(devices_by_ip.keys())
    print(f"\n{Colors.BOLD}Found {len(ip_list)} device(s) on Wi-Fi:{Colors.RESET}")
    for idx, ip in enumerate(ip_list, 1):
        info = devices_by_ip[ip]
        name = (info.get("connect") or info.get("pair") or {}).get("name", "Android Device")
        status_tags = []
        if "connect" in info:
            status_tags.append(f"{Colors.GREEN}Ready to connect ({info['connect']['port']}){Colors.RESET}")
        if "pair" in info:
            status_tags.append(f"{Colors.YELLOW}Pairing Mode Open ({info['pair']['port']}){Colors.RESET}")

        tags_str = " | ".join(status_tags)
        print(f"  [{idx}] {Colors.BOLD}{ip}{Colors.RESET} ({name}) -> {tags_str}")

    selected_ip = None
    if len(ip_list) == 1:
        choice = input(f"\nSelect device [1] (Press Enter for default): ").strip()
        selected_ip = ip_list[0] if choice in ("", "1") else (
            ip_list[int(choice) - 1] if choice.isdigit() and 1 <= int(choice) <= len(ip_list) else None
        )
    else:
        choice = input(f"\nSelect device number [1-{len(ip_list)}]: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(ip_list):
            selected_ip = ip_list[int(choice) - 1]

    if not selected_ip:
        print(f"{Colors.RED}Invalid selection.{Colors.RESET}")
        press_enter_to_continue()
        return

    dev_data = devices_by_ip[selected_ip]

    if "connect" in dev_data:
        target_addr = dev_data["connect"]["addr"]
        print(f"\n[*] Attempting direct connection to {target_addr}...")
        success, msg = try_connect(target_addr)
        if success:
            print(f"{Colors.GREEN}[+] {msg}{Colors.RESET}")
            print(f"{Colors.GREEN}[+] Device connected successfully over Wi-Fi!{Colors.RESET}")
            press_enter_to_continue()
            return
        else:
            print(f"{Colors.YELLOW}[!] Direct connection failed: {msg}{Colors.RESET}")
            print(f"{Colors.YELLOW}[!] Device is not paired with this PC yet.{Colors.RESET}")

    pair_addr = None
    if "pair" in dev_data:
        pair_addr = dev_data["pair"]["addr"]
    else:
        print(f"\n{Colors.CYAN}[*] Please open 'Pair device with pairing code' on your phone now.{Colors.RESET}")
        for _ in range(5):
            time.sleep(1)
            _, new_pairs = scan_mdns()
            matched = [p for p in new_pairs if p["ip"] == selected_ip]
            if matched:
                pair_addr = matched[0]["addr"]
                print(f"{Colors.GREEN}[+] Detected pairing screen at {pair_addr}!{Colors.RESET}")
                break

    if not pair_addr:
        manual_port = input(f"Enter the 5-digit port shown on your phone pairing popup: ").strip()
        if manual_port:
            pair_addr = f"{selected_ip}:{manual_port}"

    if pair_addr:
        paired = do_pair(pair_addr)
        if paired:
            print(f"\n[*] Waiting for connect service...")
            time.sleep(1.5)
            c_devs, _ = scan_mdns()
            c_target = [d for d in c_devs if d["ip"] == selected_ip]

            if c_target:
                connect_addr = c_target[0]["addr"]
            else:
                manual_c = input(f"Enter IP:Port shown under main 'Wireless debugging' header: ").strip()
                connect_addr = manual_c if ":" in manual_c else f"{selected_ip}:{manual_c}"

            print(f"[*] Connecting to {connect_addr}...")
            s, m = try_connect(connect_addr)
            if s:
                print(f"{Colors.GREEN}[+] {m}{Colors.RESET}")
                print(f"{Colors.GREEN}[+] Wireless debugging session established!{Colors.RESET}")
            else:
                print(f"{Colors.RED}[-] {m}{Colors.RESET}")
    else:
        print(f"{Colors.RED}Pairing cancelled or timed out.{Colors.RESET}")
    press_enter_to_continue()


# -------------------------------------------------------------
# Module 2: Device Information & Health
# -------------------------------------------------------------

def menu_device_info() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    print(f"\n{Colors.BOLD}{Colors.CYAN}--- Device Telemetry & Specs ---{Colors.RESET}")
    props = {
        "Model": ["shell", "getprop", "ro.product.model"],
        "Manufacturer": ["shell", "getprop", "ro.product.manufacturer"],
        "Brand": ["shell", "getprop", "ro.product.brand"],
        "Android Version": ["shell", "getprop", "ro.build.version.release"],
        "SDK API Level": ["shell", "getprop", "ro.build.version.sdk"],
        "Security Patch": ["shell", "getprop", "ro.build.version.security_patch"],
        "CPU Architecture": ["shell", "getprop", "ro.product.cpu.abi"],
    }
    for label, cmd in props.items():
        val, _, _ = run_on_device(cmd, target)
        print(f"  {label:20}: {Colors.BOLD}{val}{Colors.RESET}")

    # Battery
    battery, _, _ = run_on_device(["shell", "dumpsys", "battery"], target)
    level = "Unknown"
    for line in battery.splitlines():
        if "level:" in line:
            level = line.split(":")[-1].strip() + "%"
        if "status:" in line:
            status_code = line.split(":")[-1].strip()
            # 2: charging, 3: discharging
            status_text = "Charging" if status_code == "2" else "Discharging"
    print(f"  {'Battery Level':20}: {Colors.GREEN}{level}{Colors.RESET} ({status_text})")

    # IP Addresses
    ip_out, _, _ = run_on_device(["shell", "ip", "route"], target)
    for line in ip_out.splitlines():
        if "src" in line:
            parts = line.split()
            src_idx = parts.index("src") + 1
            if src_idx < len(parts):
                print(f"  {'Device LAN IP':20}: {Colors.CYAN}{parts[src_idx]}{Colors.RESET}")
                break

    press_enter_to_continue()


# -------------------------------------------------------------
# Module 3: Screen Tools (Screenshot & Screen Record)
# -------------------------------------------------------------

def menu_screen_tools() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    print(f"\n{Colors.BOLD}{Colors.CYAN}--- Screen Capture & Mirroring ---{Colors.RESET}")
    print("  [1] Take Screenshot (Save to PC)")
    print("  [2] Record Screen (MP4)")
    print("  [3] Launch scrcpy (Screen Mirroring, if installed)")
    print("  [0] Back to Main Menu")

    choice = input("\nSelect option: ").strip()
    timestamp = int(time.time())

    if choice == "1":
        phone_path = f"/sdcard/screenshot_{timestamp}.png"
        local_path = f"./screenshot_{timestamp}.png"
        print(f"[*] Capturing screen on device...")
        run_on_device(["shell", "screencap", "-p", phone_path], target)
        print(f"[*] Downloading to {local_path}...")
        run_on_device(["pull", phone_path, local_path], target)
        run_on_device(["shell", "rm", phone_path], target)
        print(f"{Colors.GREEN}[+] Screenshot saved to: {os.path.abspath(local_path)}{Colors.RESET}")

    elif choice == "2":
        phone_path = f"/sdcard/screenrecord_{timestamp}.mp4"
        local_path = f"./screenrecord_{timestamp}.mp4"
        seconds = input("Recording duration in seconds (default: 10, max: 180): ").strip()
        seconds = seconds if seconds.isdigit() and 1 <= int(seconds) <= 180 else "10"
        print(f"{Colors.YELLOW}[*] Recording screen for {seconds} seconds... (interact with phone now){Colors.RESET}")
        run_on_device(["shell", "screenrecord", "--time-limit", seconds, phone_path], target)
        print(f"[*] Downloading recording to {local_path}...")
        run_on_device(["pull", phone_path, local_path], target)
        run_on_device(["shell", "rm", phone_path], target)
        print(f"{Colors.GREEN}[+] Video recording saved to: {os.path.abspath(local_path)}{Colors.RESET}")

    elif choice == "3":
        scrcpy_bin = shutil_which("scrcpy")
        if scrcpy_bin:
            print(f"[*] Launching scrcpy for device {target}...")
            subprocess.Popen([scrcpy_bin, "-s", target])
        else:
            print(f"{Colors.RED}[!] 'scrcpy' is not installed on this PC.{Colors.RESET}")
            print("Install via: sudo apt install scrcpy (Linux) or brew install scrcpy (Mac)")

    press_enter_to_continue()


# -------------------------------------------------------------
# Module 4: Application Manager
# -------------------------------------------------------------

def menu_app_manager() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    print(f"\n{Colors.BOLD}{Colors.CYAN}--- Application Manager ---{Colors.RESET}")
    print("  [1] List 3rd-Party Installed Apps")
    print("  [2] Install APK to device")
    print("  [3] Uninstall App (by package name)")
    print("  [4] Launch App (by package name)")
    print("  [5] Force Stop App (by package name)")
    print("  [6] Clear App Data / Cache")
    print("  [0] Back to Main Menu")

    choice = input("\nSelect option: ").strip()

    if choice == "1":
        out, _, _ = run_on_device(["shell", "pm", "list", "packages", "-3"], target)
        pkgs = [p.replace("package:", "").strip() for p in out.splitlines() if p.strip()]
        print(f"\n{Colors.BOLD}Found {len(pkgs)} user-installed package(s):{Colors.RESET}")
        for p in sorted(pkgs)[:40]:
            print(f"  - {p}")
        if len(pkgs) > 40:
            print(f"  ... and {len(pkgs) - 40} more packages.")

    elif choice == "2":
        apk_path = input("Enter path to APK file on PC: ").strip()
        apk_path = os.path.expanduser(apk_path)
        if not os.path.isfile(apk_path):
            print(f"{Colors.RED}[!] File not found: {apk_path}{Colors.RESET}")
        else:
            print(f"[*] Installing {os.path.basename(apk_path)}...")
            out, err, _ = run_on_device(["install", "-r", apk_path], target)
            print(out or err)

    elif choice == "3":
        pkg = input("Enter exact package name to uninstall (e.g. com.example.app): ").strip()
        if pkg:
            confirm = input(f"Are you sure you want to uninstall {pkg}? [y/N]: ").strip().lower()
            if confirm in ("y", "yes"):
                out, err, _ = run_on_device(["uninstall", pkg], target)
                print(out or err)

    elif choice == "4":
        pkg = input("Enter package name to launch: ").strip()
        if pkg:
            print(f"[*] Launching {pkg}...")
            out, err, _ = run_on_device(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], target)
            print("Launch command dispatched.")

    elif choice == "5":
        pkg = input("Enter package name to force stop: ").strip()
        if pkg:
            run_on_device(["shell", "am", "force-stop", pkg], target)
            print(f"{Colors.GREEN}[+] Force stopped {pkg}{Colors.RESET}")

    elif choice == "6":
        pkg = input("Enter package name to clear data: ").strip()
        if pkg:
            out, err, _ = run_on_device(["shell", "pm", "clear", pkg], target)
            print(out or err)

    press_enter_to_continue()


# -------------------------------------------------------------
# Module 5: File Operations (Push / Pull)
# -------------------------------------------------------------

def menu_file_manager() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    print(f"\n{Colors.BOLD}{Colors.CYAN}--- File Operations ---{Colors.RESET}")
    print("  [1] Push file/folder from PC -> Phone")
    print("  [2] Pull file/folder from Phone -> PC")
    print("  [3] Explore /sdcard/ on device")
    print("  [0] Back to Main Menu")

    choice = input("\nSelect option: ").strip()

    if choice == "1":
        local = os.path.expanduser(input("Enter local file/folder path on PC: ").strip())
        if not os.path.exists(local):
            print(f"{Colors.RED}[!] Local path does not exist.{Colors.RESET}")
        else:
            remote = input("Enter destination path on phone [default: /sdcard/Download/]: ").strip() or "/sdcard/Download/"
            print(f"[*] Pushing {local} -> {remote}...")
            out, err, _ = run_on_device(["push", local, remote], target)
            print(out or err)

    elif choice == "2":
        remote = input("Enter path on phone (e.g. /sdcard/Download/file.pdf): ").strip()
        if remote:
            local = os.path.expanduser(input("Enter destination directory on PC [default: .]: ").strip() or ".")
            print(f"[*] Pulling {remote} -> {local}...")
            out, err, _ = run_on_device(["pull", remote, local], target)
            print(out or err)

    elif choice == "3":
        path = input("Enter phone directory to list [default: /sdcard/]: ").strip() or "/sdcard/"
        out, _, _ = run_on_device(["shell", "ls", "-lh", path], target)
        print(f"\n{Colors.BOLD}Listing for {path}:{Colors.RESET}\n{out}")

    press_enter_to_continue()


# -------------------------------------------------------------
# Module 6: Interactive ADB Shell
# -------------------------------------------------------------

def menu_interactive_shell() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    adb_path = find_adb()
    if not adb_path:
        print("ADB not found.")
        press_enter_to_continue()
        return

    print(f"\n{Colors.GREEN}[*] Spawning interactive ADB shell on {target}... (Type 'exit' to return){Colors.RESET}\n")
    prefix = [adb_path, "-s", target, "shell"]
    try:
        subprocess.run(prefix)
    except Exception as e:
        print(f"Shell error: {e}")
    press_enter_to_continue()


# -------------------------------------------------------------
# Module 7: Logcat & Realtime Diagnostics
# -------------------------------------------------------------

def menu_logcat() -> None:
    target = select_target_device()
    if not target:
        press_enter_to_continue()
        return

    print(f"\n{Colors.BOLD}{Colors.CYAN}--- Logcat & Diagnostics ---{Colors.RESET}")
    print("  [1] Stream Real-time Logcat (Ctrl+C to stop)")
    print("  [2] Dump Crash / Error Logs (logcat -d *:E)")
    print("  [3] Clear Device Logcat Buffer (logcat -c)")
    print("  [0] Back to Main Menu")

    choice = input("\nSelect option: ").strip()

    if choice == "1":
        filter_str = input("Filter tag or keyword (leave empty for all): ").strip()
        print(f"{Colors.YELLOW}[*] Streaming logcat... Press Ctrl+C to exit.{Colors.RESET}\n")
        adb_path = find_adb()
        cmd = [adb_path, "-s", target, "logcat", "-v", "time"]
        if filter_str:
            cmd.extend(["-s", filter_str])
        try:
            subprocess.run(cmd)
        except KeyboardInterrupt:
            print("\n[*] Logcat stopped.")

    elif choice == "2":
        print(f"\n[*] Fetching recent error logs...")
        out, _, _ = run_on_device(["logcat", "-d", "*:E"], target)
        lines = out.splitlines()
        print(f"\n{Colors.BOLD}Last 30 Error Logs:{Colors.RESET}")
        for l in lines[-30:]:
            print(f"  {Colors.RED}{l}{Colors.RESET}")

    elif choice == "3":
        run_on_device(["logcat", "-c"], target)
        print(f"{Colors.GREEN}[+] Logcat buffer cleared successfully.{Colors.RESET}")

    press_enter_to_continue()


# -------------------------------------------------------------
# Module 8: Server & Connection Reset
# -------------------------------------------------------------

def menu_reset_adb() -> None:
    print(f"\n{Colors.BOLD}{Colors.YELLOW}[*] Restarting ADB server and clearing daemon locks...{Colors.RESET}")
    run_adb(["kill-server"])
    time.sleep(1)
    run_adb(["start-server"])
    print(f"{Colors.GREEN}[+] ADB server restarted successfully.{Colors.RESET}")
    press_enter_to_continue()


# -------------------------------------------------------------
# Main Interactive Dashboard
# -------------------------------------------------------------

def shutil_which(name: str) -> str | None:
    import shutil
    return shutil.which(name)


def main_dashboard() -> None:
    adb_path = find_adb()
    if not adb_path:
        print(f"{Colors.RED}[!] Error: 'adb' binary not found.{Colors.RESET}")
        print("Please install Android platform-tools or add adb to your system PATH.")
        sys.exit(1)

    while True:
        clear_screen()
        # Header banner
        print(f"{Colors.BOLD}{Colors.CYAN}╔════════════════════════════════════════════════════════════════════╗{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}║                    adblab: Android Diagnostics Hub                 ║{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}╚════════════════════════════════════════════════════════════════════╝{Colors.RESET}")

        # Quick Status Bar
        devices = get_connected_devices()
        active = [d for d in devices if d["status"] == "device"]
        unauth = [d for d in devices if d["status"] == "unauthorized"]

        if active:
            status_text = f"{Colors.GREEN}{len(active)} Device(s) Online: {', '.join(d['id'] for d in active)}{Colors.RESET}"
        elif unauth:
            status_text = f"{Colors.YELLOW}{len(unauth)} Device(s) Unauthorized (check phone popup){Colors.RESET}"
        else:
            status_text = f"{Colors.RED}No Devices Connected (Select [1] for Wireless Connect){Colors.RESET}"

        print(f"\n{Colors.BOLD}Status:{Colors.RESET} {status_text}\n")

        print(f"{Colors.BOLD}WIRELESS & NETWORKING{Colors.RESET}")
        print(f"  {Colors.BOLD}[1]{Colors.RESET} Wireless Debugging Auto-Connect & Pairing")
        print(f"  {Colors.BOLD}[2]{Colors.RESET} Switch USB Phone to TCP/IP Mode (adb tcpip 5555)")
        print(f"  {Colors.BOLD}[3]{Colors.RESET} Disconnect Wireless Devices")

        print(f"\n{Colors.BOLD}DEVICE OPERATIONS{Colors.RESET}")
        print(f"  {Colors.BOLD}[4]{Colors.RESET} Device Specs, Battery & Hardware Telemetry")
        print(f"  {Colors.BOLD}[5]{Colors.RESET} Application Manager (List, Install, Uninstall, Freeze)")
        print(f"  {Colors.BOLD}[6]{Colors.RESET} File Manager (Push & Pull Files)")
        print(f"  {Colors.BOLD}[7]{Colors.RESET} Screen Capture & Screen Recording (MP4)")

        print(f"\n{Colors.BOLD}TERMINAL & DIAGNOSTICS{Colors.RESET}")
        print(f"  {Colors.BOLD}[8]{Colors.RESET} Spawn Interactive Device Shell")
        print(f"  {Colors.BOLD}[9]{Colors.RESET} Logcat Stream & Crash Dumps")
        print(f"  {Colors.BOLD}[10]{Colors.RESET} Restart ADB Server Daemon")

        print(f"\n  {Colors.RED}[0] Exit{Colors.RESET}")

        choice = input(f"\n{Colors.CYAN}adblab > {Colors.RESET}").strip()

        if choice == "0":
            print(f"\n{Colors.DIM}Exiting adblab. Goodbye!{Colors.RESET}")
            sys.exit(0)
        elif choice == "1":
            menu_wireless_connect()
        elif choice == "2":
            port = input("Enter TCP port [default: 5555]: ").strip() or "5555"
            out, err, _ = run_adb(["tcpip", port])
            print(out or err)
            press_enter_to_continue()
        elif choice == "3":
            out, err, _ = run_adb(["disconnect"])
            print(out or err)
            press_enter_to_continue()
        elif choice == "4":
            menu_device_info()
        elif choice == "5":
            menu_app_manager()
        elif choice == "6":
            menu_file_manager()
        elif choice == "7":
            menu_screen_tools()
        elif choice == "8":
            menu_interactive_shell()
        elif choice == "9":
            menu_logcat()
        elif choice == "10":
            menu_reset_adb()
        else:
            print(f"{Colors.RED}Invalid option selected.{Colors.RESET}")
            time.sleep(0.8)


def cli_main() -> None:
    import argparse
    parser = argparse.ArgumentParser(
        prog="adblab",
        description="All-in-one Android Debug Bridge (ADB) toolkit for wireless debugging and device management."
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    subparsers.add_parser("menu", help="Launch the full interactive menu dashboard (default)")
    subparsers.add_parser("scan", help="Scan local network for wireless debugging broadcasts")
    subparsers.add_parser("status", help="List active ADB devices and their state")
    
    tcpip_p = subparsers.add_parser("tcpip", help="Switch USB-connected phone to Wi-Fi mode")
    tcpip_p.add_argument("port", nargs="?", default="5555", help="Port to listen on (default: 5555)")

    pair_p = subparsers.add_parser("pair", help="Pair device with code")
    pair_p.add_argument("target", help="IP:Port displayed on pairing screen")
    pair_p.add_argument("code", nargs="?", default=None, help="6-digit pairing code")

    conn_p = subparsers.add_parser("connect", help="Connect directly to IP:Port")
    conn_p.add_argument("target", help="IP:Port to connect")

    args = parser.parse_args()

    if not args.command or args.command == "menu":
        main_dashboard()
        return

    if args.command == "scan":
        print("[*] Scanning local network for wireless ADB broadcasts...")
        connect_devs, pair_devs = scan_mdns()
        if not connect_devs and not pair_devs:
            print("[-] No wireless ADB services found.")
        else:
            for d in connect_devs:
                print(f"  [Connect] {d['name']:30} {d['addr']}")
            for d in pair_devs:
                print(f"  [Pairing] {d['name']:30} {d['addr']}")

    elif args.command == "status":
        devices = get_connected_devices()
        if not devices:
            print("[-] No devices currently connected.")
        else:
            print("[+] Connected devices:")
            for d in devices:
                print(f"  - {d['id']:25} {d['status']:12} {d['details']}")

    elif args.command == "tcpip":
        out, err, _ = run_adb(["tcpip", args.port])
        print(out or err)

    elif args.command == "pair":
        do_pair(args.target, default_code=args.code)

    elif args.command == "connect":
        s, m = try_connect(args.target)
        print(m)


if __name__ == "__main__":
    cli_main()
