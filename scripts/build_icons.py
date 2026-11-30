"""Proteus 图标管线：从 assets/brand/proteus.svg 生成全套图标产物（v0.9.4）。

原件 `assets/brand/proteus.svg` 是 680x400 宽画布 + C2PA 溯源元数据，保持不动；
本脚本以其中的 320x320 圆角方底托为基准，程序化生成精简 SVG 并光栅化：

产物：
    frontend/public/favicon.svg           web 标签页图标（SVG 矢量，始终用 default 桌面同款）
    frontend/public/favicon-32.png        旧环境 PNG 兜底（32px）
    frontend/public/apple-touch-icon.png  iOS/书签图标（180px）
    assets/brand/proteus.ico              Windows 图标 16-256 全档（exe / 快捷方式 / 安装器共用）

桌面变体（--variant，GitHub 与 GitHub Desktop 的关系：同图形、不同容器）：
    default  圆角方靛蓝底托，与 web 完全一致（推荐：一致性最强）
    circle   圆形底托，其余不变（轮廓差异最大，"家族相似、两个产品"）
    light    白色底托，白色线条改靛蓝（深色任务栏上对比度高）

用法（仓库根目录）：
    .venv\\Scripts\\python.exe scripts\\build_icons.py [--variant default|circle|light]

依赖（dev extras）：resvg_py（SVG 光栅化）、Pillow（ICO 组帧 / 缩放）。
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BRAND_DIR = ROOT / "assets" / "brand"
PUBLIC_DIR = ROOT / "frontend" / "public"

INDIGO = "#1E2A5E"
TEAL = "#2DD4BF"
YELLOW = "#FBBF24"
PINK = "#FB7185"
SKY = "#7DD3FC"

ICO_SIZES = (256, 128, 64, 48, 32, 24, 16)


def tile_svg(variant: str = "default") -> str:
    """320x320 命名空间下的图标 SVG（从原件 680x400 画布裁出底托并平移到原点）。

    变体只换容器与线色，图形（核心环 + 三卫星 + 波浪）保持一致。
    """
    if variant == "circle":
        container = f'<circle cx="160" cy="160" r="160" fill="{INDIGO}"/>'
    elif variant == "light":
        container = '<rect width="320" height="320" rx="72" fill="#FFFFFF"/>'
    else:
        container = f'<rect width="320" height="320" rx="72" fill="{INDIGO}"/>'

    # light 变体：白色线条/环换成靛蓝，中心点换白（否则环+点同色糊成一团）
    ring = INDIGO if variant == "light" else "#FFFFFF"
    ink = INDIGO if variant == "light" else "#FFFFFF"
    dot = "#FFFFFF" if variant == "light" else INDIGO

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320">
  <title>Proteus</title>
  {container}
  <circle cx="160" cy="160" r="85" fill="none" stroke="{ink}" stroke-opacity="0.25" stroke-width="1.5" stroke-dasharray="4 6"/>
  <line x1="160" y1="126" x2="160" y2="91" stroke="{ink}" stroke-opacity="0.7" stroke-width="3" stroke-linecap="round"/>
  <line x1="189.4" y1="177" x2="219.7" y2="194.5" stroke="{ink}" stroke-opacity="0.7" stroke-width="3" stroke-linecap="round"/>
  <line x1="130.6" y1="177" x2="100.3" y2="194.5" stroke="{ink}" stroke-opacity="0.7" stroke-width="3" stroke-linecap="round"/>
  <circle cx="160" cy="160" r="34" fill="{ring}"/>
  <circle cx="160" cy="160" r="13" fill="{dot}"/>
  <circle cx="160" cy="75" r="16" fill="{TEAL}"/>
  <rect x="219.6" y="188.5" width="28" height="28" rx="6" fill="{YELLOW}"/>
  <path d="M86.4 187 L101 213 L71.8 213 Z" fill="{PINK}" stroke="{PINK}" stroke-width="4" stroke-linejoin="round"/>
  <path d="M70 282 Q100 264 130 282 T190 282 T250 282" fill="none" stroke="{SKY}" stroke-width="4" stroke-linecap="round" stroke-opacity="0.85"/>
</svg>'''


def lite_svg(variant: str = "default") -> str:
    """小尺寸精简版（24px 档）：去掉虚线轨道与波浪，保核心 + 连线 + 三卫星。"""
    full = tile_svg(variant)
    drop = ('<circle cx="160" cy="160" r="85"', '<path d="M70 282')
    lines = [ln for ln in full.splitlines() if not ln.strip().startswith(drop)]
    return "\n".join(lines)


def mini_svg(variant: str = "default") -> str:
    """16px 档：在 lite 基础上放大三卫星、加粗连线（缩到 16px 后仍有存在感）。"""
    if variant == "circle":
        container = f'<circle cx="160" cy="160" r="160" fill="{INDIGO}"/>'
    elif variant == "light":
        container = '<rect width="320" height="320" rx="72" fill="#FFFFFF"/>'
    else:
        container = f'<rect width="320" height="320" rx="72" fill="{INDIGO}"/>'
    ring = INDIGO if variant == "light" else "#FFFFFF"
    ink = INDIGO if variant == "light" else "#FFFFFF"
    dot = "#FFFFFF" if variant == "light" else INDIGO
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320">
  <title>Proteus</title>
  {container}
  <line x1="160" y1="122" x2="160" y2="87" stroke="{ink}" stroke-opacity="0.8" stroke-width="5" stroke-linecap="round"/>
  <line x1="191" y1="176" x2="221" y2="193" stroke="{ink}" stroke-opacity="0.8" stroke-width="5" stroke-linecap="round"/>
  <line x1="129" y1="176" x2="99" y2="193" stroke="{ink}" stroke-opacity="0.8" stroke-width="5" stroke-linecap="round"/>
  <circle cx="160" cy="160" r="36" fill="{ring}"/>
  <circle cx="160" cy="160" r="13" fill="{dot}"/>
  <circle cx="160" cy="72" r="23" fill="{TEAL}"/>
  <rect x="214.6" y="183.5" width="38" height="38" rx="8" fill="{YELLOW}"/>
  <path d="M86.4 184.1 L106.4 217.6 L66.4 217.6 Z" fill="{PINK}" stroke="{PINK}" stroke-width="5" stroke-linejoin="round"/>
</svg>'''


def render(svg: str, px: int) -> Image.Image:
    import resvg_py

    png = resvg_py.svg_to_bytes(svg_string=svg, width=px, height=px)
    if isinstance(png, list):
        png = bytes(png)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def build_frames(variant: str) -> dict[int, Image.Image]:
    """各 ICO 档位帧：大档全细节直接缩（LANCZOS），16/24 用精简版保可读性。"""
    full = render(tile_svg(variant), 256)
    lite = render(lite_svg(variant), 256)
    mini = render(mini_svg(variant), 256)
    frames: dict[int, Image.Image] = {}
    for s in (256, 128, 64, 48, 32):
        frames[s] = full if s == 256 else full.resize((s, s), Image.LANCZOS)
    frames[24] = lite.resize((24, 24), Image.LANCZOS)
    frames[16] = mini.resize((16, 16), Image.LANCZOS)
    return frames


def write_web_assets(frames_default: dict[int, Image.Image]) -> None:
    """web 侧产物始终用 default 变体（用户 SVG 原设计）。"""
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    (PUBLIC_DIR / "favicon.svg").write_text(tile_svg("default"), encoding="utf-8")
    frames_default[32].save(PUBLIC_DIR / "favicon-32.png")
    frames_default[256].resize((180, 180), Image.LANCZOS).save(PUBLIC_DIR / "apple-touch-icon.png")


def write_ico(variant: str, frames: dict[int, Image.Image]) -> None:
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    out = BRAND_DIR / "proteus.ico"
    base = frames[256]
    appended = [frames[s] for s in ICO_SIZES[1:]]
    base.save(out, format="ICO", append_images=appended, sizes=[(s, s) for s in ICO_SIZES])
    # 自检：重开确认各档位帧齐全
    with Image.open(out) as ico:
        got = sorted(ico.info.get("sizes") or [], reverse=True)
    print(f"proteus.ico 帧：{got}")


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 Proteus 全套图标")
    parser.add_argument("--variant", choices=["default", "circle", "light"], default="default",
                        help=".ico 桌面变体（web 产物恒为 default）")
    args = parser.parse_args()

    default_frames = build_frames("default")
    write_web_assets(default_frames)
    write_ico(args.variant, default_frames if args.variant == "default" else build_frames(args.variant))
    print(f"完成：web → {PUBLIC_DIR}，ico 变体 → {args.variant}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
