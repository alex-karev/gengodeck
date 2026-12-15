# Complete slides assembled from reusable content components.
from io import BytesIO

from pptx.util import Inches, Pt

from ..assets import resolve_asset
from ..notes import presenter_notes
from ..diagrams.ascii import display_width
from .components import decorate, header, footer, bullets, group, make_qr, summary, code_block
from .figures import figure, place_figure, video
from .primitives import image, hyperlink, rgb
from .text import text
from .tokens import W, H


# Introduce the presentation with its supplied copy and optional picture and repository.
def cover(deck, slide, spec):
    decorate(deck, slide, 'cover')
    hero = spec.get('hero')
    sidebar = deck.decorations.get('cover') == 'side_bar'
    left = 1.30 if sidebar else .90
    width = (7.65 - left) if hero else (11.55 - left)
    if deck.logo:
        if hero:
            image(slide, resolve_asset(deck.logo, deck.locale), 11.80, .40, .85, .85)
        else:
            image(slide, resolve_asset(deck.logo, deck.locale), 9.64, 2.22, 2.72, 2.72)
            width = min(width, 7.8)
    text(deck, slide, deck.t(spec['title']), left, 1.35, width, 2.55 if hero else 2.10,
         size=40 if hero else 44, minimum=34 if hero else 36, bold=True)
    if 'subtitle' in spec:
        text(deck, slide, deck.t(spec['subtitle']), left + .04, 4.03 if hero else 3.85,
             width, 1.30 if hero else 1.15, size=27, minimum=24, color=deck.subtitle_color)
    for i, item in enumerate(spec.get('metadata', [])):
        yy = (5.05 if spec.get('summary') else 5.55) + i * .53
        text(deck, slide, deck.t(item), left + .04, yy, width, .50,
             size=23, color=deck.muted)
    if hero:
        image(slide, resolve_asset(hero, deck.locale), 8.10, 1.43, 4.50, 5.66)
    summary(deck, slide, spec, left + .04, 6.30, width, decorated=False)
    if deck.repo:
        hyperlink(text(deck, slide, deck.repo, left + .04, 6.98, width, .38,
                       size=16, minimum=12, color=deck.link_color), deck.repo)


# Close the presentation with optional repository access and a scannable link.
def closing(deck, slide, spec):
    decorate(deck, slide, 'closing')
    logo_y = 1.28
    title_y = 1.88
    subtitle_y = 3.40
    if not deck.repo:
        logo_y = (H - 2.66) / 2
        block_h = 1.20 + (.32 + 1.21 if spec.get('subtitle') else 0)
        title_y = (H - block_h) / 2
        subtitle_y = title_y + 1.52
    if deck.logo:
        image(slide, resolve_asset(deck.logo, deck.locale), 9.51, logo_y, 2.66, 2.66)
    text(deck, slide, deck.t(spec['title']), 1.34, title_y, 7.75, 1.20,
         size=48, minimum=36, bold=True)
    if spec.get('subtitle'):
        text(deck, slide, deck.t(spec['subtitle']), 1.38, subtitle_y, 7.22, 1.21,
             size=28, color=deck.subtitle_color, bold=True)
    if deck.repo:
        hyperlink(text(deck, slide, deck.repo, 1.40, 5.10, 7.63, .45,
                       size=17, minimum=13, color=deck.link_color), deck.repo)
        qr = slide.shapes.add_picture(BytesIO(make_qr(deck.repo)), Inches(9.65), Inches(4.42),
                                      Inches(2.37), Inches(2.37))
        qr.name = 'Repository QR code'
        qr.click_action.hyperlink.address = deck.repo
    summary(deck, slide, spec, 1.40, 6.15, 7.25, decorated=False)


# Give a single figure the slide width without reserving space for body text.
def content_only(deck, slide, spec):
    titled = bool(spec.get('title'))
    if titled:
        header(deck, slide, spec)
    if titled or spec.get('footnote'):
        footer(deck, slide, spec)
    margin = .75 if titled else .35
    top = 2.0 if titled else .35
    if spec.get('subtitle'):
        text(deck, slide, deck.t(spec['subtitle']), margin, 1.52, W - 2 * margin, .40,
             size=19, minimum=16, color=deck.muted)
        top = 2.02
    bottom = 6.68 if titled or spec.get('footnote') or spec.get('summary') else H - .35
    deck.content_scale = .86 if spec.get('summary') else 1.0
    figure(deck, slide, spec, margin, top, W - margin * 2, bottom - top)
    deck.content_scale = 1.0
    summary(deck, slide, spec)


