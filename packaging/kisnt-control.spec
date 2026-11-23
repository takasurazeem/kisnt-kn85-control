# PyInstaller spec: `uv run pyinstaller packaging/kisnt-control.spec`
import sys
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules("kisnt_control") + (["hidraw"] if sys.platform.startswith("linux") else ["hid"])
excludes = ["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick",
            "PySide6.QtQml", "PySide6.QtPdf", "PySide6.QtCharts", "PySide6.QtDataVisualization", "tkinter"]

a = Analysis(["launch.py"], pathex=["../src"], hiddenimports=hidden, excludes=excludes)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="KisntControl", console=False,
          icon=None)
coll = COLLECT(exe, a.binaries, a.datas, name="KisntControl")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Kisnt Control.app", bundle_identifier="io.github.kisnt-control",
                 info_plist={"NSHighResolutionCapable": True,
                             "NSMicrophoneUsageDescription": "Used by the music visualiser.",
                             "NSInputMonitoringUsageDescription": "Needed to talk to the keyboard."})
