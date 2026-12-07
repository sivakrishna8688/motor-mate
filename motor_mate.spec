# PyInstaller recipe for Motor Mate.  Build with:  pyinstaller --noconfirm packaging/motor_mate.spec
# (run from the motor_mate folder; build_exe.cmd does this on Windows)
#
# Result: dist/Motor Mate/  - a folder with "Motor Mate.exe" (Windows) plus its support files.
# config.py is copied next to the program and is NOT bundled, so server settings stay editable.
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
APP_MODULES = ["app", "data", "theme", "nav", "analytics", "invoice_pdf", "views_customer", "views_owner"]

# The app's own files at the bundle root: bundled modules see the root as their folder,
# so assets/ and database/ must sit there too.
datas = [(os.path.join(ROOT, f"{m}.py"), ".") for m in APP_MODULES]
datas += [
    (os.path.join(ROOT, "assets"), "assets"),
    (os.path.join(ROOT, "database", "motor_mate_schema.sql"), "database"),
    (os.path.join(ROOT, ".streamlit", "config.toml"), ".streamlit"),
]
# Libraries that ship data files or are looked up by package metadata.
datas += collect_data_files("streamlit") + copy_metadata("streamlit")
datas += collect_data_files("altair") + collect_data_files("reportlab") + collect_data_files("tzdata")
for pkg in ("mysql-connector-python", "altair", "pandas", "numpy", "pyarrow", "reportlab", "tzdata"):
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

hiddenimports = (
    APP_MODULES
    + collect_submodules("streamlit")
    + collect_submodules("mysql.connector")
    + collect_submodules("reportlab")
    + collect_submodules("tzdata")
    + ["altair", "pandas", "zoneinfo"]
)

a = Analysis(
    [os.path.join(SPECPATH, "run_motor_mate.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["config", "tkinter", "matplotlib", "IPython", "pytest"],  # config.py lives next to the program
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Motor Mate",
    console=True,          # the window shows the address and stops the app when closed
    icon=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Motor Mate")
