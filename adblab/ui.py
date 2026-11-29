"""
Interactive arrow-key navigation engine for adblab.
Supports UP/DOWN arrow navigation, ENTER to select, ESC/LEFT to go back,
and clean ANSI rendering across Linux, macOS, and Windows.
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
                # Check for escape sequence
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
            elif ch == "\x7f":
                return "BACKSPACE"
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
    else:
        # Fallback for headless environments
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
    BOLD = "\033[1m" if ENABLED else ""
    DIM = "\033[2m" if ENABLED else ""
    REVERSE = "\033[7m" if ENABLED else ""
    RESET = "\033[0m" if ENABLED else ""


def run_interactive_menu(title: str, subtitle: str, options: list[dict], selected_idx: int = 0) -> int:
    """
    Renders an arrow-navigable menu.
    options is a list of dicts: [{"label": "...", "desc": "..."}]
    Returns the index selected by pressing ENTER, or -1 if ESC/q.
    """
    idx = max(0, min(selected_idx, len(options) - 1))

    # Hide cursor
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()

    try:
        while True:
            os.system("cls" if os.name == "nt" else "clear")
            # Header
            print(f"{UIColors.BOLD}{UIColors.CYAN}--- {title} ---{UIColors.RESET}")
            if subtitle:
                print(f"{UIColors.DIM}{subtitle}{UIColors.RESET}\n")
            else:
                print()

            # Options
            for i, opt in enumerate(options):
                label = opt["label"]
                desc = opt.get("desc", "")
                if i == idx:
                    # Highlight selected row
                    pointer = f"{UIColors.GREEN}❯{UIColors.RESET}"
                    highlighted_label = f"{UIColors.BOLD}{UIColors.GREEN}{label}{UIColors.RESET}"
                    desc_str = f"  {UIColors.DIM}→ {desc}{UIColors.RESET}" if desc else ""
                    print(f" {pointer} {highlighted_label}{desc_str}")
                else:
                    desc_str = f"  {UIColors.DIM}{desc}{UIColors.RESET}" if desc else ""
                    print(f"   {label}{desc_str}")

            print(f"\n{UIColors.DIM}Use ↑/↓ arrows to navigate, [Enter] to select, [q] or [Left] to return.{UIColors.RESET}")

            key = read_key()
            if key == "UP":
                idx = (idx - 1) % len(options)
            elif key == "DOWN":
                idx = (idx + 1) % len(options)
            elif key == "ENTER":
                return idx
            elif key in ("ESC", "LEFT", "q", "Q"):
                return -1
            elif key == "CTRL_C":
                sys.exit(0)
    finally:
        # Restore cursor
        if sys.stdout.isatty():
            sys.stdout.write("\033[?25h")
            sys.stdout.flush()
