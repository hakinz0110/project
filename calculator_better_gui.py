#!/usr/bin/env python3
"""
Improved Calculator GUI (Tkinter) with a better layout.

Features:
- Safe AST-based evaluation (same whitelist as before)
- Resizable window and responsive layout
- Large expression entry + result area
- Numeric keypad and operator buttons
- Right-side notebook with tabs: History, Variables, Functions
- Menu: File/Edit/View/Help with common actions
- Keyboard shortcuts: Enter (evaluate), Esc (clear entry), Ctrl-S (save history)
- Double-click history/variables/functions to insert into entry
"""
from __future__ import annotations
import ast
import operator
import math
import os
import sys
import readline
from typing import Any, Dict, List, Optional

# --- Configuration ---
HISTORY_FILE = os.path.expanduser("~/.simple_calc_history")
HISTORY_LIMIT = 1000

# Allowed operators and functions (same safe subset)
BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}
UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ALLOWED_FUNCS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "pow": pow,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "factorial": math.factorial,
}
ALLOWED_FUNCS = {k: v for k, v in _ALLOWED_FUNCS.items() if v is not None}

ALLOWED_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
    "tau": getattr(math, "tau", 2 * math.pi),
}

# --- Safe evaluator (minimal, robust) ---
class SafeEvaluator(ast.NodeVisitor):
    def __init__(self, variables: Optional[Dict[str, Any]] = None):
        self.vars: Dict[str, Any] = dict(variables or {})
        for k, v in ALLOWED_CONSTANTS.items():
            if k not in self.vars:
                self.vars[k] = v

    def eval_expr(self, expr: str) -> Any:
        expr = expr.strip()
        if not expr:
            raise ValueError("Empty expression")
        try:
            node = ast.parse(expr, mode="eval")
            return self.visit(node)
        except SyntaxError:
            # try exec to allow simple assignments
            try:
                node = ast.parse(expr, mode="exec")
            except SyntaxError as e:
                raise ValueError("Syntax error") from e
            result = None
            for stmt in node.body:
                if isinstance(stmt, ast.Assign):
                    if len(stmt.targets) != 1:
                        raise ValueError("Only single-target assignments allowed")
                    target = stmt.targets[0]
                    if not isinstance(target, ast.Name):
                        raise ValueError("Can only assign to variable names")
                    value = self.visit(stmt.value)
                    self.vars[target.id] = value
                    result = value
                elif isinstance(stmt, ast.Expr):
                    result = self.visit(stmt.value)
                else:
                    raise ValueError(f"Unsupported statement: {type(stmt).__name__}")
            return result

    def visit(self, node):
        method = "visit_" + node.__class__.__name__
        visitor = getattr(self, method, self.generic_visit)
        return visitor(node)

    def visit_Expression(self, node: ast.Expression):
        return self.visit(node.body)

    def visit_Module(self, node: ast.Module):
        res = None
        for stmt in node.body:
            res = self.visit(stmt)
        return res

    def visit_BinOp(self, node: ast.BinOp):
        left = self.visit(node.left)
        right = self.visit(node.right)
        op_type = type(node.op)
        if op_type in BIN_OPS:
            return BIN_OPS[op_type](left, right)
        raise ValueError(f"Unsupported binary operator: {op_type.__name__}")

    def visit_UnaryOp(self, node: ast.UnaryOp):
        operand = self.visit(node.operand)
        op_type = type(node.op)
        if op_type in UNARY_OPS:
            return UNARY_OPS[op_type](operand)
        raise ValueError(f"Unsupported unary operator: {op_type.__name__}")

    def visit_Call(self, node: ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only direct function calls are allowed")
        fname = node.func.id
        if fname not in ALLOWED_FUNCS:
            raise ValueError(f"Function '{fname}' is not allowed")
        func = ALLOWED_FUNCS[fname]
        if node.keywords:
            raise ValueError("Keyword arguments are not supported")
        args = [self.visit(a) for a in node.args]
        try:
            return func(*args)
        except Exception as e:
            raise ValueError(f"Function call error: {e}") from e

    def visit_Name(self, node: ast.Name):
        if isinstance(node.ctx, ast.Load):
            if node.id in self.vars:
                return self.vars[node.id]
            if node.id in ALLOWED_FUNCS:
                raise ValueError(f"Referencing function '{node.id}' is not allowed; call it instead")
            raise ValueError(f"Unknown variable: {node.id}")
        elif isinstance(node.ctx, ast.Store):
            return node.id
        else:
            raise ValueError("Unsupported Name context")

    def visit_Num(self, node: ast.Num):
        return node.n

    def visit_Constant(self, node: ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("Only numeric constants are allowed")

    def visit_Assign(self, node: ast.Assign):
        if len(node.targets) != 1:
            raise ValueError("Only single-target assignments allowed")
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            raise ValueError("Can only assign to names")
        value = self.visit(node.value)
        self.vars[target.id] = value
        return value

    def visit_Expr(self, node: ast.Expr):
        return self.visit(node.value)

    def generic_visit(self, node):
        raise ValueError(f"Unsupported expression: {node.__class__.__name__}")

# --- Calculator (history & integration) ---
class Calculator:
    def __init__(self):
        self.evaluator = SafeEvaluator()
        self.history: List[str] = []
        try:
            readline.read_history_file(HISTORY_FILE)
        except Exception:
            pass

    def add_history(self, expr: str):
        if not expr.strip():
            return
        self.history.append(expr)
        if len(self.history) > HISTORY_LIMIT:
            self.history = self.history[-HISTORY_LIMIT:]
        try:
            readline.write_history_file(HISTORY_FILE)
        except Exception:
            pass

    def save_history(self, path: Optional[str] = None):
        p = path or HISTORY_FILE
        try:
            with open(p, "a", encoding="utf-8") as f:
                for h in self.history:
                    f.write(h.rstrip() + "\n")
            return True, f"History appended to {p}"
        except Exception as e:
            return False, str(e)

    def load_history(self, path: Optional[str] = None):
        p = path or HISTORY_FILE
        try:
            with open(p, "r", encoding="utf-8") as f:
                lines = [l.rstrip("\n") for l in f if l.strip()]
            for l in lines:
                readline.add_history(l)
            return True, f"Loaded {len(lines)} lines from {p}"
        except Exception as e:
            return False, str(e)

# --- Improved GUI ---
def launch_better_gui(calc: Calculator):
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox, filedialog
    except Exception as e:
        raise RuntimeError("Tkinter not available") from e

    root = tk.Tk()
    root.title("Simple Calculator — Improved GUI")
    root.geometry("900x520")
    root.minsize(700, 420)

    # Top-level menu
    menu = tk.Menu(root)
    root.config(menu=menu)
    file_menu = tk.Menu(menu, tearoff=False)
    edit_menu = tk.Menu(menu, tearoff=False)
    view_menu = tk.Menu(menu, tearoff=False)
    help_menu = tk.Menu(menu, tearoff=False)

    menu.add_cascade(label="File", menu=file_menu)
    menu.add_cascade(label="Edit", menu=edit_menu)
    menu.add_cascade(label="View", menu=view_menu)
    menu.add_cascade(label="Help", menu=help_menu)

    def save_history_dialog():
        p = filedialog.asksaveasfilename(title="Save history as", defaultextension=".txt")
        if not p:
            return
        ok, msg = calc.save_history(p)
        messagebox.showinfo("Save history", msg if ok else f"Failed: {msg}")

    def load_history_dialog():
        p = filedialog.askopenfilename(title="Open history file")
        if not p:
            return
        ok, msg = calc.load_history(p)
        messagebox.showinfo("Load history", msg if ok else f"Failed: {msg}")

    file_menu.add_command(label="Save History...", command=save_history_dialog, accelerator="Ctrl+S")
    file_menu.add_command(label="Load History...", command=load_history_dialog)
    file_menu.add_separator()
    file_menu.add_command(label="Exit", command=root.quit)

    edit_menu.add_command(label="Clear Entry", command=lambda: entry_var.set(""), accelerator="Esc")
    edit_menu.add_command(label="Clear Variables", command=lambda: clear_vars(), accelerator="Ctrl+Shift+C")

    show_constants = tk.BooleanVar(value=True)
    show_history = tk.BooleanVar(value=True)
    show_vars = tk.BooleanVar(value=True)

    view_menu.add_checkbutton(label="Show Constants", variable=show_constants, state="disabled")  # constants always present
    view_menu.add_checkbutton(label="Show History Tab", variable=show_history)
    view_menu.add_checkbutton(label="Show Variables Tab", variable=show_vars)

    help_menu.add_command(label="About", command=lambda: messagebox.showinfo("About", "Simple Calculator\nSafe evaluator, improved GUI"))

    # Main layout: left (display + keypad), right (notebook)
    main = ttk.Frame(root, padding=(10, 10, 10, 10))
    main.grid(sticky="nsew")
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)

    # Configure grid: left column 2/3, right column 1/3
    main.columnconfigure(0, weight=3)
    main.columnconfigure(1, weight=2)
    main.rowconfigure(0, weight=1)

    # LEFT: Display + keypad
    left = ttk.Frame(main)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    left.columnconfigure(0, weight=1)
    left.rowconfigure(1, weight=1)

    # Expression entry and result
    entry_var = tk.StringVar()
    entry_font = ("Consolas", 18)
    entry = ttk.Entry(left, textvariable=entry_var, font=entry_font)
    entry.grid(row=0, column=0, columnspan=1, sticky="ew", pady=(0, 6))
    entry.focus()

    result_var = tk.StringVar()
    result_label = ttk.Label(left, textvariable=result_var, font=("Consolas", 14), foreground="#0b5", anchor="w")
    result_label.grid(row=1, column=0, sticky="ew", pady=(0, 8))

    # Keypad frame
    keypad = ttk.Frame(left)
    keypad.grid(row=2, column=0, sticky="nsew")
    for r in range(6):
        keypad.rowconfigure(r, weight=1)
    for c in range(4):
        keypad.columnconfigure(c, weight=1)

    # Helper to insert text at cursor
    def insert_text(s: str):
        pos = entry.index(tk.INSERT)
        entry.insert(pos, s)
        entry.icursor(pos + len(s))

    def backspace():
        pos = entry.index(tk.INSERT)
        if pos == 0:
            return
        entry.delete(pos - 1)
        entry.icursor(pos - 1)

    def clear_entry():
        entry_var.set("")
        result_var.set("")

    def evaluate_expr(_=None):
        expr = entry_var.get().strip()
        if not expr:
            return
        try:
            res = calc.evaluator.eval_expr(expr)
            calc.add_history(expr)
            result_var.set(str(res))
            refresh_history_list()
            refresh_vars_list()
        except Exception as e:
            result_var.set(f"Error: {e}")

    # Buttons layout (rows of buttons)
    btn_cfg = {"padx": 6, "pady": 6}
    buttons = [
        ("7", 0, 0), ("8", 0, 1), ("9", 0, 2), ("/", 0, 3),
        ("4", 1, 0), ("5", 1, 1), ("6", 1, 2), ("*", 1, 3),
        ("1", 2, 0), ("2", 2, 1), ("3", 2, 2), ("-", 2, 3),
        ("0", 3, 0), (".", 3, 1), ("(", 3, 2), (")", 3, 3),
        ("pi", 4, 0), ("e", 4, 1), ("^", 4, 2), ("+", 4, 3),
        ("C", 5, 0), ("⌫", 5, 1), ("=", 5, 2), ("Enter", 5, 3),
    ]
    # create buttons
    for (text, r, c) in buttons:
        def make_cmd(t=text):
            if t == "C":
                return lambda: clear_entry()
            if t == "⌫":
                return lambda: backspace()
            if t in ("=", "Enter"):
                return evaluate_expr
            if t == "^":
                return lambda: insert_text("**")
            if t in ("pi", "e"):
                return lambda: insert_text(t)
            return lambda: insert_text(t)
        b = ttk.Button(keypad, text=text, command=make_cmd(text))
        b.grid(row=r, column=c, sticky="nsew", **btn_cfg)

    # RIGHT: Notebook with History / Variables / Functions
    right = ttk.Frame(main)
    right.grid(row=0, column=1, sticky="nsew")
    right.columnconfigure(0, weight=1)
    right.rowconfigure(0, weight=1)

    notebook = ttk.Notebook(right)
    notebook.grid(row=0, column=0, sticky="nsew")

    # History tab
    hist_frame = ttk.Frame(notebook, padding=6)
    hist_frame.columnconfigure(0, weight=1)
    hist_frame.rowconfigure(0, weight=1)
    hist_list = tk.Listbox(hist_frame, height=20)
    hist_list.grid(row=0, column=0, sticky="nsew")
    hist_scroll = ttk.Scrollbar(hist_frame, orient="vertical", command=hist_list.yview)
    hist_list.configure(yscrollcommand=hist_scroll.set)
    hist_scroll.grid(row=0, column=1, sticky="ns")

    def refresh_history_list():
        hist_list.delete(0, tk.END)
        for h in reversed(calc.history[-200:]):
            hist_list.insert(tk.END, h)

    def history_double_click(event):
        sel = hist_list.curselection()
        if not sel:
            return
        expr = hist_list.get(sel[0])
        entry_var.set(expr)
        entry.icursor(tk.END)

    hist_list.bind("<Double-Button-1>", history_double_click)

    # Variables tab
    vars_frame = ttk.Frame(notebook, padding=6)
    vars_frame.columnconfigure(0, weight=1)
    vars_frame.rowconfigure(0, weight=1)
    vars_list = tk.Listbox(vars_frame, height=20)
    vars_list.grid(row=0, column=0, sticky="nsew")
    vars_scroll = ttk.Scrollbar(vars_frame, orient="vertical", command=vars_list.yview)
    vars_list.configure(yscrollcommand=vars_scroll.set)
    vars_scroll.grid(row=0, column=1, sticky="ns")

    def refresh_vars_list():
        vars_list.delete(0, tk.END)
        items = [(k, v) for k, v in calc.evaluator.vars.items() if k not in ALLOWED_CONSTANTS]
        for k, v in sorted(items):
            vars_list.insert(tk.END, f"{k} = {v}")

    def vars_double_click(event):
        sel = vars_list.curselection()
        if not sel:
            return
        txt = vars_list.get(sel[0])
        name = txt.split("=")[0].strip()
        entry_var.set(name)
        entry.icursor(tk.END)

    vars_list.bind("<Double-Button-1>", vars_double_click)

    # Functions tab
    funcs_frame = ttk.Frame(notebook, padding=6)
    funcs_frame.columnconfigure(0, weight=1)
    funcs_frame.rowconfigure(0, weight=1)
    funcs_list = tk.Listbox(funcs_frame, height=20)
    funcs_list.grid(row=0, column=0, sticky="nsew")
    funcs_scroll = ttk.Scrollbar(funcs_frame, orient="vertical", command=funcs_list.yview)
    funcs_list.configure(yscrollcommand=funcs_scroll.set)
    funcs_scroll.grid(row=0, column=1, sticky="ns")
    for f in sorted(ALLOWED_FUNCS.keys()):
        funcs_list.insert(tk.END, f + "()")

    def funcs_double_click(event):
        sel = funcs_list.curselection()
        if not sel:
            return
        txt = funcs_list.get(sel[0])
        name = txt.rstrip("()")
        insert_text(name + "(")
        entry.focus()

    funcs_list.bind("<Double-Button-1>", funcs_double_click)

    # Add tabs based on view toggles
    def rebuild_tabs():
        # remove all then add based on flags
        for tab in notebook.tabs():
            notebook.forget(tab)
        if show_history.get():
            notebook.add(hist_frame, text="History")
        if show_vars.get():
            notebook.add(vars_frame, text="Variables")
        notebook.add(funcs_frame, text="Functions")
    rebuild_tabs()

    # Status bar
    status = ttk.Label(root, text="Enter expression and press Enter to evaluate", anchor="w", padding=(6, 4))
    status.grid(row=1, column=0, sticky="ew")
    root.rowconfigure(1, weight=0)

    # Actions for menu or shortcuts
    def clear_vars():
        calc.evaluator.vars = {k: v for k, v in ALLOWED_CONSTANTS.items()}
        refresh_vars_list()
        result_var.set("Cleared variables")

    # Keyboard bindings
    root.bind("<Return>", evaluate_expr)
    root.bind("<KP_Enter>", evaluate_expr)
    root.bind("<Escape>", lambda e: clear_entry())
    root.bind("<Control-s>", lambda e: save_history_dialog())
    root.bind("<Control-S>", lambda e: save_history_dialog())
    root.bind("<Control-Shift-C>", lambda e: clear_vars())

    # Initial refresh
    refresh_history_list()
    refresh_vars_list()

    # Ensure notebook visibility updates if options change
    def on_view_change(*_):
        rebuild_tabs()
    show_history.trace_add("write", on_view_change)
    show_vars.trace_add("write", on_view_change)

    # Allow dragging double-click to paste into entry
    def listbox_context_menu(event, lb: tk.Listbox):
        try:
            sel = lb.curselection()[0]
        except Exception:
            return
        val = lb.get(sel)
        entry_var.set(val)
    # right-click paste for history/vars/funcs
    hist_list.bind("<Button-3>", lambda e: listbox_context_menu(e, hist_list))
    vars_list.bind("<Button-3>", lambda e: listbox_context_menu(e, vars_list))
    funcs_list.bind("<Button-3>", lambda e: listbox_context_menu(e, funcs_list))

    # Make widgets expand nicer on resize
    left.rowconfigure(2, weight=1)
    left.columnconfigure(0, weight=1)
    right.rowconfigure(0, weight=1)
    right.columnconfigure(0, weight=1)
    main.rowconfigure(0, weight=1)
    main.columnconfigure(0, weight=3)
    main.columnconfigure(1, weight=2)

    root.mainloop()

# --- Main entrypoint for script usage ---
def main(argv: Optional[List[str]] = None):
    argv = argv if argv is not None else sys.argv[1:]
    calc = Calculator()
    if argv and argv[0] in ("--gui", "-g"):
        launch_better_gui(calc)
        return
    if argv:
        expr = " ".join(argv)
        try:
            print(calc.evaluator.eval_expr(expr))
        except Exception as e:
            print("Error:", e)
            sys.exit(1)
        return
    # default: launch GUI if possible, otherwise REPL
    try:
        launch_better_gui(calc)
    except Exception:
        print("GUI unavailable; falling back to REPL.")
        repl(calc)

def repl(calc: Calculator):
    print("Simple Calculator REPL (safe). Type 'quit' to exit.")
    while True:
        try:
            s = input(">>> ").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            break
        if not s:
            continue
        if s.lower() in ("quit", "exit"):
            break
        try:
            res = calc.evaluator.eval_expr(s)
            calc.add_history(s)
            if res is not None:
                print(res)
        except Exception as e:
            print("Error:", e)

if __name__ == "__main__":
    main()
