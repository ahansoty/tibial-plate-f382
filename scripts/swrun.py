"""swrun.py - run a SOLIDWORKS VBA macro (.swb/.swp) through ISldWorks::RunMacro2
with a watchdog that detects modal VBA / SOLIDWORKS dialogs, records their text,
dismisses them, and reports the outcome.

usage: python -u swrun.py <macro path> <module> <proc> [log file to print] [timeout s]
"""
import sys, os, time, threading
import pythoncom, win32com.client, win32gui, win32process, win32con
from win32com.client import VARIANT

BM_CLICK = 0x00F5


def sw_pids():
    import psutil  # optional
    return [p.pid for p in psutil.process_iter() if p.name().lower() == "sldworks.exe"]


def find_dialogs():
    """Return [(hwnd, title, text, buttons{label: hwnd})] for visible #32770 dialogs owned by SLDWORKS."""
    out = []

    def enum_top(h, _):
        if not win32gui.IsWindowVisible(h):
            return True
        if win32gui.GetClassName(h) != "#32770":
            return True
        _, pid = win32process.GetWindowThreadProcessId(h)
        try:
            import psutil
            if psutil.Process(pid).name().lower() != "sldworks.exe":
                return True
        except Exception:
            pass
        texts, buttons = [], {}

        def enum_child(c, __):
            cls = win32gui.GetClassName(c)
            txt = win32gui.GetWindowText(c)
            if cls == "Static" and txt.strip():
                texts.append(txt.strip())
            elif cls == "Button" and txt.strip():
                buttons[txt.strip()] = c
            return True

        win32gui.EnumChildWindows(h, enum_child, None)
        if not buttons:          # hidden template windows (no buttons) are not modal dialogs
            return True
        out.append((h, win32gui.GetWindowText(h), " | ".join(texts), buttons))
        return True

    win32gui.EnumWindows(enum_top, None)
    return out


def dismiss(dlg):
    h, title, text, buttons = dlg
    for label in ("&End", "OK", "&OK", "&No", "Cancel", "&Cancel", "&Continue"):
        if label in buttons:
            win32gui.SendMessage(buttons[label], BM_CLICK, 0, 0)
            return label
    return None


def run_macro(path, module, proc, log_path=None, timeout=900):
    result = {"ok": None, "err": None, "exc": None, "dialogs": []}

    def worker():
        pythoncom.CoInitialize()
        try:
            sw = win32com.client.Dispatch("SldWorks.Application")
            sw.Visible = True
            err = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
            result["ok"] = sw.RunMacro2(path, module, proc, 1, err)
            result["err"] = err.value
        except Exception as e:
            result["exc"] = repr(e)
        finally:
            pythoncom.CoUninitialize()

    t = threading.Thread(target=worker, daemon=True)
    t0 = time.time()
    t.start()
    while t.is_alive() and time.time() - t0 < timeout:
        time.sleep(1.5)
        for dlg in find_dialogs():
            label = dismiss(dlg)
            msg = f"DIALOG '{dlg[1]}': {dlg[2]}  -> clicked {label}"
            result["dialogs"].append(msg)
            print(msg, flush=True)
    elapsed = time.time() - t0
    if t.is_alive():
        print(f"TIMEOUT after {elapsed:.0f}s (macro still running)", flush=True)
    print(f"RunMacro2 -> {result['ok']}  err={result['err']}  exc={result['exc']}  elapsed={elapsed:.1f}s", flush=True)
    if log_path and os.path.exists(log_path):
        print("---- log ----", flush=True)
        print(open(log_path, encoding="utf-8", errors="replace").read(), flush=True)
    return result


if __name__ == "__main__":
    path, module, proc = sys.argv[1], sys.argv[2], sys.argv[3]
    log_path = sys.argv[4] if len(sys.argv) > 4 else None
    timeout = float(sys.argv[5]) if len(sys.argv) > 5 else 900
    run_macro(path, module, proc, log_path, timeout)
