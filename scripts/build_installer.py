"""构建 Inno Setup 安装包（v0.9.6 发布物之二）。

用法（仓库根目录）:
    .\\.venv\\Scripts\\python.exe scripts\\build_installer.py

前置:
    - 已跑 scripts\\build_exe.py 产出 dist\\Proteus.exe（安装器把它作为唯一安装内容）
    - 已装 Inno Setup 6:  winget install JRSoftware.InnoSetup
    - installer\\ChineseOverride.isl（自写中文覆盖，随仓库提交，无第三方依赖）

产物:
    dist\\Proteus-Setup-<版本>.exe   版本号读自 backend\\pyproject.toml
    并打印两个发布物的 SHA256，可直接贴进 GitHub Release 说明。
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISS = ROOT / "installer" / "proteus.iss"
PORTABLE = ROOT / "dist" / "Proteus.exe"

ISCC_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
]


def find_iscc() -> Path | None:
    which = shutil.which("ISCC")
    if which:
        return Path(which)
    for cand in ISCC_CANDIDATES:
        if cand.exists():
            return cand
    return None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    try:
        version = tomllib.loads(
            (ROOT / "backend" / "pyproject.toml").read_text(encoding="utf-8")
        )["project"]["version"]
    except (OSError, KeyError) as exc:
        print(f"读不到版本号（backend/pyproject.toml）：{exc}")
        return 1

    if not PORTABLE.exists():
        print("dist/Proteus.exe 不存在。先运行：.venv\\Scripts\\python.exe scripts\\build_exe.py")
        return 1
    iscc = find_iscc()
    if iscc is None:
        print("未找到 ISCC.exe。请先安装 Inno Setup 6：winget install JRSoftware.InnoSetup")
        return 1

    cmd = [str(iscc), f"/DAPP_VERSION={version}", str(ISS)]
    print("+ " + " ".join(cmd))
    if subprocess.run(cmd, cwd=str(ROOT), check=False).returncode != 0:
        return 1

    setup_out = ROOT / "dist" / f"Proteus-Setup-{version}.exe"
    if not setup_out.exists():
        print(f"编译完成但未找到产物：{setup_out}")
        return 1

    print()
    print("两个发布物与 SHA256（可直接贴进 GitHub Release 说明）：")
    for f in (PORTABLE, setup_out):
        print(f"  {f.name}")
        print(f"    SHA256  {sha256(f)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
