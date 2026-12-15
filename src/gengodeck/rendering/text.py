# Measured multilingual text and editable syntax-highlighted code.
from functools import lru_cache
from pathlib import Path
import re
import subprocess

from PIL import ImageFont
from pptx.enum.text import PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.styles import get_style_by_name
from pygments.util import ClassNotFound

from .primitives import rgb
from .tokens import DPI, FONT


# Make the configured installed typeface available for slide text measurements.
@lru_cache(maxsize=None)
def font_path(family, bold):
    pattern = family + (':style=Bold' if bold else ':style=Regular')
    path = subprocess.check_output(['fc-match', '-f', '%{file}', pattern], text=True).strip()
    if not path or not Path(path).exists():
        raise RuntimeError(f'Font unavailable: {pattern}')
    return path


# Provide consistent type measurements for slide copy.
@lru_cache(maxsize=256)
def face(family, bold, size):
    return ImageFont.truetype(font_path(family, bold), round(size * DPI / 72))


# Keep multilingual copy readable within its allotted width.
def wrap_lines(value, width, size, bold=False, family=FONT):
    font = face(family, bold, size)
    limit = width * DPI
    result = []
    for paragraph in str(value).split('\n'):
        if not paragraph:
            result.append('')
            continue
        current = ''
        for token in re.findall(r'[\u2e80-\uffef]|[^\S\n]+|[^\s\u2e80-\uffef]+', paragraph):
            if font.getlength(current + token) <= limit:
                current += token
                continue
            if current.strip():
                result.append(current.rstrip())
                current = ''
            token = token.lstrip()
            for char in token:
                if current and font.getlength(current + char) > limit:
                    result.append(current)
                    current = ''
                current += char
        result.append(current.rstrip())
    return result


# Prevent slide copy from overflowing its allotted region.
def fitted(value, w, h, size, minimum, bold=False, family=FONT, wrap=True):
    while size >= minimum:
        lines = wrap_lines(value, w, size, bold, family) if wrap else str(value).split('\n')
        font = face(family, bold, size)
        wide = max((font.getlength(line) / DPI for line in lines), default=0)
        high = len(lines) * size * 1.28 / 72
        if wide <= w + .001 and high <= h:
            return lines, size
        size = round(size - .5, 2)
    raise ValueError(f'Text does not fit {w:.2f} x {h:.2f} in: {str(value)[:100]!r}')


# Place editable copy that stays within the requested slide region.
def text(deck, slide, value, x, y, w, h, size=21, minimum=16, color=None,
         bold=False, align=PP_ALIGN.LEFT, family=None, wrap=True):
    x, y, w, h = deck.box(x, y, w, h)
    family = family or deck.font
    lines, size = fitted(value, w - .08, h - .06, size, min(size, minimum), bold, family, wrap)
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = False  # Measured line breaks, including Chinese, are explicit.
    tf.margin_left = tf.margin_right = Inches(.04)
    tf.margin_top = tf.margin_bottom = Inches(.03)
    p = tf.paragraphs[0]
    p.text = '\v'.join(lines)  # Soft line breaks preserve a single editable paragraph.
    p.alignment = align
    p.space_before = p.space_after = Pt(0)
    p.line_spacing = Pt(size * 1.28)
    for run in p.runs:
        run.font.name = family
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = rgb(color or deck.fg)
        props = run._r.get_or_add_rPr()
        for tag in ('a:ea', 'a:cs'):
            element = OxmlElement(tag)
            element.set('typeface', family)
            props.append(element)
    deck.fit_records.append((value, size))
    return box


# Keep code editable and readable with language-appropriate syntax colors.
def highlighted_code(deck, slide, code, x, y, w, h):
    x, y, w, h = deck.box(x, y, w, h)
    source = code['source']
    try:
        lexer = get_lexer_by_name(code['language'], stripnl=False, ensurenl=False)
    except ClassNotFound as exc:
        raise ValueError(f"Unknown code language: {code['language']}") from exc
    _, size = fitted(source, w - .08, h - .06, 15, 12, family=deck.mono, wrap=False)
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = Inches(.04)
    tf.margin_top = tf.margin_bottom = Inches(.03)
    style = get_style_by_name(deck.code_style)
    p = tf.paragraphs[0]
    p.space_before = p.space_after = Pt(0)
    p.line_spacing = Pt(size * 1.28)
    for token, value in lex(source, lexer):
        settings = style.style_for_token(token)
        for index, part in enumerate(value.split('\n')):
            if index:
                p.add_line_break()
            if not part:
                continue
            run = p.add_run()
            run.text = part
            run.font.name = deck.mono
            run.font.size = Pt(size)
            run.font.color.rgb = rgb('#' + settings['color'] if settings['color'] else deck.fg)
            run.font.bold = settings['bold']
            run.font.italic = settings['italic']
    if tf.text.replace('\v', '\n') != source:
        raise ValueError('Syntax highlighting changed code content')
    deck.fit_records.append((source, size))
    return box

