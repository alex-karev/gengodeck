"""SVG previews of built slide geometry, independent of Office rendering."""
import base64
from functools import lru_cache
from html import escape
from io import BytesIO
import subprocess

import cairosvg
from PIL import Image, ImageFont
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.text.text import _Run
from pptx.oxml.ns import qn


# Resolve explicit slide colors while allowing unsupported theme colors to fall back.
def color(value, fallback):
    try:
        return '#' + str(value.rgb) if value.type else fallback
    except (AttributeError, ValueError):
        return fallback


# Read solid fills without treating transparent shapes as opaque surfaces.
def fill_color(fill, fallback='none'):
    try:
        return color(fill.fore_color, fallback) if fill.type else fallback
    except (AttributeError, ValueError, TypeError):
        return fallback


# Measure with the same installed fonts used by the presentation generator.
@lru_cache(maxsize=256)
def font_face(family, size, bold, italic):
    style = ('Bold' if bold else 'Regular') + (' Italic' if italic else '')
    path = subprocess.check_output(['fc-match', '-f', '%{file}', f'{family}:style={style}'], text=True).strip()
    return ImageFont.truetype(path, max(1, round(size * 4)))


# Keep XML attribute values escaped, including font names and external text.
def attr(value):
    return escape(str(value), quote=True)


# Resolve run typography, preserving rich code colors and explicit font choices.
def run_style(run, paragraph, scale):
    font = run.font
    parent = paragraph.font
    return {
        'family': font.name or parent.name or 'sans-serif',
        'size': float(font.size or parent.size or 228600) * scale,
        'bold': font.bold if font.bold is not None else bool(parent.bold),
        'italic': font.italic if font.italic is not None else bool(parent.italic),
        'color': color(font.color, color(parent.color, '#202020')),
    }


# Measure rich-text fragments at high resolution to retain whitespace and kerning.
def measure(text, style):
    face = font_face(style['family'], style['size'], style['bold'], style['italic'])
    return face.getlength(text) / 4


# Convert paragraphs and soft breaks into lines without losing code indentation.
def text_lines(frame, available, scale):
    lines = []
    for paragraph in frame.paragraphs:
        parts, used = [], 0
        fallback = float(paragraph.font.size or 228600) * scale
        before = float(paragraph.space_before or 0) * scale
        spacing = paragraph.line_spacing
        for child in paragraph._p:
            if child.tag.endswith('}br'):
                lines.append((parts, used, paragraph.alignment, spacing, before, fallback))
                parts, used, before = [], 0, 0
                continue
            if not child.tag.endswith('}r'):
                continue
            run = _Run(child, paragraph)
            style = run_style(run, paragraph, scale)
            fallback = style['size']
            tokens = re_tokens(run.text) if frame.word_wrap else [run.text]
            for token in tokens:
                length = measure(token, style)
                if frame.word_wrap and parts and used + length > available:
                    lines.append((parts, used, paragraph.alignment, spacing, before, fallback))
                    parts, used, before = [], 0, 0
                parts.append((token, style, length))
                used += length
        lines.append((parts, used, paragraph.alignment, spacing, before, fallback))
        after = float(paragraph.space_after or 0) * scale
        if after:
            lines.append(([], 0, None, None, after, 0))
    return lines


# Split wrapping text at whitespace and CJK boundaries rather than within Latin words.
def re_tokens(text):
    import re
    return re.findall(r'[\u2e80-\uffef]|[^\S\n]+|[^\s\u2e80-\uffef]+', text)


# Compute line advances from PowerPoint's exact or proportional paragraph spacing.
def line_metrics(line, scale):
    parts, _, _, spacing, before, fallback = line
    size = max((style['size'] for _, style, _ in parts), default=fallback)
    if spacing is None:
        advance = size * 1.2
    elif isinstance(spacing, float):
        advance = size * 1.2 * spacing
    else:
        advance = float(spacing) * scale
    return size, advance, before


# Emit text with explicit baselines, line breaks, alignment and shared run baselines.
def text_svg(frame, box, scale):
    x, y, width, height = box
    left, right = frame.margin_left * scale, frame.margin_right * scale
    top, bottom = frame.margin_top * scale, frame.margin_bottom * scale
    available = max(1, width - left - right)
    lines = text_lines(frame, available, scale)
    metrics = [line_metrics(line, scale) for line in lines]
    total = sum(advance + before for _, advance, before in metrics)
    anchor = int(frame.vertical_anchor or 1)
    extra = max(0, height - top - bottom - total)
    cursor = y + top + (extra / 2 if anchor == 3 else extra if anchor == 4 else 0)
    result = []
    for line, (size, advance, before) in zip(lines, metrics):
        parts, used, alignment, *_ = line
        cursor += before
        pos = x + left + ((available - used) / 2 if alignment == 2 else available - used if alignment == 3 else 0)
        baseline = cursor + size * .90
        for text, style, length in parts:
            result.append(f'<text x="{pos:g}" y="{baseline:g}" font-family="{attr(style["family"])}" '
                          f'font-size="{style["size"]:g}" font-weight="{700 if style["bold"] else 400}" '
                          f'font-style="{"italic" if style["italic"] else "normal"}" '
                          f'fill="{style["color"]}" xml:space="preserve">{escape(text)}</text>')
            pos += length
        cursor += advance
    return ''.join(result)


