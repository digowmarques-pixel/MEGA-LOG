# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: pyinstaller packaging/megalog.spec --noconfirm
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(ROOT))
from megalog import __version__  # noqa: E402

APP_NAME = "Mega Log"
ICON = str(ROOT / "packaging" / ("icon.ico" if sys.platform == "win32" else "icon.png"))

binaries = []
ff_dir = ROOT / "vendor" / "ffmpeg"
if ff_dir.is_dir():
    for f in ff_dir.iterdir():
        if f.is_file() and f.name.lower().startswith("ffprobe"):
            binaries.append((str(f), "ffmpeg"))

excludes = [
    "tkinter", "matplotlib", "scipy", "pandas", "numpy", "IPython", "pytest",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtQuick", "PySide6.QtQml",
    "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtNetwork",
]

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=[],
    hiddenimports=["xxhash", "certifi"],
    excludes=excludes,
    noarchive=False,
)
# Poda do Qt: o app usa só QtCore/QtGui/QtWidgets.
_DROP = ("qt6quick", "qtquick", "qt6qml", "qtqml", "qt6pdf", "qtpdf", "qt6virtualkeyboard",
         "qtvirtualkeyboard", "opengl32sw", "qt6opengl", "qmltooling", "qt6shadertools",
         "qtshadertools", "qt6labs", "networkinformation", "/tls/", "\\tls\\")


def _keep(entry) -> bool:
    dest = entry[0].replace("\\", "/").lower()
    if any(k.replace("\\", "/") in dest for k in _DROP):
        return False
    if "/translations/" in dest and not dest.endswith(("_pt_br.qm", "_pt.qm")):
        return False
    return True


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="MegaLog",
    console=False,
    icon=ICON,
    upx=False,
    target_arch=None,
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="MegaLog")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=ICON,
        bundle_identifier="com.mega.megalog",
        version=__version__,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": __version__,
            "CFBundleVersion": __version__,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "NSRequiresAquaSystemAppearance": False,
            "NSRemovableVolumesUsageDescription": "O Mega Log lê os cartões das câmeras para copiar e verificar.",
            "NSNetworkVolumesUsageDescription": "O Mega Log grava as cópias e os relatórios no NAS.",
        },
    )
