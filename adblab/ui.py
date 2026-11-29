"""
Interactive keyboard navigation and modern cyber-dashboard styling for adblab.
Faithfully recreates the two-pane neon cyber-aesthetic with ASCII Android mascot,
device telemetry card, tabbed navigation, and quick info cards.
High-contrast typography and comprehensive full-terminal screen buffer management.
"""

from __future__ import annotations

import os
import re
import shutil
import sys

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
        if ch == b"\t":
            return "TAB"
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
                    mapping = {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT", "Z": "BTAB"}
                    return mapping.get(ch3, "")
                elif ch2 in ("\r", "\n", ""):
                    return "ESC"
                return "ESC"
            elif ch in ("\r", "\n"):
                return "ENTER"
            elif ch == "\t":
                return "TAB"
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
        if line in ("l", "left"):
            return "LEFT"
        if line in ("r", "right", "tab"):
            return "RIGHT"
        if line in ("q", "quit", "b", "back"):
            return "ESC"
        return "ENTER"


def init_terminal() -> bool:
    """Ensure UTF-8 encoding and enable Windows Virtual Terminal Processing if on Windows."""
    # Ensure stdout/stderr output UTF-8 without crashing on emojis/box characters
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if not sys.stdout.isatty():
        return False

    if os.name == "nt":
        # Check standard modern terminals first
        if "WT_SESSION" in os.environ or "TERM" in os.environ:
            return True
        # Attempt to enable Virtual Terminal Processing via kernel32
        try:
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.windll.kernel32
            # STD_OUTPUT_HANDLE = -11
            h_out = kernel32.GetStdHandle(-11)
            if h_out and h_out != -1:
                mode = wintypes.DWORD()
                if kernel32.GetConsoleMode(h_out, ctypes.byref(mode)):
                    # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
                    kernel32.SetConsoleMode(h_out, mode.value | 0x0004)
                    return True
        except Exception:
            pass
        return False
    return True


_TERMINAL_VT_ENABLED = init_terminal()


class UIColors:
    ENABLED = _TERMINAL_VT_ENABLED
    WHITE = "\033[97m" if ENABLED else ""
    BRIGHT_WHITE = "\033[1;97m" if ENABLED else ""
    WHITE_BOLD = "\033[1;97m" if ENABLED else ""
    RED = "\033[91m" if ENABLED else ""
    BRIGHT_RED = "\033[1;91m" if ENABLED else ""
    GREEN = "\033[38;5;48m" if ENABLED else ""
    BRIGHT_GREEN = "\033[1;38;5;48m" if ENABLED else ""
    GREEN_BOLD = "\033[1;38;5;48m" if ENABLED else ""
    YELLOW = "\033[38;5;220m" if ENABLED else ""
    CYAN = "\033[38;5;45m" if ENABLED else ""
    CYAN_BORDER = "\033[38;5;51m" if ENABLED else ""
    PURPLE = "\033[38;5;177m" if ENABLED else ""
    PURPLE_BOLD = "\033[1;38;5;177m" if ENABLED else ""
    PURPLE_BG = "\033[48;5;55;97;1m" if ENABLED else ""
    BORDER = "\033[38;5;39m" if ENABLED else ""
    BOLD = "\033[1m" if ENABLED else ""
    DIM = "\033[38;5;252m" if ENABLED else ""
    RESET = "\033[0m" if ENABLED else ""


def enter_alt_screen() -> None:
    """Switch terminal into private full-screen alternate buffer and hide cursor."""
    if sys.stdout.isatty():
        sys.stdout.write("\033[?1049h\033[?25l\033[H\033[2J\033[3J")
        sys.stdout.flush()


def leave_alt_screen() -> None:
    """Exit alternate screen buffer and restore original user terminal."""
    if sys.stdout.isatty():
        sys.stdout.write("\033[?1049l\033[?25h")
        sys.stdout.flush()


class AltScreenBuffer:
    """Context manager for full-screen dedicated terminal screen buffer (htop/nano style)."""

    def __enter__(self) -> AltScreenBuffer:
        enter_alt_screen()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        leave_alt_screen()


ANSI_REGEX = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def strip_ansi(text: str) -> str:
    return ANSI_REGEX.sub("", text)


def visible_len(text: str) -> int:
    return len(strip_ansi(text))


def fit_to_width(text: str, width: int, fill: str = " ", align: str = "left") -> str:
    """Pads or clips text to match exact visible character width while preserving ANSI colors."""
    v = visible_len(text)
    if v == width:
        return text
    if v < width:
        diff = width - v
        if align == "left":
            return text + (fill * diff)
        elif align == "right":
            return (fill * diff) + text
        else:
            left = diff // 2
            right = diff - left
            return (fill * left) + text + (fill * right)

    tokens = re.split(r"(\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~]))", text)
    result = []
    current_len = 0
    for tok in tokens:
        if not tok:
            continue
        if ANSI_REGEX.match(tok):
            result.append(tok)
        else:
            remain = width - current_len
            if remain <= 0:
                continue
            if len(tok) <= remain:
                result.append(tok)
                current_len += len(tok)
            else:
                result.append(tok[:remain])
                current_len += remain
    result.append(UIColors.RESET)
    return "".join(result)


def render_neo_menu(
    title: str,
    device_line: str,
    categories: list[dict],
    selected_flat_idx: int = 0,
) -> int:
    """High-contrast sub-menu renderer."""
    flat_items = []
    for cat in categories:
        flat_items.extend(cat["items"])

    if not flat_items:
        return -1

    idx = max(0, min(selected_flat_idx, len(flat_items) - 1))

    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()

    box_width = 86

    try:
        while True:
            cols, rows = shutil.get_terminal_size((90, 25))
            W = max(70, min(cols - 4, box_width))
            inner_w = W - 2
            pad_left = " " * max(0, (cols - W) // 2)

            header_text = f" {title} "
            dashes = inner_w - visible_len(header_text)
            top_border = f"{pad_left}{UIColors.CYAN_BORDER}╭{UIColors.PURPLE_BOLD}{header_text}{UIColors.RESET}{UIColors.CYAN_BORDER}{'─' * max(0, dashes)}╮{UIColors.RESET}"

            lines: list[str] = [top_border]

            if device_line:
                sub_txt = fit_to_width(f" {device_line}", inner_w)
                lines.append(f"{pad_left}{UIColors.CYAN_BORDER}│{UIColors.RESET}{sub_txt}{UIColors.CYAN_BORDER}│{UIColors.RESET}")
                lines.append(f"{pad_left}{UIColors.CYAN_BORDER}├{'─' * inner_w}┤{UIColors.RESET}")

            current_flat = 0
            for cat in categories:
                header = cat.get("header")
                if header:
                    h_styled = fit_to_width(f" {UIColors.CYAN}{header}{UIColors.RESET}", inner_w)
                    lines.append(f"{pad_left}{UIColors.CYAN_BORDER}│{UIColors.RESET}{h_styled}{UIColors.CYAN_BORDER}│{UIColors.RESET}")

                for item in cat["items"]:
                    label = item["label"]
                    desc = item.get("desc", "")
                    num_str = f"{current_flat + 1}"
                    row_content = f"  {num_str:<2}  {label:<26} │  {desc}"

                    if current_flat == idx:
                        styled_row = f"{UIColors.PURPLE_BG}{fit_to_width(row_content, inner_w)}{UIColors.RESET}"
                    else:
                        styled_row = fit_to_width(f"{UIColors.WHITE}{row_content}{UIColors.RESET}", inner_w)

                    lines.append(f"{pad_left}{UIColors.CYAN_BORDER}│{UIColors.RESET}{styled_row}{UIColors.CYAN_BORDER}│{UIColors.RESET}")
                    current_flat += 1

                lines.append(f"{pad_left}{UIColors.CYAN_BORDER}│{' ' * inner_w}│{UIColors.RESET}")

            # Remove trailing blank box line if present
            if lines[-1].endswith(f"{' ' * inner_w}│{UIColors.RESET}"):
                lines.pop()

            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}├{'─' * inner_w}┤{UIColors.RESET}")
            footer_text = fit_to_width(f" {UIColors.DIM}[↑/↓] Navigate  ·  [Enter] Select  ·  [Esc/q] Return{UIColors.RESET}", inner_w)
            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}│{UIColors.RESET}{footer_text}{UIColors.CYAN_BORDER}│{UIColors.RESET}")
            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}╰{'─' * inner_w}╯{UIColors.RESET}")

            content_height = len(lines)
            top_pad = max(1, (rows - content_height) // 2)

            # Full terminal frame erase buffer
            full_frame = ["\033[H\033[2J\033[3J"]
            for _ in range(top_pad):
                full_frame.append(" " * cols)
            for l in lines:
                v = visible_len(l)
                full_frame.append(l + (" " * max(0, cols - v)))
            bottom_pad = max(0, rows - top_pad - content_height)
            for _ in range(bottom_pad):
                full_frame.append(" " * cols)

            if sys.stdout.isatty():
                sys.stdout.write("\n".join(full_frame) + "\n")
                sys.stdout.flush()
            else:
                os.system("cls" if os.name == "nt" else "clear")
                print("\n" * top_pad + "\n".join(lines))

            key = read_key()
            if key == "UP":
                idx = (idx - 1) % len(flat_items)
            elif key == "DOWN":
                idx = (idx + 1) % len(flat_items)
            elif key.isdigit() and 1 <= int(key) <= len(flat_items):
                return int(key) - 1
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


def render_dashboard_ui(
    version: str,
    device_info: dict,
    categories: list[dict],
    active_tab_idx: int = 0,
    active_action_idx: int = 0,
    focus_pane: str = "actions",
) -> tuple[int, int, str]:
    """
    Renders the modern two-pane cyber-dashboard layout matching the visual reference:
    - High-contrast typography (bright white text, silver/light-gray labels, vivid neon accents)
    - Full screen clearing with space padding to eliminate any terminal text bleeding
    - Top title bar with adblab branding, version, and device connection badge
    - Upper telemetry card with specs, slogan, and ASCII Android mascot
    - Left sidebar for tabbed category navigation
    - Right main pane for category actions with highlighted selection
    - Bottom quick info and tips box
    - Bottom hotkey status bar
    """
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()

    sidebar_extra = [
        {"id": "settings", "title": "Settings", "icon": "[s]"},
        {"id": "about", "title": "About adblab", "icon": "[i]"},
        {"id": "exit", "title": "Exit adblab", "icon": "[x]"},
    ]

    total_left_items = len(categories) + len(sidebar_extra)
    tab_idx = max(0, min(active_tab_idx, total_left_items - 1))
    act_idx = active_action_idx
    current_focus = focus_pane

    mascot = [
        r"    ::        ::    ",
        r"     \\  __  //     ",
        r"   .:::######:::.   ",
        r"  ::##  o    o  ##::",
        r" :################: ",
        r" :#: :##########: :#:",
        r" :#: :##########: :#:",
    ]

    try:
        while True:
            cols, rows = shutil.get_terminal_size((100, 30))
            W = max(80, min(cols - 2, 98))

            # Column calculations
            w3 = 24
            rem = W - 4 - w3
            w1 = int(rem * 0.46)
            w2 = rem - w1

            L_W = 26 if W < 90 else 28
            R_W = W - 2 - L_W

            pad_left = " " * max(0, (cols - W) // 2)

            # Telemetry formatting
            is_connected = device_info.get("connected", False)
            dev_id = device_info.get("id", "No device")
            model = device_info.get("model", "None")
            conn_type = device_info.get("connection", "USB (TCP/IP Ready)")
            adb_stat = device_info.get("status", "Offline")
            battery = device_info.get("battery", "N/A")
            selinux = device_info.get("selinux", "Enforcing")

            telemetry_lines = [
                f" {UIColors.WHITE_BOLD}[PHONE]{UIColors.RESET} {UIColors.DIM}Device   :{UIColors.RESET} {UIColors.WHITE}{dev_id[:16]}{UIColors.RESET}",
                f"         {UIColors.DIM}Model    :{UIColors.RESET} {UIColors.WHITE}{model[:16]}{UIColors.RESET}",
                f"         {UIColors.DIM}Connect  :{UIColors.RESET} {UIColors.CYAN}{conn_type[:16]}{UIColors.RESET}",
                f"         {UIColors.DIM}Status   :{UIColors.RESET} {UIColors.GREEN if is_connected else UIColors.RED}{adb_stat}{UIColors.RESET}",
                f"         {UIColors.DIM}Battery  :{UIColors.RESET} {UIColors.GREEN if is_connected else UIColors.DIM}{battery}{UIColors.RESET}",
                f"         {UIColors.DIM}Security :{UIColors.RESET} {UIColors.YELLOW}{selinux}{UIColors.RESET}",
                "",
            ]

            slogan_lines = [
                "",
                f"{UIColors.WHITE}Inspect  •  Debug  •  Secure{UIColors.RESET}",
                f"{UIColors.PURPLE_BOLD}Your Android. Your Control.{UIColors.RESET}",
                "",
                f"{UIColors.DIM}Tab / Left / Right to switch{UIColors.RESET}",
                f"{UIColors.DIM}1-4 or Enter to select{UIColors.RESET}",
                "",
            ]

            lines: list[str] = []

            # 1. Top Header Box
            badge = f" {UIColors.GREEN}● Device Connected{UIColors.RESET} " if is_connected else f" {UIColors.RED}○ Disconnected{UIColors.RESET} "
            header_left = f" {UIColors.GREEN_BOLD}adblab{UIColors.RESET} {UIColors.BORDER}│{UIColors.RESET} {UIColors.DIM}v{version}{UIColors.RESET} {UIColors.BORDER}│{UIColors.RESET} {UIColors.WHITE_BOLD}Android Diagnostics Suite{UIColors.RESET} "
            mid_dash_count = W - 4 - visible_len(header_left) - visible_len(badge)
            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}╭─{UIColors.RESET}{header_left}{UIColors.CYAN_BORDER}{'─' * max(0, mid_dash_count)}{UIColors.RESET}{badge}{UIColors.CYAN_BORDER}─╮{UIColors.RESET}")

            # 2. Upper Card
            for r in range(len(mascot)):
                c1 = fit_to_width(telemetry_lines[r], w1)
                c2 = fit_to_width(slogan_lines[r], w2, align="center")
                c3 = fit_to_width(f"{UIColors.GREEN}{mascot[r]}{UIColors.RESET}", w3, align="center")
                lines.append(f"{pad_left}{UIColors.CYAN_BORDER}│{UIColors.RESET}{c1}{UIColors.BORDER}│{UIColors.RESET}{c2}{UIColors.BORDER}│{UIColors.RESET}{c3}{UIColors.CYAN_BORDER}│{UIColors.RESET}")

            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}╰{'─' * (W - 2)}╯{UIColors.RESET}")

            # 3. Middle Split Boxes
            if tab_idx < len(categories):
                active_cat = categories[tab_idx]
                curr_actions = active_cat["items"]
                right_title = active_cat["title"]
                right_desc = active_cat.get("desc", "")
            else:
                extra_item = sidebar_extra[tab_idx - len(categories)]
                right_title = extra_item["title"]
                extra_id = extra_item["id"]
                if extra_id == "settings":
                    right_desc = "Configure preferences, paths and active environment"
                    curr_actions = [
                        {"label": "ADB Executable Path", "desc": "Inspect binary location & tool version", "action": "settings"},
                        {"label": "Theme & Color Palette", "desc": "Cyber Neon (Cyan / Emerald / Violet)", "action": "settings"},
                    ]
                elif extra_id == "about":
                    right_desc = "Platform architecture & diagnostic lab suite info"
                    curr_actions = [
                        {"label": "adblab Overview", "desc": f"Version {version} · Diagnostics Suite", "action": "about"},
                        {"label": "Developer Credits", "desc": "Aditya Pidurkar", "action": "about"},
                    ]
                else:  # exit
                    right_desc = "Terminate current session and restore terminal buffer"
                    curr_actions = [
                        {"label": "Quit adblab", "desc": "Return cleanly to system prompt", "action": "exit"},
                    ]

            act_idx = max(0, min(act_idx, len(curr_actions) - 1))

            left_content: list[str] = []
            for i, cat in enumerate(categories):
                icon = cat.get("icon", "[*]")
                title = cat["title"]
                if i == tab_idx:
                    if current_focus == "sidebar":
                        left_content.append(f"{UIColors.PURPLE_BG} {icon} {title:<18} > {UIColors.RESET}")
                    else:
                        left_content.append(f" {UIColors.PURPLE_BOLD}{icon} {title:<18} > {UIColors.RESET}")
                else:
                    left_content.append(f" {UIColors.WHITE}{icon} {title:<18}   {UIColors.RESET}")

            left_content.append(f"{UIColors.BORDER}{'─' * (L_W - 2)}{UIColors.RESET}")

            for j, extra in enumerate(sidebar_extra):
                overall_idx = len(categories) + j
                icon = extra["icon"]
                title = extra["title"]
                if tab_idx == overall_idx:
                    if current_focus == "sidebar":
                        left_content.append(f"{UIColors.PURPLE_BG} {icon} {title:<18} > {UIColors.RESET}")
                    else:
                        left_content.append(f" {UIColors.PURPLE_BOLD}{icon} {title:<18} > {UIColors.RESET}")
                else:
                    left_content.append(f" {UIColors.DIM}{icon} {title:<18}   {UIColors.RESET}")

            right_content: list[str] = [
                f" {UIColors.PURPLE_BOLD}{right_title}{UIColors.RESET}",
                f" {UIColors.DIM}{right_desc}{UIColors.RESET}",
                f" {UIColors.BORDER}{'─' * (R_W - 4)}{UIColors.RESET}",
            ]

            for a_i, act in enumerate(curr_actions):
                num_str = f"{a_i + 1}"
                lbl = act["label"]
                desc = act.get("desc", "")
                row_text = f"  {num_str:<2}  {lbl:<24} │  {desc}"
                if a_i == act_idx:
                    if current_focus == "actions":
                        right_content.append(f"{UIColors.PURPLE_BG}{row_text}  {UIColors.RESET}")
                    else:
                        right_content.append(f"{UIColors.PURPLE_BOLD}{row_text}{UIColors.RESET}")
                else:
                    right_content.append(f"{UIColors.WHITE}{row_text}{UIColors.RESET}")

            while len(left_content) < len(right_content):
                left_content.append("")
            while len(right_content) < len(left_content):
                right_content.append("")

            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}╭{'─' * (L_W - 2)}╮{UIColors.RESET}  {UIColors.CYAN_BORDER}╭{'─' * (R_W - 2)}╮{UIColors.RESET}")
            for lc, rc in zip(left_content, right_content):
                left_str = f"{UIColors.CYAN_BORDER}│{UIColors.RESET}{fit_to_width(lc, L_W - 2)}{UIColors.CYAN_BORDER}│{UIColors.RESET}"
                right_str = f"{UIColors.CYAN_BORDER}│{UIColors.RESET}{fit_to_width(rc, R_W - 2)}{UIColors.CYAN_BORDER}│{UIColors.RESET}"
                lines.append(f"{pad_left}{left_str}  {right_str}")
            lines.append(f"{pad_left}{UIColors.CYAN_BORDER}╰{'─' * (L_W - 2)}╯{UIColors.RESET}  {UIColors.CYAN_BORDER}╰{'─' * (R_W - 2)}╯{UIColors.RESET}")

            # 4. Bottom Status Bar
            nav_helper = f"{UIColors.CYAN}[↑/↓]{UIColors.RESET} {UIColors.WHITE}Navigate{UIColors.RESET}  {UIColors.BORDER}│{UIColors.RESET}  {UIColors.CYAN}[Enter]{UIColors.RESET} {UIColors.WHITE}Select{UIColors.RESET}  {UIColors.BORDER}│{UIColors.RESET}  {UIColors.CYAN}[Tab]{UIColors.RESET} {UIColors.WHITE}Switch Panel{UIColors.RESET}  {UIColors.BORDER}│{UIColors.RESET}  {UIColors.CYAN}[Esc/q]{UIColors.RESET} {UIColors.WHITE}Back{UIColors.RESET}"
            status_rt = f"{UIColors.GREEN}● adblab v{version}{UIColors.RESET} {UIColors.BORDER}│{UIColors.RESET} {UIColors.WHITE}Ready{UIColors.RESET}"
            stat_dash = W - visible_len(nav_helper) - visible_len(status_rt)
            lines.append(f"{pad_left}{nav_helper}{' ' * max(2, stat_dash)}{status_rt}")

            content_height = len(lines)
            top_pad = max(0, (rows - content_height) // 2)

            # Build full-terminal buffer to cleanly erase any ghosted text
            full_frame = ["\033[H\033[2J\033[3J"]
            for _ in range(top_pad):
                full_frame.append(" " * cols)
            for l in lines:
                v = visible_len(l)
                full_frame.append(l + (" " * max(0, cols - v)))
            bottom_pad = max(0, rows - top_pad - content_height)
            for _ in range(bottom_pad):
                full_frame.append(" " * cols)

            if sys.stdout.isatty():
                sys.stdout.write("\n".join(full_frame) + "\n")
                sys.stdout.flush()
            else:
                os.system("cls" if os.name == "nt" else "clear")
                print("\n" * top_pad + "\n".join(lines))

            # Input handling
            key = read_key()
            if key in ("TAB", "RIGHT", "LEFT"):
                current_focus = "actions" if current_focus == "sidebar" else "sidebar"
            elif key == "UP":
                if current_focus == "sidebar":
                    tab_idx = (tab_idx - 1) % total_left_items
                    if tab_idx < len(categories):
                        act_idx = 0
                else:
                    act_idx = (act_idx - 1) % len(curr_actions)
            elif key == "DOWN":
                if current_focus == "sidebar":
                    tab_idx = (tab_idx + 1) % total_left_items
                    if tab_idx < len(categories):
                        act_idx = 0
                else:
                    act_idx = (act_idx + 1) % len(curr_actions)
            elif key.isdigit() and 1 <= int(key) <= len(curr_actions):
                act_idx = int(key) - 1
                return tab_idx, act_idx, curr_actions[act_idx].get("action", "")
            elif key == "ENTER":
                if current_focus == "sidebar":
                    if tab_idx >= len(categories):
                        extra_action = sidebar_extra[tab_idx - len(categories)]["id"]
                        return tab_idx, -1, extra_action
                    else:
                        current_focus = "actions"
                else:
                    return tab_idx, act_idx, curr_actions[act_idx].get("action", "")
            elif key in ("ESC", "q", "Q"):
                return -1, -1, "exit"
            elif key == "CTRL_C":
                sys.exit(0)
    finally:
        if sys.stdout.isatty():
            sys.stdout.write("\033[?25h")
            sys.stdout.flush()
