# Run Button Auto-Clicker

Watches a screen for Windsurf Cascade blue "Run" buttons and auto-clicks them. Useful when running multiple Cascade workers that each need manual approval to execute commands.

**No template images needed** — uses HSV color detection to find blue button-shaped rectangles.

## Quick Start

The venv is already set up. From a **regular terminal** (not Windsurf's built-in terminal):

```bash
cd /Users/jalcayag/Repos/bitbucket/preqin-ads-orchestrator/tools/auto-clicker
source .venv/bin/activate

# 1. Test first — find buttons without clicking
python auto_click_run.py --dry-run --once

# 2. If it finds buttons correctly, run for real
python auto_click_run.py
```

> **Use a separate Terminal.app / iTerm window**, not Windsurf's integrated terminal.
> The script takes screenshots and moves your mouse — running inside Windsurf would interfere.

## macOS Permissions (one-time)

You need two permissions. macOS will prompt on first run, or grant ahead of time:

1. **System Settings → Privacy & Security → Screen Recording** → toggle ON for your terminal app
2. **System Settings → Privacy & Security → Accessibility** → toggle ON for your terminal app

> **After granting, you must restart the terminal app.** If you see "Failed to capture screen" or black screenshots, this is the fix.

## How It Works

1. Lists your monitors and asks you to pick one
2. Takes a Quartz screenshot of that monitor every N seconds
3. Converts to HSV color space and creates a mask of Windsurf's blue button color
4. Finds contours in the mask and filters by size, aspect ratio, and fill %
5. Clicks the center of each matching region
6. Prints a `.` heartbeat when nothing found, or details when clicking

No template images, no ML — just color + shape filtering.

## Usage

```bash
# Scan every 3s, click all Run buttons found
python auto_click_run.py

# Dry run — find buttons but don't click
python auto_click_run.py --dry-run

# Single scan then exit (good for testing)
python auto_click_run.py --once

# Both: find once, don't click
python auto_click_run.py --dry-run --once

# Save debug images (annotated screenshot + color mask) to debug/
python auto_click_run.py --debug --once

# Custom scan interval
python auto_click_run.py --interval 5
```

### Example Output

```
=== Run Button Auto-Clicker ===
Detects Windsurf blue 'Run' buttons by color.

Available screens:
  [0] Color LCD (primary)  —  1728x1117 at (0, 0)

Only one screen detected, using it automatically.

Watching: Color LCD  (1728x1117)

Scanning every 3.0s...
Move mouse to top-left corner to abort (failsafe).
Press Ctrl+C to stop.

Screenshot size: 3456x2234px (Retina=True)

....[scan 5] Found 3 button(s):
  CLICKING at (860, 540)  [186x56px, fill=92%]
  CLICKING at (860, 680)  [186x56px, fill=89%]
  CLICKING at (860, 820)  [186x56px, fill=87%]
  → Clicked 3 button(s)
```

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--interval` | `3.0` | Seconds between scans |
| `--dry-run` | off | Find buttons but don't click them |
| `--once` | off | Run one scan then exit |
| `--debug` | off | Save annotated screenshots + HSV mask to `debug/` |

## Safety

- **Failsafe:** Move your mouse to the **top-left corner** to abort instantly
- **Ctrl+C** to stop the loop gracefully
- Always **`--dry-run --once` first** to verify detection
- The script only clicks — it doesn't type or modify anything

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "Failed to capture screen" | Grant **Screen Recording** permission, **restart terminal** |
| Clicks don't register | Grant **Accessibility** permission, **restart terminal** |
| No buttons found | Run with `--debug --once`, check `debug/mask_*.png` for blue detection |
| False positives (clicks wrong things) | Other blue rectangles on screen? Minimize non-Windsurf windows or adjust HSV range in script |
| Wrong monitor | Re-run and pick the correct screen number |

### Debug Mode

`--debug` saves two files per scan to `debug/`:
- **`mask_*.png`** — the HSV blue color mask (white = detected blue pixels)
- **`annotated_*.png`** — the screenshot with green rectangles around detected buttons

Check these to see exactly what the script is detecting.

## Files

```
tools/auto-clicker/
├── auto_click_run.py      # Main script — color-based detection
├── create_template.py     # (Legacy) Generates synthetic template PNGs
├── requirements.txt       # Python dependencies
├── README.md              # This file
├── templates/             # (Legacy) Template PNGs — no longer needed
├── debug/                 # Debug output from --debug flag (gitignored)
└── .venv/                 # Python virtual environment (gitignored)
```
