"""图表基础设施（03 §11）：中文字体回退、300 dpi PNG + PDF、caption.md。"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.font_manager as font_manager  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

OUTPUT_DIR = Path("outputs")
FIGURES_DIR = OUTPUT_DIR / "figures"

#: 首选中文字体；缺失时回退 DejaVu Sans，并在 caption 里注明（03 §11）
CN_FONT = "Microsoft YaHei"


def setup_style() -> str:
    """设定字体与负号；返回实际使用的字体名。"""
    available = {item.name for item in font_manager.fontManager.ttflist}
    font = CN_FONT if CN_FONT in available else "DejaVu Sans"
    plt.rcParams["font.sans-serif"] = [font, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.25
    return font


def save_figure(figure, name: str, caption: str, *, font: str | None = None) -> tuple[Path, Path]:
    """存 PNG + PDF，同时写一行 caption（含数据来源）。"""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    png = FIGURES_DIR / f"{name}.png"
    pdf = FIGURES_DIR / f"{name}.pdf"
    figure.savefig(png, dpi=300, bbox_inches="tight")
    figure.savefig(pdf, bbox_inches="tight")
    suffix = "" if font in (None, CN_FONT) else f"\n\n> 字体回退为 {font}（系统缺中文字体），图中文字为英文占位。"
    (FIGURES_DIR / f"{name}.caption.md").write_text(caption + suffix + "\n", encoding="utf-8")
    plt.close(figure)
    return png, pdf
