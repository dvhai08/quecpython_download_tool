# Build: python -m PyInstaller --noconfirm QuecPythonDownloadGUI.spec
from pathlib import Path

archives = [(str(p), 'exes') for p in Path(SPECPATH, 'exes').glob('*.tar.gz')]
a = Analysis(['QuecPythonDownloadGUI.py'], pathex=[], binaries=[], datas=archives,
             hiddenimports=['QuecPythonDownload'], hookspath=[], runtime_hooks=[], excludes=[])
pyz = PYZ(a.pure)
# Keep console bootloader for the worker's captured stdout; hide the GUI console.
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='QuecPythonDownloadGUI',
          console=True, hide_console='hide-early', debug=False, strip=False, upx=False)