# Create the selected slide layout and attach only the requested speaker notes.
def build_slide(deck, spec):
    slide = deck.new_slide()
    layout = spec['layout']
    if layout == 'fullscreen_video':
        slide.background.fill.fore_color.rgb = rgb('#000000')
        video(deck, slide, spec['figure'], 0, 0, W, H, fullscreen=True)
    elif layout == 'title':
        cover(deck, slide, spec)
    elif layout == 'closing':
        closing(deck, slide, spec)
    elif layout == 'figure_only':
        content_only(deck, slide, spec)
    else:
        header(deck, slide, spec)
        footer(deck, slide, spec)
        deck.content_scale = .86 if spec.get('summary') else 1.0
        # Two open text columns, with a proportionally scaled figure on the right.
        if layout == 'two_columns_with_figure':
            for i, section in enumerate(spec['sections']):
                group(deck, slide, section, .75 + i * 3.18, 2.12, 2.99, 4.45, 20)
            figure(deck, slide, spec, 7.22, 2.03, 5.38, 4.65)
        # Two figures share the slide width without a body-text column.
        elif layout == 'two_figures':
            gap = .36
            width = (11.83 - gap) / 2
            place_figure(deck, slide, spec['figures'][0], .75, 2.02, width, 4.64)
            place_figure(deck, slide, spec['figures'][1], .75 + width + gap, 2.02, width, 4.64)
        # Properties and evidence metrics beside a figure.
        elif layout == 'bullets_metrics_figure':
            bullets(deck, slide, spec['bullets'], .75, 2.02, 5.48, 2.21, 18)
            metrics = spec.get('metrics', [])
            for i, metric in enumerate(metrics):
                yy = 2.06 + i * 1.12
                text(deck, slide, deck.t(metric['label']), 6.65, yy, 5.85, .42,
                     size=17, minimum=15, color=deck.muted)
                text(deck, slide, deck.t(metric['value']), 6.65, yy + .43, 5.85, .60,
                     size=28, color=deck.positive, bold=True)
            place_figure(deck, slide, spec['figure'], .75, 4.45, 11.85, 2.10)
        # Architecture figure with an open explanatory list.
        elif layout in ('bullets_with_figure', 'figure_focus'):
            if layout == 'figure_focus':
                group(deck, slide, spec['sections'][0], .75, 2.10, 4.15, 4.45, 20)
                figure(deck, slide, spec, 5.16, 2.0, 7.46, 4.68)
            else:
                bullets(deck, slide, spec['bullets'], .75, 2.10, 5.25, 4.46, 21)
                figure(deck, slide, spec, 6.24, 2.0, 6.38, 4.68)
        # Two figures share the content area with bullets beneath the first figure.
        elif layout == 'bullets_with_two_figures':
            place_figure(deck, slide, spec['figures'][0], .75, 1.98, 5.72, 1.95)
            bullets(deck, slide, spec['bullets'], .75, 4.16, 5.72, 2.45, 19)
            place_figure(deck, slide, spec['figures'][1], 6.83, 1.98, 5.75, 4.66)
        # Code is editable and shown verbatim, never included in notes.
        elif layout == 'bullets_with_code':
            bullets(deck, slide, spec['bullets'], .75, 2.15, 4.12, 4.30, 21)
            code = spec['code']
            code_block(deck, slide, code, 5.15, 2.02, 7.46, 4.64)
            if 'output' in code:
                text(deck, slide, code['output'], 5.15, 6.65,
                     7.46, .37, size=15, minimum=12, color=deck.positive, family=deck.mono)
        # Single open list.
        elif layout == 'bullets':
            bullets(deck, slide, spec['bullets'], .90, 2.10, 11.55, 4.50, 23)
        # Bibliography: original citations and clickable source URLs.
        elif layout == 'references':
            refs = spec['references']
            for i, ref in enumerate(refs):
                yy = 2.10 + i * 1.48
                text(deck, slide, f"[{ref['id']}] {ref['citation']}", .80, yy,
                     11.65, .87, size=20, minimum=18)
                box = text(deck, slide, ref['url'], 1.05, yy + .91, 11.30, .37,
                           size=13, minimum=12, color=deck.link_color)
                for run in box.text_frame.paragraphs[0].runs:
                    run.hyperlink.address = ref['url']
        # Section headings separate recommendations from research gaps.
        elif layout == 'two_columns':
            for i, section in enumerate(spec['sections']):
                group(deck, slide, section, .80 + i * 6.08, 2.12, 5.73, 4.47, 21)
        else:
            raise ValueError(f'Unsupported layout: {layout!r}')
        deck.content_scale = 1.0
        summary(deck, slide, spec)
    notes = presenter_notes(spec, deck.locale, deck.note_locale, deck.vocabulary)
    if notes:
        frame = slide.notes_slide.notes_text_frame
        frame.text = notes
        shape = slide.notes_slide.notes_placeholder
        width = (shape.width - frame.margin_left - frame.margin_right) / Pt(1)
        diagram_rows = [paragraph for paragraph in frame.paragraphs
                        if paragraph.text.startswith('|') and paragraph.text.endswith('|')]
        columns = max((display_width(paragraph.text) for paragraph in diagram_rows), default=1)
        for paragraph in diagram_rows:
            paragraph.font.name = deck.mono
            paragraph.font.size = Pt(min(11, width / (columns * 0.65)))
            paragraph.space_before = paragraph.space_after = Pt(0)
            paragraph.line_spacing = 1.0

