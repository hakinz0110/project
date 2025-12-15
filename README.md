# Simple Calculator (Improved GUI)

This repository contains a safe, AST-based Python calculator with an improved Tkinter GUI.

Features
- Safe expression evaluation (whitelisted operators and math functions).
- Interactive GUI with numeric keypad, history, variables, and functions pane.
- REPL fallback when GUI isn't available.
- Persistent history (~/.simple_calc_history).

Files
- calculator_better_gui.py — main script with GUI and evaluator.

Requirements
- Python 3.8+
- Tkinter (on Debian/Ubuntu: `sudo apt install python3-tk`)

Usage
1. Clone the repo:
   git clone https://github.com/hakinz0110/project.git
   cd project

2. Run the GUI (recommended):
   python3 calculator_better_gui.py --gui

3. Or run the REPL / evaluate a single expression:
   python3 calculator_better_gui.py
   python3 calculator_better_gui.py "2 * (3 + 4)"

Notes
- The GUI requires Tkinter; the script falls back to a command-line REPL if Tkinter is not available.
- History is saved to `~/.simple_calc_history` when using the built-in save options.

License
MIT License — see LICENSE file (not included). If you want, I can add a LICENSE file.
