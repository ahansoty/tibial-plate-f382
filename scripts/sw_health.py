"""Ensure a healthy SOLIDWORKS session with the Simulation add-in available; restart if needed."""
import win32com.client, time, psutil, subprocess, sys, threading
import swrun

def _dialog_watchdog():
    """Dismiss SOLIDWORKS modal dialogs for as long as this script runs (COM calls block behind them)."""
    while True:
        try:
            for d in swrun.find_dialogs():
                print("watchdog: dialog", repr(d[1]), repr(d[2]), "->", swrun.dismiss(d), flush=True)
        except Exception:
            pass
        time.sleep(2)
threading.Thread(target=_dialog_watchdog, daemon=True).start()
SIM = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.dll"
def sim_ok(sw):
    try:
        r = sw.LoadAddIn(SIM)
        a = sw.GetAddInObject("SldWorks.Simulation")
        cw = a.CosmosWorks if a is not None else None
        print("LoadAddIn", r, "addin", a is not None, "CosmosWorks", cw is not None)
        return cw is not None
    except Exception as e:
        print("sim probe error", e); return False
def get_sw():
    for attempt in range(6):
        try:
            sw = win32com.client.Dispatch("SldWorks.Application"); sw.Visible = True
            sw.RevisionNumber; return sw
        except Exception as e:
            print("dispatch retry", attempt, e)
            for d in swrun.find_dialogs(): print("dialog:", d[1], d[2]); swrun.dismiss(d)
            time.sleep(5)
    return None
def restart():
    subprocess.run(["taskkill", "/F", "/IM", "SLDWORKS.EXE"], capture_output=True)
    for i in range(30):
        if not any(p.name().lower() == "sldworks.exe" for p in psutil.process_iter()): break
        time.sleep(1)
    time.sleep(3)
    sw = get_sw()
    for i in range(10):
        ds = swrun.find_dialogs()
        for d in ds: print("startup dialog:", d[1], d[2]); swrun.dismiss(d)
        if not ds: break
        time.sleep(2)
    return sw
sw = get_sw()
if sw is None or not sim_ok(sw):
    print("restarting SOLIDWORKS")
    sw = restart()
    print("after restart:", sim_ok(sw))
d = sw.ActiveDoc; n = 0
while d is not None and n < 10:
    sw.CloseDoc(d.GetTitle); n += 1; d = sw.ActiveDoc
sw.UnloadAddIn(SIM)
print("healthy; closed", n, "docs; Simulation add-in unloaded for a clean macro start")
