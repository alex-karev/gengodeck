# Images, editable timelines and embedded videos within a slide region.
import hashlib
from io import BytesIO
import mimetypes
import os
import subprocess

from PIL import Image, ImageOps
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from .. import assets
from ..assets import resolve_asset, image_bytes, probe_video
from ..diagrams import render_png
from .components import card, table
from .primitives import image, rect, rgb
from .text import text


# Place a resolved figure value in its slide region.
def place_figure(deck, slide, value, x, y, w, h):
    if value['type'] == 'timeline':
        timeline(deck, slide, value, x, y, w, h)
    elif value['type'] == 'video':
        video(deck, slide, value, x, y, w, h)
    elif value['type'] == 'diagram':
        payload = render_png(value, deck.data.get('theme', {}), deck.locale)
        image(slide, payload, *deck.box(x, y, w, h))
    elif value['type'] == 'table':
        table(deck, slide, value, x, y, w, h, 17)
    else:
        image(slide, resolve_asset(value, deck.locale), *deck.box(x, y, w, h))


# Place the requested image, generated drawing, timeline or movie in its slide region.
def figure(deck, slide, spec, x, y, w, h):
    place_figure(deck, slide, spec['figure'], x, y, w, h)


# Present ordered milestones with editable labels and optional colored accents.
def timeline(deck, slide, spec, x, y, w, h):
    steps = spec['steps']
    vertical = spec.get('orientation', 'vertical') == 'vertical'
    n = len(steps)
    for i, step in enumerate(steps):
        color = deck.color(i, deck.rainbow_timelines)
        if vertical:
            pitch = h / n
            yy = y + i * pitch
            if i < n - 1:
                rect(slide, *deck.box(x + .105, yy + .24, .025, pitch), deck.panel_alt)
            dot = slide.shapes.add_shape(MSO_SHAPE.OVAL,
                *[Inches(v) for v in deck.box(x + .03, yy + .13, .18, .18)])
            dot.fill.solid()
            dot.fill.fore_color.rgb = rgb(color)
            dot.line.fill.background()
            label_w = max(1.15, w * .31) if step.get('text') else w - .35
            text(deck, slide, deck.t(step['label']), x + .34, yy, label_w, pitch - .05,
                 size=20, minimum=14, bold=True, color=color)
            if step.get('text'):
                text(deck, slide, deck.t(step['text']), x + .44 + label_w, yy,
                     w - label_w - .44, pitch - .05, size=19, minimum=14)
        else:
            gap = .20
            node_w = (w - (n - 1) * gap) / n
            xx = x + i * (node_w + gap)
            card(deck, slide, xx, y, node_w, h)
            rect(slide, *deck.box(xx + .10, y + .10, node_w - .20, .035), color)
            text(deck, slide, deck.t(step['label']), xx + .08, y + .30,
                 node_w - .16, h * .38 if step.get('text') else h - .42,
                 size=20, minimum=14, bold=True, color=color, align=PP_ALIGN.CENTER)
            if step.get('text'):
                text(deck, slide, deck.t(step['text']), xx + .08, y + h * .48,
                     node_w - .16, h * .47, size=18, minimum=14, align=PP_ALIGN.CENTER)
            if i < n - 1:
                arrow = slide.shapes.add_shape(MSO_SHAPE.CHEVRON,
                    *[Inches(v) for v in deck.box(xx + node_w + .03, y + h / 2 - .08, .14, .16)])
                arrow.fill.solid()
                arrow.fill.fore_color.rgb = rgb(color)
                arrow.line.fill.background()


# Preserve movie proportions when the requested viewing area needs a different shape.
def fitted_video(path, w, h, fit):
    width = 1280
    height = max(2, round(width * h / w / 2) * 2)
    key = f'{path}:{path.stat().st_mtime_ns}:{path.stat().st_size}:{width}:{height}:{fit}'
    folder = assets.CACHE / 'derived'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (hashlib.sha256(key.encode()).hexdigest() + '.mp4')
    if not target.exists():
        if fit == 'cover':
            filters = f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1'
        else:
            filters = (f'scale={width}:{height}:force_original_aspect_ratio=decrease,'
                       f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1')
        tmp = target.with_suffix('.tmp.mp4')
        try:
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(path),
                '-vf', filters, '-c:v', 'libx264', '-preset', 'fast', '-crf', '20',
                '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', str(tmp)], check=True)
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
    return target


# Embed a playable movie with a suitable still image for the slide.
def video(deck, slide, spec, x, y, w, h, fullscreen=False):
    x, y, w, h = deck.box(x, y, w, h)
    path = resolve_asset(spec, deck.locale)
    iw, ih = probe_video(path)
    fit = spec.get('fit', 'contain')
    if fit == 'cover' or (fullscreen and abs((iw / ih) / (w / h) - 1) > .002):
        path = fitted_video(path, w, h, fit)
        iw, ih = probe_video(path)
    if fullscreen or fit == 'cover':
        movie_w, movie_h = w, h
    else:
        scale = min(w / iw, h / ih)
        movie_w, movie_h = iw * scale, ih * scale
    if spec.get('poster'):
        poster_blob = image_bytes(str(resolve_asset(spec['poster'], deck.locale)))
    else:
        result = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error',
            '-ss', str(spec.get('poster_seconds', 0)), '-i', str(path), '-frames:v', '1',
            '-f', 'image2pipe', '-vcodec', 'png', '-'], check=True, capture_output=True)
        poster_blob = result.stdout
        if not poster_blob:
            raise ValueError('Video poster time is outside the video duration')
    with Image.open(BytesIO(poster_blob)) as frame:
        size = (max(1, round(movie_w * 144)), max(1, round(movie_h * 144)))
        poster = ImageOps.contain(frame.convert('RGB'), size)
        canvas = Image.new('RGB', size, 'black')
        canvas.paste(poster, ((size[0] - poster.width) // 2, (size[1] - poster.height) // 2))
        stream = BytesIO()
        canvas.save(stream, format='PNG')
        stream.seek(0)
    mime = mimetypes.guess_type(str(path))[0] or mimetypes.guess_type(spec['source'])[0] or 'video/mp4'
    movie = slide.shapes.add_movie(str(path), Inches(x + (w - movie_w) / 2),
        Inches(y + (h - movie_h) / 2), Inches(movie_w), Inches(movie_h),
        poster_frame_image=stream, mime_type=mime)
    movie.name = 'Fullscreen video' if fullscreen else 'Embedded video'
    return movie

