# PyInstaller recipe for the installed game.  Run from the project folder:
#     pyinstaller installer/twenty.spec --noconfirm
# Needs the built page first:  cd frontend && npm ci && npm run generate
# Result: dist/TwentyQuestions/  (the Windows and Linux installers package this folder)
#
# Inside: Python, the libraries, the backend and the built page.  NOT inside: .env, any key, tests, reports/, data/.

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
WEB = ROOT / "frontend" / ".output" / "public"
if not (WEB / "index.html").exists():
    raise SystemExit("Build the page first: cd frontend && npm ci && npm run generate")

a = Analysis(
    [str(ROOT / "installer" / "run_game.py")],
    pathex=[str(ROOT)],
    datas=[(str(WEB), "web")],
    hiddenimports=collect_submodules("uvicorn") + ["langgraph.checkpoint.sqlite", "aiosqlite"],
    excludes=["psycopg", "psycopg_pool", "psycopg_binary", "langgraph.checkpoint.postgres",
              "pytest", "IPython", "matplotlib", "numpy.tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="TwentyQuestions",
    console=False,                       # the launcher shows its own small window
    icon=str(ROOT / "installer" / "icon.ico") if sys.platform == "win32" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="TwentyQuestions")
