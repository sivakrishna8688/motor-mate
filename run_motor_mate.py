"""Motor Mate launcher: the entry point of the packaged program (Motor Mate.exe).

It starts the Streamlit app that is bundled inside the program and opens it in the browser.
config.py is NOT bundled: it is read from the folder that holds Motor Mate.exe, so the
MySQL server settings can be changed with Notepad, without rebuilding.
"""
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    BUNDLE = Path(sys._MEIPASS)                 # app files unpacked by PyInstaller
    HOME = Path(sys.executable).resolve().parent  # folder with Motor Mate.exe and config.py
else:                                           # running from source: python packaging/run_motor_mate.py
    BUNDLE = HOME = Path(__file__).resolve().parent.parent

APP_DIR = BUNDLE                                # app.py, assets/, database/, .streamlit/


def main() -> int:
    if not (HOME / "config.py").exists():
        print(f"config.py is missing. Put it next to the program, in:\n  {HOME}")
        input("Press Enter to close.")
        return 1
    sys.path.insert(0, str(HOME))               # import config from the program's folder
    os.environ["PYTHONPATH"] = str(HOME)
    os.chdir(APP_DIR)                           # Streamlit reads .streamlit/config.toml (theme) from here

    from streamlit.web import cli as stcli
    sys.argv = [
        "streamlit", "run", str(APP_DIR / "app.py"),
        "--global.developmentMode=false",
        "--server.headless=false",
        "--server.address=localhost",
        "--server.port=8501",
        "--server.fileWatcherType=none",
        "--browser.serverAddress=localhost",
        "--browser.gatherUsageStats=false",
    ]
    print("Starting Motor Mate... your browser will open at http://localhost:8501")
    print("Keep this window open while you use Motor Mate. Close it to stop.")
    return stcli.main()


if __name__ == "__main__":
    sys.exit(main())
