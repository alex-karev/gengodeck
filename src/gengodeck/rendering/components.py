# Reusable content groups and slide chrome, independent of slide layouts.
from io import BytesIO

from PIL import Image, ImageDraw
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel

from ..assets import resolve_asset
from .primitives import rect, rgb, image
from .text import fitted, text, highlighted_code
from .tokens import W


# Apply the selected visual treatment to a slide title.
def decorate(deck, slide, zone, title_bottom=None):
    kind = deck.decorations.get(zone, 'top_rule' if zone == 'header' else 'none')
    if kind == 'top_rule':
        rect(slide, 0, 0, W, .055, deck.brand)
    elif kind == 'underline':
        underline_y = (title_bottom + .12 if title_bottom is not None else 1.36) if zone == 'header' else 1.08
        rect(slide, .74, underline_y, .76, .045, deck.accent)
    elif kind == 'side_bar':
        rect(slide, .89 if zone != 'header' else .52,
             1.08 if zone != 'header' else .67,
             .09 if zone != 'header' else .05,
             5.32 if zone != 'header' else .90, deck.accent)


# Give a grouped content block an optional themed surface.
def card(deck, slide, x, y, w, h, alternate=False):
    if deck.cards:
        x, y, w, h = deck.box(x, y, w, h)
        rect(slide, x, y, w, h, deck.panel_alt if alternate else deck.panel, deck.rounding)


# Present the slide heading with its chosen decoration and optional logo.
def header(deck, slide, spec):
    title = text(deck, slide, deck.t(spec['title']), .70, .64, 11.25, 1.15,
                 size=deck.title_size, minimum=26, bold=True)
    paragraph = title.text_frame.paragraphs[0]
    line_count = title.text.count('\v') + 1
    title_bottom = .64 + .03 + line_count * paragraph.runs[0].font.size.pt * 1.28 / 72
    decorate(deck, slide, 'header', title_bottom=title_bottom)
    if deck.logo:
        image(slide, resolve_asset(deck.logo, deck.locale), 12.00, .30, .64, .64)


# Show source caveats and an optional page number without a divider.
def footer(deck, slide, spec):
    if 'footnote' in spec:
        text(deck, slide, deck.t(spec['footnote']), .74, 6.77, 11.85, .37,
             size=11, minimum=10, color=deck.muted)
    if deck.page_number:
        number = text(deck, slide, str(len(deck.prs.slides)), 11.97, 7.08, .65, .40,
                      size=deck.page_size, minimum=deck.page_size, color=deck.muted, align=PP_ALIGN.RIGHT)
        number.name = 'Page number'


# Present an open list with consistent spacing and optional colored markers.
def bullets(deck, slide, items, x, y, w, h, size=21):
    if not items:
        return
    size *= deck.body_size / 21
    pitch = h / len(items)
    for index, item in enumerate(items):
        yy = y + index * pitch
        # Ordinary list items stay open, even when the theme enables cards.
        accent = deck.color(index, True) if deck.rainbow_bullets else deck.brand
        text(deck, slide, '•', x, yy, .21, pitch - .03,
             size=size, color=accent)
        text(deck, slide, deck.t(item), x + .26, yy, w - .26,
             pitch - .03, size=size, minimum=14 if deck.content_scale < 1 else 16)


# Keep a section heading and its points together as one visual group.
def group(deck, slide, section, x, y, w, h, size=20):
    card(deck, slide, x, y, w, h)
    inset = .13 if deck.cards else 0
    text(deck, slide, deck.t(section['heading']), x + inset, y, w - inset * 2, .85,
         size=23, minimum=18 if deck.content_scale < 1 else 19, color=deck.accent, bold=True)
    bullets(deck, slide, section.get('bullets', []), x + inset, y + 1.0,
            w - inset * 2, h - 1.0, size)


# Keep comparison data editable and readable in the chosen theme.
def table(deck, slide, spec, x, y, w, h, size=17):
    x, y, w, h = deck.box(x, y, w, h)
    rows = [spec['headers']] + spec['rows']
    ncols = len(rows[0])
    if any(len(row) != ncols for row in rows):
        raise ValueError('Ragged table')
    tab = slide.shapes.add_table(len(rows), ncols, Inches(x), Inches(y), Inches(w), Inches(h)).table
    weights = ([.31, .69] if ncols == 2 else [1 / ncols] * ncols)
    for col, weight in zip(tab.columns, weights):
        col.width = Inches(w * weight)
    for ri, row in enumerate(rows):
        for ci, value in enumerate(row):
            cell = tab.cell(ri, ci)
            cell.margin_left = cell.margin_right = Inches(.10)
            cell.margin_top = cell.margin_bottom = Inches(.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(deck.table_header if ri == 0 else (deck.panel if ri % 2 else deck.bg))
            lines, chosen = fitted(deck.t(value), w * weights[ci] - .20,
                                   h / len(rows) - .06, size, 12, ri == 0, deck.font)
            cell.text = '\v'.join(lines)
            cell.text_frame.word_wrap = False
            for p in cell.text_frame.paragraphs:
                p.space_before = p.space_after = Pt(0)
                p.line_spacing = Pt(chosen * 1.28)
                for run in p.runs:
                    run.font.name = deck.font
                    run.font.size = Pt(chosen)
                    run.font.bold = ri == 0
                    run.font.color.rgb = rgb(deck.table_header_text if ri == 0 else deck.fg)
            # Use theme-colored hairline borders, not the default white table grid.
            tc_pr = cell._tc.get_or_add_tcPr()
            for side in ('lnL', 'lnR', 'lnT', 'lnB'):
                edge = OxmlElement('a:' + side)
                edge.set('w', '6350')
                fill = OxmlElement('a:solidFill')
                color = OxmlElement('a:srgbClr')
                color.set('val', deck.bg.lstrip('#'))
                fill.append(color)
                edge.append(fill)
                tc_pr.append(edge)
            deck.fit_records.append((deck.t(value), chosen))
    return tab


# Give viewers a scannable link to the repository without a network request.
def make_qr(url):
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(url)
    qr.make()
    count, scale, quiet = qr.getModuleCount(), 12, 4
    canvas = Image.new('RGB', ((count + quiet * 2) * scale,) * 2, 'white')
    draw = ImageDraw.Draw(canvas)
    for row in range(count):
        for col in range(count):
            if qr.isDark(row, col):
                xx, yy = (col + quiet) * scale, (row + quiet) * scale
                draw.rectangle((xx, yy, xx + scale - 1, yy + scale - 1), fill='#0B1020')
    stream = BytesIO()
    canvas.save(stream, format='PNG')
    return stream.getvalue()


# Highlight the optional slide takeaway in a reserved area.
def summary(deck, slide, spec, x=.80, y=6.24, w=11.75, decorated=True):
    if spec.get('summary'):
        if decorated:
            rect(slide, x, y + .06, .045, .35, deck.accent)
            x += .20
            w -= .20
        text(deck, slide, deck.t(spec['summary']), x, y, w, .50,
             size=18, minimum=14, color=deck.accent, bold=True)


# Give editable code the optional themed surface used for grouped content.
def code_block(deck, slide, code, x, y, w, h):
    card(deck, slide, x, y, w, h, alternate=True)
    return highlighted_code(deck, slide, code, x, y, w, h)
