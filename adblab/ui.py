"""
Interactive keyboard navigation and modern neo-minimalist styling for adblab.
Features hairline dividers, category grouping, subtle glyphs, and arrow-key controls.
"""

from __future__ import annotations
import sys
import os

try:
    import msvcrt
except ImportError:
    msvcrt = None

try:
    import termios
    import tty
except ImportError:
    termios = None
    tty = None


def read_key() -> str:
    """Read single keypress including arrow keys without requiring Enter."""
    if msvcrt:
        ch = msvcrt.getch()
        if ch in (b"\x00", b"\xe0"):
            ch2 = msvcrt.getch()
            mapping = {b"H": "UP", b"P": "DOWN", b"M": "RIGHT", b"K": "LEFT"}
            return mapping.get(ch2, "")
        if ch in (b"\r", b"\n"):
            return "ENTER"
        if ch == b"\x1b":
            return "ESC"
        if ch == b"\x03":
            return "CTRL_C"
        try:
            return ch.decode("utf-8")
        except UnicodeDecodeError:
            return ""
    elif termios and tty:
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                ch2 = sys.stdin.read(1)
                if ch2 == "[":
                    ch3 = sys.stdin.read(1)
                    mapping = {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT"}
                    return mapping.get(ch3, "")
                elif ch2 in ("\r", "\n", ""):
                    return "ESC"
                return "ESC"
            elif ch in ("\r", "\n"):
                return "ENTER"
            elif ch == "\x03":
                return "CTRL_C"
            elif ch in ("q", "Q"):
                return "ESC"
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
    else:
        line = sys.stdin.readline().strip().lower()
        if line in ("u", "up"):
            return "UP"
        if line in ("d", "down"):
            return "DOWN"
        if line in ("q", "quit", "b", "back"):
            return "ESC"
        return "ENTER"


class UIColors:
    ENABLED = sys.stdout.isatty() and (os.name != "nt" or "WT_SESSION" in os.environ or "TERM" in os.environ)
    CYAN = "\033[96m" if ENABLED else ""
    GREEN = "\033[92m" if ENABLED else ""
    YELLOW = "\033[93m" if ENABLED else ""
    RED = "\033[91m" if ENABLED else ""
    WHITE = "\033[97m" if ENABLED else ""
    BOLD = "\033[1m" if ENABLED else ""
    DIM = "\033[90m" if ENABLED else ""  # Hairline muted grey
    RESET = "\033[0m" if ENABLED else ""


def render_neo_menu(
    title: str,
    device_line: str,
    categories: list[dict],
    selected_flat_idx: int = 0,
) -> int:
    """
    Renders Variation 1: The Modern Neo-Minimalist interface.
    categories format:
    [
        {
            "header": "CONNECTIVITY",
            "items": [
                {"label": "Wireless Debugging", "desc": "Scan Wi-Fi, pair code & connect", "id": "wireless"},
                ...
            ]
        },
        ...
    ]
    Returns the flat index of the selected item, or -1 on ESC/q.
    """
    # Flatten items for linear index calculation
    flat_items = []
    for cat in categories:
        for item in cat["items"]:
            flat_items.append(item)

    if not flat_items:
        return -1

    idx = max(0, min(selected_flat_idx, len(flat_items) - 1))

    # Hide cursor
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()

    divider = f"{UIColors.DIM}{'─' * 65}{UIColors.RESET}"

    try:
        while True:
            os.system("cls" if os.name == "nt" else "clear")

            # Header
            print(f"  {UIColors.BOLD}{UIColors.WHITE}{title}{UIColors.RESET}")
            print(f"  {divider}")
            print(f"  {device_line}")
            print(f"  {divider}\n")

            # Categories & Items
            current_flat = 0
            for cat in categories:
                header = cat.get("header")
                if header:
                    print(f"  {UIColors.BOLD}{UIColors.DIM}{header}{UIColors.RESET}")

                for item in cat["items"]:
                    label = item["label"]
                    desc = item.get("desc", "")
                    pad = 26 - len(label)
                    pad_str = " " * max(1, pad)

                    if current_flat == idx:
                        # Selected item highlight
                        pointer = f"{UIColors.CYAN}❯{UIColors.RESET}"
                        lbl_styled = f"{UIColors.BOLD}{UIColors.WHITE}{label}{UIColors.RESET}"
                        desc_styled = f"{UIColors.CYAN}{desc}{UIColors.RESET}"
                        print(f"  {pointer} {lbl_styled}{pad_str}{desc_styled}")
                    else:
                        lbl_styled = f"{UIColors.DIM}{label}{UIColors.RESET}"
                        desc_styled = f"{UIColors.DIM}{desc}{UIColors.RESET}"
                        print(f"    {lbl_styled}{pad_str}{desc_styled}")

                    current_flat += 1

                print()

            # Footer
            print(f"  {divider}")
            print(f"  {UIColors.DIM}[↑/↓] Navigate  ·  [Enter] Select  ·  [Esc/q] Quit{UIColors.RESET}\n")

            key = read_key()
            if key == "UP":
                idx = (idx - 1) % len(flat_items)
            elif key == "DOWN":
                idx = (idx + 1) % len(flat_items)
            elif key == "ENTER":
                return idx
            elif key in ("ESC", "LEFT", "q", "Q"):
                return -1
            elif key == "CTRL_C":
                sys.exit(0)
    finally:
        if sys.stdout.isatty():
            sys.stdout.write("\033[?25h")
            sys.stdout.flush()
