"""
Interactive keyboard navigation and modern styling for adblab.
Color Theme: Crisp white for all non-selected elements; vibrant red for selected item.
"""

from __future__ import annotations

import os
import sys
from typing import Self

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
    elif termios and tty and sys.stdin.isatty():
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
    WHITE = "\033[97m" if ENABLED else ""
    BRIGHT_WHITE = "\033[1;97m" if ENABLED else ""
    RED = "\033[91m" if ENABLED else ""
    BRIGHT_RED = "\033[1;91m" if ENABLED else ""
    GREEN = "\033[92m" if ENABLED else ""
    BRIGHT_GREEN = "\033[1;92m" if ENABLED else ""
    YELLOW = "\033[93m" if ENABLED else ""
    CYAN = "\033[96m" if ENABLED else ""
    BOLD = "\033[1m" if ENABLED else ""
    DIM = "\033[2m" if ENABLED else ""
    RESET = "\033[0m" if ENABLED else ""


def enter_alt_screen() -> None:
    """Switch terminal into private full-screen alternate buffer and hide cursor."""
    if sys.stdout.isatty():
        sys.stdout.write("\033[?1049h\033[?25l\033[H\033[2J")
        sys.stdout.flush()


def leave_alt_screen() -> None:
    """Exit alternate screen buffer and restore original user terminal."""
    if sys.stdout.isatty():
        sys.stdout.write("\033[?1049l\033[?25h")
        sys.stdout.flush()


class AltScreenBuffer:
    """Context manager for full-screen dedicated terminal screen buffer (htop/nano style)."""

    def __enter__(self) -> Self:
        enter_alt_screen()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        leave_alt_screen()


def render_neo_menu(
    title: str,
    device_line: str,
    categories: list[dict],
    selected_flat_idx: int = 0,
) -> int:
    """
    Renders the menu where:
    - All text, headers, and dividers are crisp clean WHITE
    - Only the currently selected active row is highlighted in vibrant RED
    """
    flat_items = []
    for cat in categories:
        flat_items.extend(cat["items"])

    if not flat_items:
        return -1

    idx = max(0, min(selected_flat_idx, len(flat_items) - 1))

    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()

    divider = f"{UIColors.WHITE}{'─' * 65}{UIColors.RESET}"

    try:
        while True:
            if sys.stdout.isatty():
                sys.stdout.write("\033[H\033[2J")
                sys.stdout.flush()
            else:
                os.system("cls" if os.name == "nt" else "clear")

            # Header in pure white
            print(f"  {UIColors.BRIGHT_WHITE}{title}{UIColors.RESET}")
            print(f"  {divider}")
            print(f"  {device_line}")
            print(f"  {divider}\n")

            # Categories & Items
            current_flat = 0
            for cat in categories:
                header = cat.get("header")
                if header:
                    print(f"  {UIColors.BRIGHT_WHITE}{header}{UIColors.RESET}")

                for item in cat["items"]:
                    label = item["label"]
                    desc = item.get("desc", "")
                    pad = 26 - len(label)
                    pad_str = " " * max(1, pad)

                    if current_flat == idx:
                        # ACTIVE ROW: ONLY SELECTED IS HIGHLIGHTED IN RED
                        pointer = f"{UIColors.BRIGHT_RED}❯{UIColors.RESET}"
                        lbl_styled = f"{UIColors.BRIGHT_RED}{label}{UIColors.RESET}"
                        desc_styled = f"{UIColors.RED}{desc}{UIColors.RESET}"
                        print(f"  {pointer} {lbl_styled}{pad_str}{desc_styled}")
                    else:
                        # ALL OTHER ROWS: PURE WHITE
                        lbl_styled = f"{UIColors.WHITE}{label}{UIColors.RESET}"
                        desc_styled = f"{UIColors.WHITE}{desc}{UIColors.RESET}"
                        print(f"    {lbl_styled}{pad_str}{desc_styled}")

                    current_flat += 1

                print()

            # Footer in clean white
            print(f"  {divider}")
            print(f"  {UIColors.WHITE}[↑/↓] Navigate  ·  [Enter] Select  ·  [Esc/q] Quit{UIColors.RESET}\n")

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
