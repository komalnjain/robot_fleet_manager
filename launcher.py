"""
launcher.py  –  KOMAL3 FM Single Entry Point
=============================================
Place this file in the KOMAL3 FM root folder (parent of FM_latest/ and
server-client_code_prajwal/).

Starts all three services:
  1. FastAPI/Uvicorn HTTP server   (server-client_code/client.py  → port 8000)
  2. TCP Fleet Manager             (FM_latest/communication.py            → port 65430)
  3. PyQt5 GUI                     (FM_latest/main.py  — runs on main thread)

Run in dev:
    python launcher.py

Build EXE:
    pyinstaller --onefile --windowed --name KOMAL3_FM launcher.py
"""

import sys
import os
import threading
import time
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# Resolve root (works in .py and inside PyInstaller EXE)
# ─────────────────────────────────────────────────────────────────────────────
if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).parent          # next to the .exe
else:
    ROOT = Path(__file__).resolve().parent      # next to launcher.py

FM_DIR     = ROOT / "FM_latest"
CLIENT_DIR = ROOT / "server-client_code"

# Add both source dirs to sys.path so imports work
for p in [str(ROOT), str(FM_DIR), str(CLIENT_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

# ─────────────────────────────────────────────────────────────────────────────
# Patch CSV_BASE_DIR env-var BEFORE client.py is imported
# client.py reads this at module level, so it must be set first.
# ─────────────────────────────────────────────────────────────────────────────
_data_dir    = FM_DIR / "data"
_device_logs = _data_dir / "device_logs"
_disp_logs   = _data_dir / "dispatcher_printing_logs"
_device_logs.mkdir(parents=True, exist_ok=True)
_disp_logs.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("CSV_BASE_DIR", str(_device_logs))
os.environ.setdefault("PATH_CSV_DIR", str(_device_logs))

# ─────────────────────────────────────────────────────────────────────────────
# SERVICE 1 — FastAPI / Uvicorn  (server-client_code_prajwal/client.py)
# ─────────────────────────────────────────────────────────────────────────────
def _start_fastapi():
    try:
        import uvicorn
        import importlib.util, types

        spec = importlib.util.spec_from_file_location(
            "client",
            str(CLIENT_DIR / "client.py")
        )
        client_module: types.ModuleType = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
        spec.loader.exec_module(client_module)                                     # type: ignore[union-attr]

        fastapi_app = client_module.app     # the FastAPI() instance inside client.py

        print("[LAUNCHER] FastAPI starting on port 8000 …")
        uvicorn.run(
            fastapi_app,
            host="0.0.0.0",
            port=8000,
            log_level="warning",    # change to "info" while debugging
            # reload=False is mandatory — reload doesn't work inside threads/EXE
        )
    except Exception as exc:
        print(f"[LAUNCHER][ERROR] FastAPI crashed: {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# SERVICE 2 — TCP Fleet Manager  (FM_latest/communication.py)
# ─────────────────────────────────────────────────────────────────────────────
def _start_fleet_manager():
    try:
        import importlib.util, types

        spec = importlib.util.spec_from_file_location(
            "communication",
            str(FM_DIR / "communication.py")
        )
        comm_module: types.ModuleType = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
        spec.loader.exec_module(comm_module)                                     # type: ignore[union-attr]

        print("[LAUNCHER] Fleet Manager TCP starting on port 65430 …")
        comm_module.start_fleet_manager()   # blocks until stopped
    except Exception as exc:
        print(f"[LAUNCHER][ERROR] Fleet Manager crashed: {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# SERVICE 3 — PyQt5 GUI  (FM_latest/main.py)
# Must run on the MAIN thread — Qt requires this.
# ─────────────────────────────────────────────────────────────────────────────
def _run_gui():
    # Start the two background services first
    threading.Thread(target=_start_fastapi,      name="FastAPI",       daemon=True).start()
    threading.Thread(target=_start_fleet_manager, name="FleetManager", daemon=True).start()

    # Brief pause so TCP/HTTP servers bind their ports before the GUI loads
    time.sleep(1.5)

    # Now launch the PyQt5 app — this blocks until the window is closed
    try:
        import importlib.util, types, runpy

        # FM_latest/main.py uses:
        #   if __name__ == "__main__": main()  OR  app = WarehouseApp(sys.argv); app.run()
        # We run it as __main__ so that block executes correctly.
        runpy.run_path(str(FM_DIR / "main.py"), run_name="__main__")

    except SystemExit:
        pass    # normal Qt exit via sys.exit()
    except Exception as exc:
        print(f"[LAUNCHER][ERROR] GUI crashed: {exc}")
        raise


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    _run_gui()
    