# Theme-aware vector diagrams without an opaque canvas background.
from collections.abc import Mapping
import math
import xml.etree.ElementTree as ET

import cairosvg
from PIL import ImageFont

from ..diagram.model import DiagramFigure, DiagramBox, DiagramText
from ..notes import localized
from ..palette import blend, generate_palette, luminance
from ..rendering.text import font_path

SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)


# Keep drawing dimensions and routes stable when saved as vector attributes.
def number(value):
    return format(value, '.10g')


# Add a safe vector element without allowing slide text to become markup.
def element(parent, kind, **attributes):
    return ET.SubElement(parent, f'{{{SVG}}}{kind}', {key.replace('_', '-'): str(value) for key, value in attributes.items()})


# Match text and connector colors to the named accents and semantic theme colors.
def ink(name, theme, palette):
    defaults = {'foreground': '#1C2736', 'muted': '#586677', 'accent': '#205185'}
    return palette[name] if name in palette else theme.get(name, defaults[name])


# Give boxes a readable themed surface without adding a background to the canvas.
def box_colors(box, theme, palette):
    background = theme.get('background', '#FFFFFF')
    dark = luminance(background) < .25
    base = blend(background, theme.get('muted', '#586677'), .60) if box.tone == 'neutral' else palette[box.tone]
    if box.fill == 'none':
        fill = 'none'
    elif box.fill == 'background':
        fill = background
    elif box.fill == 'solid':
        fill = base
    else:
        fill = blend(background, base, .18 if dark else .10)
    return fill, 'none' if box.border == 'none' else base


# Preserve supplied labels while allowing an optional width limit to prevent overlap.
def label_size(label, family, value):
    if label.max_width is None:
        return label.size
    face = ImageFont.truetype(font_path(family, label.weight >= 600), max(1, round(label.size * 2)))
    width = max(face.getlength(line) / 2 for line in value.split('\n'))
    return label.size * min(1, label.max_width / width) if width else label.size


# Provide scalable diagrams with localized copy, original element order and no opaque canvas.
def render_svg(diagram, theme, locale):
    spec = diagram if isinstance(diagram, DiagramFigure) else DiagramFigure.model_validate(diagram)
    values = dict(theme) if isinstance(theme, Mapping) else theme.model_dump(exclude_none=True)
    palette = generate_palette(values)
    family = values.get('font', 'Noto Sans CJK SC')
    root = ET.Element(f'{{{SVG}}}svg', {
        'width': number(spec.width), 'height': number(spec.height),
        'viewBox': f'0 0 {number(spec.width)} {number(spec.height)}', 'role': 'img',
        'font-family': family,
    })
    if spec.title:
        label = localized(spec.title, locale)
        root.set('aria-label', label)
        element(root, 'title').text = label
    definitions = element(root, 'defs')
    markers = set()
    for item in spec.elements:
        if isinstance(item, DiagramBox):
            fill, stroke = box_colors(item, values, palette)
            attributes = {
                'x': number(item.x), 'y': number(item.y), 'width': number(item.width),
                'height': number(item.height), 'rx': number(item.radius),
                'fill': fill, 'stroke': stroke, 'stroke_width': number(item.stroke_width),
                'fill_opacity': number(item.fill_opacity),
            }
            if item.border == 'dashed':
                attributes['stroke_dasharray'] = '7 5'
            element(root, 'rect', **attributes)
        elif isinstance(item, DiagramText):
            copy = localized(item.text, locale)
            size = label_size(item, family, copy)
            node = element(root, 'text', x=number(item.x), y=number(item.y),
                font_size=number(size), font_weight=str(item.weight),
                text_anchor={'left': 'start', 'center': 'middle', 'right': 'end'}[item.align],
                fill=ink(item.color, values, palette))
            lines = copy.split('\n')
            if len(lines) == 1:
                node.text = copy
            else:
                for index, line in enumerate(lines):
                    element(node, 'tspan', x=number(item.x),
                            y=number(item.y + index * size * item.line_height)).text = line
        else:
            color = ink(item.color, values, palette)
            marker_id = 'arrow-' + color.lstrip('#')
            if item.head != 'none' and marker_id not in markers:
                marker = element(definitions, 'marker', id=marker_id, viewBox='0 0 10 10',
                    refX='9', refY='5', markerWidth='7', markerHeight='7', orient='auto-start-reverse')
                element(marker, 'path', d='M0 0L10 5L0 10Z', fill=color)
                markers.add(marker_id)
            route = ' '.join(('M' if index == 0 else 'L') + number(x) + ' ' + number(y)
                             for index, (x, y) in enumerate(item.points))
            attributes = {'d': route, 'fill': 'none', 'stroke': color,
                          'stroke_width': number(item.stroke_width),
                          'stroke_linejoin': 'round', 'stroke_linecap': 'round'}
            if item.head in ('start', 'both'):
                attributes['marker_start'] = f'url(#{marker_id})'
            if item.head in ('end', 'both'):
                attributes['marker_end'] = f'url(#{marker_id})'
            if item.dashed:
                attributes['stroke_dasharray'] = '7 5'
            element(root, 'path', **attributes)
    return ET.tostring(root, encoding='utf-8')


# Supply a transparent picture suitable for embedding in a PowerPoint figure region.
def render_png(diagram, theme, locale, scale=2):
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError('Diagram rendering scale must be positive and finite')
    return cairosvg.svg2png(bytestring=render_svg(diagram, theme, locale), scale=scale)
