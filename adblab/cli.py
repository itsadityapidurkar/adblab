"""
Interactive wireless ADB connection and pairing manager.
"""

from __future__ import annotations
import argparse
import os
import sys
import time
from typing import Dict, List, Tuple

from adblab.adb import find_adb, run_adb


class Colors:
    """Terminal colors with auto-disable on Windows legacy consoles or non-TTY."""
    ENABLED = sys.stdout.isatty() and (os.name != "nt" or "WT_SESSION" in os.environ or "TERM" in os.environ)
    CYAN = "\033[96m" if ENABLED else ""
    GREEN = "\033[92m" if ENABLED else ""
    YELLOW = "\033[93m" if ENABLED else ""
    RED = "\033[91m" if ENABLED else ""
    BOLD = "\033[1m" if ENABLED else ""
    RESET = "\033[0m" if ENABLED else ""


def get_connected_devices() -> List[dict]:
    """Retrieve list of currently connected ADB devices."""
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


def scan_mdns() -> Tuple[List[dict], List[dict]]:
    """Scan local network for connect and pairing mDNS services."""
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
    """Attempt connecting to an Android device over TCP."""
    out, err, _ = run_adb(["connect", addr], timeout=8)
    msg = out or err
    if "connected to" in msg.lower() and "cannot" not in msg.lower() and "failed" not in msg.lower():
        return True, msg
    return False, msg


def do_pair(pair_target: str, default_code: str | None = None) -> bool:
    """Pair a device given its pairing address and 6-digit code."""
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


def interactive_flow() -> None:
    """Main interactive menu flow for adbtools."""
    adb_path = find_adb()
    if not adb_path:
        print(f"{Colors.RED}[!] Error: 'adb' binary not found.{Colors.RESET}")
        print("Please install Android platform-tools or add adb to your system PATH.")
        sys.exit(1)

    print(f"{Colors.BOLD}{Colors.CYAN}=================================================={Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}       adbtools: Wireless Debugging Manager       {Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}=================================================={Colors.RESET}\n")

    # 1. Check existing connection
    connected = get_connected_devices()
    active = [d for d in connected if d["status"] == "device"]
    if active:
        print(f"{Colors.GREEN}[+] Already connected to:{Colors.RESET}")
        for d in active:
            print(f"    - {d['id']} ({d['details']})")
        choice = input(f"\nConnect to another device? [y/N]: ").strip().lower()
        if choice not in ("y", "yes"):
            return

    # 2. Scanning network
    print(f"[*] Scanning local Wi-Fi for Android Wireless Debugging...")
    connect_devs, pair_devs = scan_mdns()

    if not connect_devs and not pair_devs:
        time.sleep(1.2)
        connect_devs, pair_devs = scan_mdns()

    # Group devices by IP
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
        return

    # 3. Interactive Menu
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
        print(f"{Colors.RED}Invalid selection. Exiting.{Colors.RESET}")
        return

    dev_data = devices_by_ip[selected_ip]

    # 4. Attempt direct connect first if connect service was discovered
    if "connect" in dev_data:
        target_addr = dev_data["connect"]["addr"]
        print(f"\n[*] Attempting direct connection to {target_addr}...")
        success, msg = try_connect(target_addr)
        if success:
            print(f"{Colors.GREEN}[+] {msg}{Colors.RESET}")
            print(f"{Colors.GREEN}[+] Device connected successfully over Wi-Fi!{Colors.RESET}")
            return
        else:
            print(f"{Colors.YELLOW}[!] Direct connection failed: {msg}{Colors.RESET}")
            print(f"{Colors.YELLOW}[!] Device is not paired with this PC yet.{Colors.RESET}")

    # 5. Pairing workflow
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
        print(f"\n{Colors.YELLOW}Could not auto-detect pairing port.{Colors.RESET}")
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


def cli_main() -> None:
    """CLI entrypoint supporting subcommands and direct invocation."""
    parser = argparse.ArgumentParser(
        prog="adblab",
        description="All-in-one Android Debug Bridge (ADB) toolkit for wireless debugging and device management."
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Subcommand: scan
    subparsers.add_parser("scan", help="Scan local network for wireless debugging broadcasts")

    # Subcommand: status
    subparsers.add_parser("status", help="List active ADB devices and their state")

    # Subcommand: tcpip
    tcpip_p = subparsers.add_parser("tcpip", help="Switch USB-connected phone to Wi-Fi mode")
    tcpip_p.add_argument("port", nargs="?", default="5555", help="Port to listen on (default: 5555)")

    # Subcommand: pair
    pair_p = subparsers.add_parser("pair", help="Pair device with code")
    pair_p.add_argument("target", help="IP:Port displayed on pairing screen")
    pair_p.add_argument("code", nargs="?", default=None, help="6-digit pairing code")

    # Subcommand: connect
    conn_p = subparsers.add_parser("connect", help="Connect directly to IP:Port")
    conn_p.add_argument("target", help="IP:Port to connect")

    args = parser.parse_args()

    if not args.command:
        # Default: full interactive wizard
        interactive_flow()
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
