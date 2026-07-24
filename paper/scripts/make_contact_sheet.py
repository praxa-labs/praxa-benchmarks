#!/usr/bin/env python3
"""Create labeled contact sheets for local visual publication QA."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def make_sheet(paths: list[Path], output: Path, columns: int = 3) -> None:
    thumb_width = 330
    label_height = 28
    margin = 18
    with Image.open(paths[0]) as first:
        ratio = first.height / first.width
    thumb_height = int(thumb_width * ratio)
    rows = math.ceil(len(paths) / columns)
    sheet = Image.new(
        "RGB",
        (
            columns * thumb_width + (columns + 1) * margin,
            rows * (thumb_height + label_height) + (rows + 1) * margin,
        ),
        "#DDE3E8",
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=16)
    for index, path in enumerate(paths):
        row, column = divmod(index, columns)
        x = margin + column * (thumb_width + margin)
        y = margin + row * (thumb_height + label_height + margin)
        with Image.open(path) as source:
            page = source.convert("RGB")
            page.thumbnail((thumb_width, thumb_height), Image.Resampling.LANCZOS)
            sheet.paste(page, (x, y + label_height))
        draw.text((x, y), path.stem, fill="#17324D", font=font)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=92)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int)
    parser.add_argument("--columns", type=int, default=3)
    args = parser.parse_args()
    paths = sorted(args.input_dir.glob("*.png"))
    end = args.end if args.end is not None else len(paths)
    selected = paths[args.start - 1 : end]
    if not selected:
        raise SystemExit("No pages selected")
    make_sheet(selected, args.output, args.columns)


if __name__ == "__main__":
    main()
