"""Select and compose slide previews rendered through SVG and CairoSVG."""
from pathlib import Path
import re

from PIL import Image
from pptx import Presentation

from .rendering.svg import render_slide


# Parse one-based slide selectors and an optional columns-by-rows grid.
def parse_selection(value):
    selection, separator, grid = value.partition(';')
    slides = []
    for item in selection.split(','):
        if not re.fullmatch(r'[1-9]\d*(?:-[1-9]\d*)?', item.strip()):
            raise ValueError('screenshot slides must be positive numbers, ranges, or comma-separated lists')
        bounds = list(map(int, item.strip().split('-')))
        start, end = bounds[0], bounds[-1]
        if end < start:
            raise ValueError('screenshot ranges must be ascending')
        if end - start > 10000:
            raise ValueError('screenshot range is too large')
        for number in range(start, end + 1):
            if number not in slides:
                slides.append(number)
    dimensions = None
    if separator:
        if not re.fullmatch(r'[1-9]\d*x[1-9]\d*', grid):
            raise ValueError('screenshot grid must be columns x rows, for example 2x2')
        columns, rows = map(int, grid.split('x'))
        if columns * rows > 256:
            raise ValueError('screenshot grid must contain at most 256 cells')
        dimensions = columns, rows
    return slides, dimensions


# Export selected slides individually or in paginated grids, preserving requested order.
def export_screenshots(source, selection, output):
    output = Path(output)
    slides, grid = parse_selection(selection)
    prs = Presentation(source)
    if max(slides) > len(prs.slides):
        raise ValueError(f'screenshot slide {max(slides)} exceeds deck length ({len(prs.slides)})')
    if output.suffix.lower() != '.png':
        raise ValueError('screenshot output must end in .png')
    output.parent.mkdir(parents=True, exist_ok=True)
    written = []
    if grid:
        columns, rows = grid
        capacity = columns * rows
        pages = (len(slides) + capacity - 1) // capacity
        for page in range(pages):
            images = [render_slide(prs, prs.slides[n - 1]) for n in slides[page * capacity:(page + 1) * capacity]]
            width, height = images[0].size
            canvas = Image.new('RGB', (columns * width, rows * height), '#E5E7EB')
            for index, image in enumerate(images):
                canvas.paste(image, ((index % columns) * width, (index // columns) * height))
            target = output if pages == 1 else output.with_name(f'{output.stem}_{page + 1}.png')
            canvas.save(target)
            written.append(target)
    else:
        for number in slides:
            target = output.with_name(f'{output.stem}_{number}.png')
            render_slide(prs, prs.slides[number - 1]).save(target)
            written.append(target)
    for target in written:
        print(f'Saved {target} (SVG preview, not an Office render)')
    return written
