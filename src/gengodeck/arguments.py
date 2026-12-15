"""Command-line parsing, independent of rendering and presentation content."""
import argparse
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Sequence


@dataclass(frozen=True)
class Arguments:
    input: Path
    output: Path
    theme: Path | None
    vocabulary: Path | None = None
    screenshot: tuple[str, Path] | None = None
    notes: str | None = None


# Accept presentation, theme, vocabulary and output paths with clear errors for missing files.
def parse_arguments(argv: Sequence[str] | None = None) -> Arguments:
    parser = argparse.ArgumentParser(
        prog='gengodeck',
        description='Generate editable multilingual PowerPoint decks from TOML.',
    )
    parser.add_argument('input', type=Path, help='Presentation TOML or existing PPTX file')
    parser.add_argument('output', nargs='?', type=Path,
                        help='Output base (default: input path with .pptx suffix); adds _<locale>')
    parser.add_argument('--theme', type=Path,
                        help='Override include_theme for this run; inline theme fields still win')
    parser.add_argument('--vocabulary', type=Path,
                        help='Override include_vocabulary for this run; inline vocabulary entries still win')
    parser.add_argument('--screenshot', nargs=2, metavar=('SLIDES[;COLSxROWS]', 'OUTPUT'),
                        help='Export SVG slide previews to PNG; quote selectors containing a semicolon')
    parser.add_argument('--notes', choices=('mobile', 'print'),
                        help='Export final presenter notes as a mobile or A4 PDF per locale')
    args = parser.parse_args(argv)
    source = args.input.expanduser().resolve()
    output = args.output.expanduser().resolve() if args.output else source.with_suffix('.pptx')
    theme = args.theme.expanduser().resolve() if args.theme else None
    vocabulary = args.vocabulary.expanduser().resolve() if args.vocabulary else None
    if not source.is_file():
        parser.error(f'input file not found: {source}')
    if theme is not None and not theme.is_file():
        parser.error(f'theme file not found: {theme}')
    if vocabulary is not None and not vocabulary.is_file():
        parser.error(f'vocabulary file not found: {vocabulary}')
    if output.suffix.lower() != '.pptx':
        parser.error('output must end in .pptx')
    screenshot = None
    if args.screenshot:
        from .screenshots import parse_selection
        try:
            parse_selection(args.screenshot[0])
        except ValueError as exc:
            parser.error(str(exc))
        destination = Path(args.screenshot[1]).expanduser().resolve()
        if destination.suffix.lower() != '.png':
            parser.error('screenshot output must end in .png')
        screenshot = args.screenshot[0], destination
    if source.suffix.lower() == '.pptx' and screenshot is None and args.notes is None:
        parser.error('PPTX input requires --screenshot or --notes')
    return Arguments(input=source, output=output, theme=theme, vocabulary=vocabulary,
                     screenshot=screenshot, notes=args.notes)
