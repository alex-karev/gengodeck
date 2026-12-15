# Checks for slide geometry and saved PowerPoint package integrity.
import zipfile

from pptx import Presentation

from .notes import presenter_notes


# Catch content outside the canvas and pictures that would appear distorted or cropped.
def validate_deck(deck):
    for i, slide in enumerate(deck.prs.slides, 1):
        for shape in slide.shapes:
            if (shape.left < 0 or shape.top < 0 or
                    shape.left + shape.width > deck.prs.slide_width + 2 or
                    shape.top + shape.height > deck.prs.slide_height + 2):
                raise ValueError(f'Slide {i}: out-of-bounds shape {shape.name!r}')
            if shape.shape_type == 13:
                iw, ih = shape.image.size
                if abs(shape.width / shape.height / (iw / ih) - 1) > .002:
                    raise ValueError(f'Slide {i}: distorted image')
                if any((shape.crop_left, shape.crop_right, shape.crop_top, shape.crop_bottom)):
                    raise ValueError(f'Slide {i}: cropped image')


# Confirm saved slides retain the requested notes and fullscreen-video behavior.
def validate_package(path, deck):
    with zipfile.ZipFile(path) as package:
        bad = package.testzip()
        if bad:
            raise ValueError(f'Corrupt PPTX member: {bad}')
    reopened = Presentation(path)
    if len(reopened.slides) != len(deck.data['slides']):
        raise ValueError('Slide count mismatch')
    for slide, spec in zip(reopened.slides, deck.data['slides']):
        expected = presenter_notes(spec, deck.locale, deck.note_locale, deck.vocabulary)
        actual = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ''
        if actual != expected:
            raise ValueError(f"Notes mismatch: {spec['id']}")
        if not expected and slide.has_notes_slide:
            raise ValueError(f"Unexpected notes part: {spec['id']}")
        if spec['layout'] == 'fullscreen_video':
            if len(slide.shapes) != 1 or slide.shapes[0].name != 'Fullscreen video':
                raise ValueError('Fullscreen video must have one movie and no slide chrome')
