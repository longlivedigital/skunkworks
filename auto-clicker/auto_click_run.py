#!/usr/bin/env python3
"""
Auto-clicker: finds Windsurf Cascade "Run" buttons on screen using HSV color
detection — no template images needed.

Usage:
  python auto_click_run.py [--interval SECONDS] [--dry-run] [--all]

1. Lists available screens and lets you pick one (or --all).
2. Converts screenshot to HSV, masks for Windsurf's blue button color.
3. Finds contours and filters by size / aspect ratio / fill %.
4. Clicks the center of every matching blue rectangle.
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyautogui
from screeninfo import get_monitors

# macOS Quartz for reliable multi-monitor screenshots
try:
    import Quartz
    from Quartz import (
        CGWindowListCreateImage,
        kCGWindowListOptionOnScreenOnly,
        kCGNullWindowID,
    )
    HAS_QUARTZ = True
except ImportError:
    HAS_QUARTZ = False

DEBUG_DIR = Path(__file__).parent / "debug"

pyautogui.FAILSAFE = True  # move mouse to top-left corner to abort
pyautogui.PAUSE = 0.05

# --- HSV color range for Windsurf's blue button ---
# Windsurf blue is approximately #2563EB (rgb 37,99,235)
# In HSV (OpenCV uses H:0-180, S:0-255, V:0-255):
#   H ≈ 110-125, S ≈ 150-255, V ≈ 180-255
# We use a generous range to catch hover/focus state variants.
BLUE_HSV_LOWER = np.array([100, 120, 160])
BLUE_HSV_UPPER = np.array([130, 255, 255])

# Button geometry filters (in screenshot pixels, i.e. 2x on Retina)
# A Run button is roughly 93x28 logical px → 186x56 at 2x
# We accept a wide range to handle different buttons.
MIN_BUTTON_W = 60
MAX_BUTTON_W = 600
MIN_BUTTON_H = 20
MAX_BUTTON_H = 120
MIN_ASPECT_RATIO = 1.5   # width / height — buttons are wider than tall
MAX_ASPECT_RATIO = 10.0
MIN_FILL_RATIO = 0.6     # contour area / bounding rect area


def list_screens():
    """Return list of monitors with index, name, and geometry."""
    monitors = get_monitors()
    if not monitors:
        print("No monitors detected.")
        sys.exit(1)
    return monitors


def pick_screen(monitors, scan_all=False):
    """Interactive screen picker. Returns list of monitor indices."""
    print("\nAvailable screens:")
    for i, m in enumerate(monitors):
        primary = " (primary)" if m.is_primary else ""
        print(f"  [{i}] {m.name or f'Screen {i}'}{primary}  —  {m.width}x{m.height} at ({m.x}, {m.y})")
    print()

    if scan_all:
        print("Scanning ALL screens.\n")
        return list(range(len(monitors)))

    if len(monitors) == 1:
        print("Only one screen detected, using it automatically.\n")
        return [0]

    while True:
        try:
            raw = input(f"Pick a screen [0-{len(monitors)-1}] or 'all': ").strip()
            if raw.lower() == 'all':
                return list(range(len(monitors)))
            choice = int(raw)
            if 0 <= choice < len(monitors):
                return [choice]
        except (ValueError, EOFError):
            pass
        print("Invalid choice, try again.")


def screenshot_region_quartz(x, y, w, h):
    """Capture a screen region using macOS Quartz APIs (Retina-aware)."""
    rect = Quartz.CGRectMake(x, y, w, h)
    image = CGWindowListCreateImage(
        rect,
        kCGWindowListOptionOnScreenOnly,
        kCGNullWindowID,
        0,
    )
    if image is None:
        return None

    width = Quartz.CGImageGetWidth(image)
    height = Quartz.CGImageGetHeight(image)
    bytes_per_row = Quartz.CGImageGetBytesPerRow(image)
    data_provider = Quartz.CGImageGetDataProvider(image)
    data = Quartz.CGDataProviderCopyData(data_provider)

    arr = np.frombuffer(data, dtype=np.uint8).reshape((height, bytes_per_row // 4, 4))
    arr = arr[:height, :width, :]  # trim padding
    # BGRA -> BGR
    bgr = cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)
    return bgr


def screenshot_region_pillow(x, y, w, h):
    """Fallback: capture via pyautogui/Pillow."""
    img = pyautogui.screenshot(region=(x, y, w, h))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def capture_screen(monitor):
    """Capture the full monitor region."""
    x, y, w, h = monitor.x, monitor.y, monitor.width, monitor.height
    if HAS_QUARTZ:
        img = screenshot_region_quartz(x, y, w, h)
        if img is not None:
            return img
    return screenshot_region_pillow(x, y, w, h)


def find_blue_buttons(screen_img):
    """
    Find blue button-shaped rectangles via HSV color masking + contour analysis.
    Returns list of (cx, cy, w, h, fill_pct) in image pixel coords.
    """
    hsv = cv2.cvtColor(screen_img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, BLUE_HSV_LOWER, BLUE_HSV_UPPER)

    # Clean up noise
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    matches = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)

        # Size filter
        if w < MIN_BUTTON_W or w > MAX_BUTTON_W:
            continue
        if h < MIN_BUTTON_H or h > MAX_BUTTON_H:
            continue

        # Aspect ratio filter — buttons are wider than tall
        aspect = w / h if h > 0 else 0
        if aspect < MIN_ASPECT_RATIO or aspect > MAX_ASPECT_RATIO:
            continue

        # Fill ratio — contour area vs bounding rect area
        area = cv2.contourArea(cnt)
        rect_area = w * h
        fill = area / rect_area if rect_area > 0 else 0
        if fill < MIN_FILL_RATIO:
            continue

        cx = x + w // 2
        cy = y + h // 2
        matches.append((cx, cy, w, h, round(fill * 100)))

    return matches, mask


def save_debug_images(screen_img, mask, matches):
    """Save annotated screenshot + HSV mask for troubleshooting."""
    DEBUG_DIR.mkdir(exist_ok=True)
    ts = int(time.time())

    # Save the color mask
    cv2.imwrite(str(DEBUG_DIR / f"mask_{ts}.png"), mask)
    print(f"  [debug] Mask saved to {DEBUG_DIR}/mask_{ts}.png")

    # Save annotated screenshot
    annotated = screen_img.copy()
    for cx, cy, w, h, fill in matches:
        x1 = cx - w // 2
        y1 = cy - h // 2
        cv2.rectangle(annotated, (x1, y1), (x1 + w, y1 + h), (0, 255, 0), 2)
        cv2.circle(annotated, (cx, cy), 4, (0, 0, 255), -1)  # red dot at click point
        cv2.putText(annotated, f"{w}x{h} fill={fill}%", (x1, y1 - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    cv2.imwrite(str(DEBUG_DIR / f"annotated_{ts}.png"), annotated)
    print(f"  [debug] Annotated saved to {DEBUG_DIR}/annotated_{ts}.png")


def click_matches(monitor, matches, screen_img_shape, dry_run=False):
    """Click the center of each match. Translates image coords to screen coords."""
    screen_h, screen_w = screen_img_shape[:2]
    mon_w, mon_h = monitor.width, monitor.height

    # Retina scaling factor (Quartz screenshots are 2x on Retina)
    scale_x = mon_w / screen_w
    scale_y = mon_h / screen_h

    clicked = 0
    # Remember original mouse position to restore after clicking
    orig_x, orig_y = pyautogui.position()

    for cx, cy, w, h, fill in matches:
        # Convert image pixel coords → screen coords
        screen_x = int(monitor.x + cx * scale_x)
        screen_y = int(monitor.y + cy * scale_y)

        action = "WOULD CLICK" if dry_run else "CLICKING"
        print(f"  {action} at ({screen_x}, {screen_y})  [{w}x{h}px, fill={fill}%]")

        if not dry_run:
            pyautogui.click(screen_x, screen_y)
            clicked += 1
            time.sleep(0.5)  # delay between clicks to let UI react

    # Restore mouse to original position
    if clicked:
        pyautogui.moveTo(orig_x, orig_y)

    return clicked


def main():
    parser = argparse.ArgumentParser(
        description="Auto-click Windsurf blue 'Run' buttons using HSV color detection.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python auto_click_run.py --dry-run --once   # test: find buttons without clicking
  python auto_click_run.py --debug --once      # save debug images (mask + annotated)
  python auto_click_run.py                     # run for real, scan every 3s
  python auto_click_run.py --all               # scan all screens
  python auto_click_run.py --interval 5        # slower scan
""")
    parser.add_argument("--interval", type=float, default=3.0,
                        help="Seconds between scans (default: 3)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Find buttons but don't click them")
    parser.add_argument("--once", action="store_true",
                        help="Run one scan then exit")
    parser.add_argument("--debug", action="store_true",
                        help="Save annotated screenshots + HSV mask to debug/")
    parser.add_argument("--all", action="store_true",
                        help="Scan all screens (skip screen picker)")
    args = parser.parse_args()

    print("=== Run Button Auto-Clicker ===")
    print("Detects Windsurf blue 'Run' buttons by color.\n")

    monitors = list_screens()
    choices = pick_screen(monitors, scan_all=args.all)
    selected = [monitors[i] for i in choices]
    names = ", ".join(m.name or f"Screen {i}" for i, m in zip(choices, selected))
    print(f"Watching: {names}  ({selected[0].width}x{selected[0].height})")

    if args.dry_run:
        print("DRY RUN mode — will find buttons but not click them.")

    if args.debug:
        print(f"DEBUG mode — saving annotated images to {DEBUG_DIR}/")

    print(f"\nScanning every {args.interval}s...")
    print("Move mouse to top-left corner to abort (failsafe).")
    print("Press Ctrl+C to stop.\n")

    try:
        scan_count = 0
        while True:
            scan_count += 1
            total_matches = []

            for monitor in selected:
                screen_img = capture_screen(monitor)
                if screen_img is None:
                    print(f"[scan {scan_count}] Failed to capture {monitor.name or 'screen'} — check Screen Recording permission")
                    continue

                if scan_count == 1:
                    h, w = screen_img.shape[:2]
                    print(f"Screenshot size: {w}x{h}px (Retina={w > monitor.width})")

                matches, mask = find_blue_buttons(screen_img)

                if args.debug:
                    save_debug_images(screen_img, mask, matches)

                for m in matches:
                    total_matches.append((monitor, screen_img.shape, m))

            if scan_count == 1:
                print()

            if total_matches:
                print(f"[scan {scan_count}] Found {len(total_matches)} button(s):")
                clicked = 0
                for monitor, img_shape, match in total_matches:
                    clicked += click_matches(monitor, [match], img_shape, dry_run=args.dry_run)
                if clicked:
                    print(f"  → Clicked {clicked} button(s)\n")
                elif args.dry_run:
                    print()
            else:
                print(".", end="", flush=True)

            if args.once:
                if not total_matches:
                    print(f"\n[scan {scan_count}] No buttons found.")
                break

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print("\n\nStopped by user.")


if __name__ == "__main__":
    main()
