# Basic editable shapes, images and clickable links.
from io import BytesIO

from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches

from ..assets import image_bytes


# Keep theme colors consistent across PowerPoint elements.
def rgb(value):
    return RGBColor.from_string(value.lstrip('#'))


# Add a solid surface or visual rule with the requested appearance.
def rect(slide, x, y, w, h, color, rounding=0):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounding else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounding:
        shape.adjustments[0] = rounding
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()
    return shape


# Show the complete picture without stretching or cropping it.
def image(slide, path, x, y, w, h):
    blob = path if isinstance(path, bytes) else image_bytes(str(path))
    with Image.open(BytesIO(blob)) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    nw, nh = iw * scale, ih * scale
    return slide.shapes.add_picture(BytesIO(blob), Inches(x + (w - nw) / 2),
                                    Inches(y + (h - nh) / 2), Inches(nw), Inches(nh))


# Let viewers open the destination from the visible slide copy.
def hyperlink(box, url):
    for paragraph in box.text_frame.paragraphs:
        for run in paragraph.runs:
            run.hyperlink.address = url
    return box

