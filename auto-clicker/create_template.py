#!/usr/bin/env python3
"""
Generate a synthetic template PNG of the blue "Run" button for template matching.
The button is a blue rectangle with white "Run" text and small icons.

Run this once to create templates/run_button.png, then use auto_click_run.py.
Alternatively, take a manual screenshot and crop the button yourself for best results.
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import sys


def create_run_button_template(output_path: Path, scale: int = 1):
    """Create a synthetic approximation of the blue Run button."""
    # Approximate dimensions of the button from the screenshot
    w, h = 93 * scale, 28 * scale
    
    # Windsurf/Cascade blue button color
    bg_color = (37, 99, 235)  # ~blue-600
    text_color = (255, 255, 255)

    img = Image.new("RGB", (w, h), bg_color)
    draw = ImageDraw.Draw(img)

    # Rounded rectangle background
    radius = 4 * scale
    draw.rounded_rectangle([(0, 0), (w - 1, h - 1)], radius=radius, fill=bg_color)

    # "Run" text centered (use default font, size approximation)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/SFNSText.ttf", 13 * scale)
    except (OSError, IOError):
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 13 * scale)
        except (OSError, IOError):
            font = ImageFont.load_default()

    text = "Run"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    # Position "Run" slightly left of center (icons are on the right)
    tx = (w // 2 - tw // 2) - 10 * scale
    ty = (h - th) // 2 - 2 * scale
    draw.text((tx, ty), text, fill=text_color, font=font)

    img.save(output_path)
    print(f"Created: {output_path}  ({w}x{h})")


def main():
    out_dir = Path(__file__).parent / "templates"
    out_dir.mkdir(exist_ok=True)

    # Create at 1x and 2x (Retina) scales
    create_run_button_template(out_dir / "run_button_1x.png", scale=1)
    create_run_button_template(out_dir / "run_button_2x.png", scale=2)

    print("\nDone! For best results, take a real screenshot of the Run button,")
    print("crop it tightly, and save as templates/run_button.png")
    print("\nTo capture your own template:")
    print("  1. Open a Windsurf window with a visible Run button")
    print("  2. Press Cmd+Shift+4, drag to select just the button")
    print("  3. Move the screenshot to templates/run_button.png")


if __name__ == "__main__":
    main()
