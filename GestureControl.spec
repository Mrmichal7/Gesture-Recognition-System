# PyInstaller build of GestureControl.exe:  pyinstaller GestureControl.spec
# The hand model must be in models/ first (python -m src.hand_detector downloads it).
import os

from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all("mediapipe")

model = os.path.join("models", "hand_landmarker.task")
if os.path.exists(model):
    datas.append((model, "models"))
else:
    print("WARNING: models/hand_landmarker.task not found - the exe will download it on first run")

a = Analysis(
    ["gesture_control.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="GestureControl",
    icon=os.path.join("assets", "icon.ico"),
    console=True,      # the console shows status messages and errors
    upx=False,
)
