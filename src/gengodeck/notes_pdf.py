"""Plain, paginated PDF exports of the notes stored in a saved presentation."""
from pathlib import Path
import re

import cairocffi as cairo
from pptx import Presentation

from .rendering.tokens import FONT


# Wrap notes at word boundaries, allowing CJK and long tokens to break within a line.
def _wrap(context, text, width):
    lines = []
    for paragraph in text.expandtabs(4).splitlines():
        current = ''
        for token in re.findall(r'[\u2e80-\uffef]|[^\S\n]+|[^\s\u2e80-\uffef]+', paragraph):
            if context.text_extents(current + token)[4] <= width:
                current += token
                continue
            if current.strip():
                lines.append(current.rstrip())
                current = ''
            for char in token.lstrip():
                if current and context.text_extents(current + char)[4] > width:
                    lines.append(current)
                    current = ''
                current += char
        lines.append(current.rstrip())
    return lines


# Paint an unthemed notes page with black text on a white background.
def _paint_page(context):
    context.set_source_rgb(1, 1, 1)
    context.paint()
    context.set_source_rgb(0, 0, 0)


# Flow final slide notes with prominent headers and no slide-based page breaks.
def export_notes(input_path, output_path, mode):
    if mode not in ('mobile', 'print'):
        raise ValueError('notes mode must be mobile or print')
    presentation = Presentation(input_path)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode == 'mobile':
        width, height, margin, size = 360, 640, 16, 18
    else:
        width, height, margin, size = 595.2756, 841.8898, 42, 11
    leading = size * 1.5
    header_size = size * 1.25
    top = margin + header_size
    surface = cairo.PDFSurface(str(target), width, height)
    try:
        context = cairo.Context(surface)
        context.select_font_face(FONT)
        context.set_font_size(size)
        _paint_page(context)
        y = top
        for number, slide in enumerate(presentation.slides, 1):
            frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
            text = frame.text if frame is not None else ''
            if not text.strip():
                continue
            lines = _wrap(context, text, width - 2 * margin)
            if y > top:
                y += leading * 0.6
            # Keep the larger header with at least the first line of its notes.
            if y + leading * 1.4 > height - margin:
                context.show_page()
                _paint_page(context)
                y = top
            context.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            context.set_font_size(header_size)
            context.move_to(margin, y)
            context.show_text(f'Slide {number}')
            y += leading * 1.4
            context.select_font_face(FONT)
            context.set_font_size(size)
            for line in lines:
                if y > height - margin:
                    context.show_page()
                    _paint_page(context)
                    y = top
                context.move_to(margin, y)
                context.show_text(line)
                y += leading
        context.show_page()
    finally:
        surface.finish()
    print(f'Saved {target.name}: {mode} presenter notes PDF.')
    return target


# Derive an existing deck's notes filename from its recorded presentation language.
def existing_notes_target(input_path, output_base):
    locale = Presentation(input_path).core_properties.language
    if not locale:
        raise ValueError('PPTX notes export requires a language in presentation properties')
    base = Path(output_base)
    stem = base.stem
    if Path(input_path) == base:
        stem = stem.removesuffix('_' + locale)
    return base.with_name(f'{stem}_notes_{locale}.pdf')