# Embed cropped images as local data URIs so previews never depend on network resources.
def picture_svg(shape, box):
    x, y, width, height = box
    if shape.shape_type == MSO_SHAPE_TYPE.MEDIA:
        blips = shape._element.xpath('.//a:blip')
        if not blips:
            return ''
        blob = shape.part.related_part(blips[0].get(qn('r:embed'))).blob
    else:
        blob = shape.image.blob
    with Image.open(BytesIO(blob)) as source:
        image = source.convert('RGBA')
        iw, ih = image.size
        crop = (round(iw * getattr(shape, 'crop_left', 0)), round(ih * getattr(shape, 'crop_top', 0)),
                round(iw * (1 - getattr(shape, 'crop_right', 0))), round(ih * (1 - getattr(shape, 'crop_bottom', 0))))
        image = image.crop(crop)
        stream = BytesIO()
        image.save(stream, format='PNG')
    data = base64.b64encode(stream.getvalue()).decode('ascii')
    return f'<image x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" preserveAspectRatio="none" xlink:href="data:image/png;base64,{data}"/>'


# Preserve native table cells, their theme fills and measured editable text layout.
def table_svg(shape, box, scale):
    x, y, _, _ = box
    result = []
    cy = y
    for row in shape.table.rows:
        cx = x
        for column, cell in zip(shape.table.columns, row.cells):
            width, height = column.width * scale, row.height * scale
            if not cell.is_spanned:
                result.append(f'<rect x="{cx:g}" y="{cy:g}" width="{width:g}" height="{height:g}" fill="{fill_color(cell.fill)}"/>')
                result.append(text_svg(cell.text_frame, (cx, cy, width, height), scale))
            cx += width
        cy += row.height * scale
    return ''.join(result)


# Serialize gengodeck's built slide shapes into a transparent-resource-free SVG.
def render_svg(prs, slide, width=1280):
    scale = width / prs.slide_width
    height = round(prs.slide_height * scale)
    result = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              f'<rect width="100%" height="100%" fill="{fill_color(slide.background.fill, "#FFFFFF")}"/>']
    for shape in slide.shapes:
        box = tuple(float(value) * scale for value in (shape.left, shape.top, shape.width, shape.height))
        x, y, w, h = box
        fragment = []
        if shape.shape_type in (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.MEDIA):
            fragment.append(picture_svg(shape, box))
        elif shape.has_table:
            fragment.append(table_svg(shape, box, scale))
        elif shape.shape_type == MSO_SHAPE_TYPE.LINE:
            stroke = color(shape.line.color, '#808080')
            stroke_width = float(shape.line.width or 12700) * scale
            fragment.append(f'<line x1="{x:g}" y1="{y:g}" x2="{x+w:g}" y2="{y+h:g}" stroke="{stroke}" stroke-width="{stroke_width:g}"/>')
        else:
            fill = fill_color(shape.fill) if hasattr(shape, 'fill') else 'none'
            kind = shape.auto_shape_type if shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE else None
            if kind == MSO_SHAPE.OVAL:
                fragment.append(f'<ellipse cx="{x+w/2:g}" cy="{y+h/2:g}" rx="{w/2:g}" ry="{h/2:g}" fill="{fill}"/>')
            elif fill != 'none':
                radius = min(w, h) * shape.adjustments[0] if kind == MSO_SHAPE.ROUNDED_RECTANGLE else 0
                fragment.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{radius:g}" fill="{fill}"/>')
            if shape.has_text_frame:
                fragment.append(text_svg(shape.text_frame, box, scale))
        if shape.rotation:
            result.append(f'<g transform="rotate({shape.rotation:g} {x+w/2:g} {y+h/2:g})">{"".join(fragment)}</g>')
        else:
            result.extend(fragment)
    result.append('</svg>')
    return ''.join(result)


# Rasterize the SVG with CairoSVG; Pillow is used only to load and compose PNGs.
def render_slide(prs, slide, width=1280):
    blob = cairosvg.svg2png(bytestring=render_svg(prs, slide, width).encode('utf-8'))
    with Image.open(BytesIO(blob)) as image:
        return image.convert('RGB')
