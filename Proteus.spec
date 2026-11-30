# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 打包配置：便携版单文件 Proteus.exe（v0.9）
# 用法（仓库根目录）：.venv\Scripts\python.exe scripts\build_exe.py
import os
import sys

ROOT = SPECPATH  # 本 spec 放在仓库根目录
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "backend", "src"))

# 运行期资源随包一起打进 exe，解包到 sys._MEIPASS
datas = [
    (os.path.join(ROOT, "frontend", "dist"), "frontend/dist"),
    (os.path.join(ROOT, "backend", "migrations"), "backend/migrations"),
    (os.path.join(ROOT, "backend", "alembic.ini"), "backend"),
    (os.path.join(ROOT, ".env.example"), "."),
    (os.path.join(ROOT, "assets", "brand", "proteus.ico"), "assets/brand"),  # v0.9.4 图标（向导窗口/exe 共用）
]

# SQLAlchemy 的 MySQL 方言是运行时按 URL 动态加载的，静态分析抓不到，显式补上；
# setup_wizard（v0.9.5 首启向导）由 run.py 函数内延迟导入，显式声明确保打进包
hiddenimports = [
    "pymysql",
    "sqlalchemy.dialects.mysql",
    "sqlalchemy.dialects.mysql.pymysql",
    "setup_wizard",
]

a = Analysis(
    [os.path.join(ROOT, "backend", "run.py")],
    pathex=[os.path.join(ROOT, "backend"), os.path.join(ROOT, "backend", "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Proteus",
    icon=os.path.join(ROOT, "assets", "brand", "proteus.ico"),  # v0.9.4：exe 自带图标（circle 圆形底托变体）
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # 保留控制台窗口（日志可见；双击启动器需要）
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
