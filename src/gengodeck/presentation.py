# Build every requested language without presentation-specific assumptions.
from pathlib import Path
import subprocess
import sys

from .arguments import parse_arguments
from .model import load_presentation
from .rendering.deck import Deck
from .rendering.layouts import build_slide
from .validation import validate_deck, validate_package


# Write one checked PowerPoint deck for each configured presentation language.
def generate(input_path, output_path, theme_path=None, vocabulary_path=None, notes=None):
    if notes is not None and notes not in ('mobile', 'print'):
        raise ValueError('notes mode must be mobile or print')
    model = load_presentation(input_path, theme_override=theme_path,
                              vocabulary_override=vocabulary_path)
    data = model.model_dump(exclude_none=True)
    data['slides'] = list(data['slides'].values())
    output = Path(output_path).expanduser().resolve()
    if output.suffix.lower() != '.pptx':
        raise ValueError('output must end in .pptx')
    output.parent.mkdir(parents=True, exist_ok=True)
    written = []
    for locale in data['locales']:
        deck = Deck(data, locale)
        for spec in data['slides']:
            build_slide(deck, spec)
        target = output.with_name(f'{output.stem}_{locale}.pptx')
        validate_deck(deck)
        deck.prs.save(target)
        validate_package(target, deck)
        minimum = min((size for _, size in deck.fit_records), default=0)
        print(f'Saved {target.name}: {len(deck.prs.slides)} slides; '
              f'minimum fitted font {minimum:g} pt; geometry, text-fit, images, ZIP and notes checked.')
        if notes is not None:
            from .notes_pdf import export_notes
            notes_target = output.with_name(f'{output.stem}_notes_{locale}.pdf')
            export_notes(target, notes_target, notes)
        written.append(target)
    return written


# Run the requested build and report input or media failures clearly.
def main(argv=None):
    args = parse_arguments(argv)
    try:
        if args.input.suffix.lower() == '.pptx':
            written = [args.input]
            if args.notes is not None:
                from .notes_pdf import existing_notes_target, export_notes
                target = existing_notes_target(args.input, args.output)
                export_notes(args.input, target, args.notes)
        else:
            written = generate(args.input, args.output, args.theme, args.vocabulary, args.notes)
        if args.screenshot:
            from .screenshots import export_screenshots
            selection, destination = args.screenshot
            for target in written:
                image_output = destination
                if len(written) > 1:
                    locale = target.stem.removeprefix(args.output.stem + '_')
                    image_output = destination.with_name(f'{destination.stem}_{locale}.png')
                export_screenshots(target, selection, image_output)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'gengodeck: {exc}', file=sys.stderr)
        return 1
    return 0

