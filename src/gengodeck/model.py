"""Strict Pydantic v2 format, slide/theme includes and asset path resolution.

Assets resolve relative to their declaring configuration file. {locale} expands to the
selected language tag. Translations can use any language tags, such as fr or ja.
Theme includes load first; explicitly supplied inline theme fields override them.
Explicit slide notes override note_locale-generated copy in the output language.
Without either, only matching vocabulary appears in speaker notes.
No translation service is used.
"""
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, TypeAdapter, model_validator

from .diagram.model import DiagramFigure
from .config import load_config
from .palette import Palette, generate_palette
from .schema import Color, NonEmpty, Locale, Localized, Model

Decoration = Literal['none', 'top_rule', 'underline', 'side_bar']


# Reject incomplete links and links that expose embedded credentials.
def check_url(value):
    parts = urlsplit(value)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError('Expected an absolute HTTP(S) URL')
    if parts.username or parts.password:
        raise ValueError('Do not embed credentials in URLs')
    return value


class Asset(Model):
    type: Literal['file', 'url']
    source: NonEmpty

    # Require supported web links whenever an asset refers to remote media.
    @model_validator(mode='after')
    def valid_source(self):
        if self.type == 'url':
            check_url(self.source)
        return self


class TimelineStep(Model):
    label: Localized
    text: Localized | None = None


class TimelineFigure(Model):
    type: Literal['timeline']
    orientation: Literal['vertical', 'horizontal'] = 'vertical'
    steps: list[TimelineStep] = Field(min_length=1, max_length=8)


class VideoFigure(Model):
    type: Literal['video']
    source: NonEmpty
    poster: Asset | None = None
    poster_seconds: Annotated[float, Field(ge=0)] = 0.0
    fit: Literal['contain', 'cover'] = 'contain'

    # Require supported web links whenever an asset refers to remote media.
    @model_validator(mode='after')
    def valid_source(self):
        if '://' in self.source:
            check_url(self.source)
        return self


class TableFigure(Model):
    type: Literal['table']
    headers: list[Localized] = Field(min_length=1)
    rows: list[list[Localized]] = Field(min_length=1)

    # Reject tables whose data does not match the declared columns.
    @model_validator(mode='after')
    def rectangular(self):
        if any(len(row) != len(self.headers) for row in self.rows):
            raise ValueError('Table rows must match the header column count')
        return self


Figure = Annotated[Asset | TimelineFigure | VideoFigure | DiagramFigure | TableFigure,
                   Field(discriminator='type')]


class FigureInclude(Model):
    include: NonEmpty


FigureEntry = Figure | FigureInclude
FIGURE_ADAPTER = TypeAdapter(FigureEntry)


class TitleDecorations(Model):
    header: Decoration = 'top_rule'
    cover: Decoration = 'none'
    closing: Decoration = 'none'


class Theme(Model):
    mode: Literal['light', 'dark'] = 'light'
    background: Color = '#FFFFFF'
    foreground: Color = '#1C2736'
    accent: Color = '#205185'
    brand_color: Color = '#A62331'
    muted: Color = '#586677'
    positive_color: Color = '#19715B'
    link_color: Color = '#205185'
    subtitle_color: Color = '#1C2736'
    panel: Color = '#F5F7FA'
    panel_alt: Color = '#EBF1F8'
    table_header: Color = '#205185'
    table_header_text: Color = '#FFFFFF'
    logo: Asset | None = None
    page_number: bool = False
    page_number_size: Annotated[float, Field(ge=9, le=18)] = 16.0
    font: NonEmpty = 'Noto Sans CJK SC'
    mono_font: NonEmpty = 'DejaVu Sans Mono'
    title_size: Annotated[float, Field(ge=20, le=48)] = 32.0
    body_size: Annotated[float, Field(ge=16, le=28)] = 21.0
    title_decorations: TitleDecorations = Field(default_factory=TitleDecorations)
    cards: bool = False
    card_rounding: Annotated[float, Field(ge=0, le=0.5)] = 0.065
    rainbow_bullets: bool = False
    rainbow_timelines: bool = False
    palette: Palette | None = Field(default=None, validation_alias=AliasChoices('palette', 'pallete'))
    code_style: NonEmpty = 'friendly'


class ThemeFile(Theme):
    include_theme: NonEmpty | None = None


class Section(Model):
    heading: Localized
    bullets: list[Localized] = Field(min_length=1)


class Metric(Model):
    label: Localized
    value: Localized


class Code(Model):
    language: NonEmpty
    source: NonEmpty
    output: str | None = None


class Reference(Model):
    id: Annotated[int, Field(ge=1)]
    citation: NonEmpty
    url: NonEmpty


Layout = Literal[
    'title', 'closing', 'two_columns_with_figure', 'bullets_metrics_figure',
    'bullets_with_figure', 'figure_focus', 'bullets_with_code', 'bullets',
    'references', 'two_columns', 'fullscreen_video', 'figure_only',
    'two_figures', 'bullets_with_two_figures',
]


class Slide(Model):
    id: NonEmpty
    layout: Layout
    title: Localized | None = None
    subtitle: Localized | None = None
    notes: Localized | None = None
    metadata: list[Localized] | None = None
    hero: Asset | None = None
    sections: list[Section] | None = None
    bullets: list[Localized] | None = None
    metrics: list[Metric] | None = None
    figure: FigureEntry | None = None
    figures: list[FigureEntry] | None = None
    summary: Localized | None = None
    footnote: Localized | None = None
    code: Code | None = None
    references: list[Reference] | None = None

    # Require the content supported by each selected slide layout.
    @model_validator(mode='after')
    def layout_content(self):
        required = {
            'title': (), 'closing': (),
            'two_columns_with_figure': ('sections', 'figure'),
            'bullets_metrics_figure': ('bullets', 'metrics', 'figure'),
            'bullets_with_figure': ('bullets', 'figure'),
            'bullets_with_two_figures': ('bullets', 'figures'),
            'figure_focus': ('sections', 'figure'),
            'bullets_with_code': ('bullets', 'code'),
            'bullets': ('bullets',), 'references': ('references',),
            'two_columns': ('sections',), 'fullscreen_video': ('figure',),
            'figure_only': ('figure',), 'two_figures': ('figures',),
        }
        optional = {
            'title': ('subtitle', 'metadata', 'hero'), 'closing': ('subtitle',),
            'figure_only': ('subtitle', 'summary', 'footnote'),
        }
        allowed = {'id', 'layout', 'title', 'notes'} | set(required[self.layout]) | set(optional.get(self.layout, ()))
        if self.layout != 'fullscreen_video':
            allowed.update(('summary', 'footnote'))
            if self.title is None and self.layout != 'figure_only':
                raise ValueError(f'{self.layout} requires title')
        elif not isinstance(self.figure, (VideoFigure, FigureInclude)):
            raise ValueError('fullscreen_video requires a video figure')
        for name in required[self.layout]:
            if not getattr(self, name):
                raise ValueError(f'{self.layout} requires nonempty {name}')
        for name in type(self).model_fields:
            if name not in allowed and getattr(self, name) is not None:
                raise ValueError(f'{name} is not supported by layout {self.layout}')
        if self.layout in ('two_columns', 'two_columns_with_figure') and len(self.sections) != 2:
            raise ValueError(f'{self.layout} requires exactly two sections')
        if self.layout == 'figure_focus' and len(self.sections) != 1:
            raise ValueError('figure_focus requires exactly one section')
        if self.layout in ('two_figures', 'bullets_with_two_figures') and len(self.figures) != 2:
            raise ValueError(f'{self.layout} requires exactly two figures')
        if self.bullets is not None and not self.bullets:
            raise ValueError('bullets cannot be empty')
        return self


class SlideInclude(Model):
    include: NonEmpty


SlideEntry = Slide | SlideInclude
SLIDE_ADAPTER = TypeAdapter(SlideEntry)


Vocabulary = dict[Locale, dict[NonEmpty, NonEmpty]]


class VocabularyFile(Model):
    vocabulary: Vocabulary = Field(default_factory=dict)
    include_vocabulary: NonEmpty | None = None


class PresentationModel(Model):
    schema_version: Literal[1] = 1
    locales: list[Locale] = Field(min_length=1)
    include_theme: NonEmpty | None = None
    theme: Theme = Field(default_factory=Theme)
    note_locale: dict[Locale, Locale] = Field(default_factory=dict)
    vocabulary: Vocabulary = Field(default_factory=dict)
    include_vocabulary: NonEmpty | None = None
    repo: NonEmpty | None = None
    slides: dict[NonEmpty, SlideEntry] = Field(min_length=1)

    # Give every slide the identity declared by its TOML table name.
    @model_validator(mode='before')
    @classmethod
    def identify_slides(cls, value):
        if not isinstance(value, dict):
            return value
        entries = value.get('slides')
        if not isinstance(entries, dict):
            raise ValueError('slides must be tables keyed by slide ID: [slides.<id>]')
        return {**value, 'slides': {sid: _identify_slide(entry, sid) for sid, entry in entries.items()}}

    # Reject ambiguous slide identities and incomplete presentation language settings.
    @model_validator(mode='after')
    def unique_ids_and_locales(self):
        ids = [slide.id for slide in self.slides.values() if isinstance(slide, Slide)]
        if len(ids) != len(set(ids)):
            raise ValueError('Slide IDs must be unique')
        if len(self.locales) != len(set(self.locales)):
            raise ValueError('Output locales must be unique')
        if set(self.note_locale) - set(self.locales):
            raise ValueError('note_locale keys must name configured output locales')
        for slide in self.slides.values():
            if isinstance(slide, Slide):
                required = set(self.locales)
                if slide.notes is None:
                    required.update(self.note_locale.values())
                _validate_localizations(slide, required, f'slide {slide.id}')
        if self.repo:
            check_url(self.repo)
        return self


# Identify slide copy that is missing an output or notes language.
def _validate_localizations(value, required, path):
    # Only localized text fields inside a Slide are dictionaries. Asset objects,
    # tables and code blocks stay typed models, so their metadata is not text.
    if isinstance(value, Model):
        for name in type(value).model_fields:
            _validate_localizations(getattr(value, name), required, f'{path}.{name}')
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _validate_localizations(item, required, f'{path}[{index}]')
    elif isinstance(value, dict):
        missing = required - value.keys()
        if missing:
            raise ValueError(f'{path}: missing translations for {", ".join(sorted(missing))}')


# Keep file references attached to the configuration file that declares them.
def _local_asset(asset, directory: Path):
    if asset is None or isinstance(asset, (TimelineFigure, DiagramFigure, TableFigure)):
        return asset
    changes = {}
    source_is_file = asset.type == 'file' or (asset.type == 'video' and '://' not in asset.source)
    if source_is_file:
        changes['source'] = str((directory / Path(asset.source).expanduser()).resolve())
    if isinstance(asset, VideoFigure):
        changes['poster'] = _local_asset(asset.poster, directory)
    return asset.model_copy(update=changes)


# Keep an included slide's identity consistent with its presentation table.
def _identify_slide(entry, slide_id):
    if isinstance(entry, dict) and 'include' not in entry:
        if 'id' in entry and entry['id'] != slide_id:
            raise ValueError(f'Slide ID {entry["id"]!r} does not match table {slide_id!r}')
        return {**entry, 'id': slide_id}
    if isinstance(entry, Slide) and entry.id != slide_id:
        raise ValueError(f'Slide ID {entry.id!r} does not match table {slide_id!r}')
    return entry


# Allow any figure type to live in a separate file without changing its asset locations.
def _expand_figure(entry, owner, chain=()):
    if isinstance(entry, FigureInclude):
        target = (owner.parent / Path(entry.include).expanduser()).resolve()
        if target in chain:
            raise ValueError('Figure include cycle: ' + ' -> '.join(map(str, (*chain, target))))
        if len(chain) >= 32:
            raise ValueError('Figure include nesting exceeds 32 files')
        try:
            child = FIGURE_ADAPTER.validate_python(load_config(target))
            return _expand_figure(child, target, (*chain, target))
        except (OSError, ValueError) as exc:
            raise ValueError(f'Invalid figure include {target}: {exc}') from exc
    return _local_asset(entry, owner.parent)


# Allow separate slide files while rejecting repeated inclusion loops.
def _expand_slide(entry: SlideEntry, owner: Path, chain: tuple[Path, ...], slide_id):
    if isinstance(entry, SlideInclude):
        target = (owner.parent / Path(entry.include).expanduser()).resolve()
        if target in chain:
            raise ValueError('Slide include cycle: ' + ' -> '.join(map(str, (*chain, target))))
        if len(chain) >= 32:
            raise ValueError('Slide include nesting exceeds 32 files')
        try:
            child = SLIDE_ADAPTER.validate_python(_identify_slide(load_config(target), slide_id))
            return _expand_slide(child, target, (*chain, target), slide_id)
        except (OSError, ValueError) as exc:
            raise ValueError(f'Invalid slide include {target}: {exc}') from exc
    return entry.model_copy(update={
        'figure': _expand_figure(entry.figure, owner),
        'figures': ([_expand_figure(item, owner) for item in entry.figures]
                    if entry.figures is not None else None),
        'hero': _local_asset(entry.hero, owner.parent),
    })


# Keep explicit overrides without discarding unrelated inherited theme settings.
def _merge(base, override):
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


# Retain intentional theme choices and their declared asset locations.
def _theme_values(theme: Theme, directory: Path):
    result = theme.model_dump(exclude_unset=True)
    result.pop('include_theme', None)
    if 'logo' in result and theme.logo:
        result['logo'] = _local_asset(theme.logo, directory).model_dump()
    return result


# Allow inherited theme files without accepting circular references.
def _load_theme(path: Path, chain=()):
    path = path.resolve()
    if path in chain:
        raise ValueError('Theme include cycle: ' + ' -> '.join(map(str, (*chain, path))))
    if len(chain) >= 32:
        raise ValueError('Theme include nesting exceeds 32 files')
    model = ThemeFile.model_validate(load_config(path))
    base = _load_theme(path.parent / model.include_theme, (*chain, path)) if model.include_theme else {}
    return _merge(base, _theme_values(model, path.parent))


# Allow shared vocabulary files with relative inheritance and clear cycle errors.
def _load_vocabulary(path: Path, chain=()):
    path = path.expanduser().resolve()
    if path in chain:
        raise ValueError('Vocabulary include cycle: ' + ' -> '.join(map(str, (*chain, path))))
    if len(chain) >= 32:
        raise ValueError('Vocabulary include nesting exceeds 32 files')
    try:
        model = VocabularyFile.model_validate(load_config(path))
        base = (_load_vocabulary(path.parent / Path(model.include_vocabulary).expanduser(), (*chain, path))
                if model.include_vocabulary else {})
        return _merge(base, model.vocabulary)
    except (OSError, ValueError) as exc:
        raise ValueError(f'Invalid vocabulary include {path}: {exc}') from exc


# Provide a fully checked presentation with its included slides, vocabulary and effective theme.
def load_presentation(path: str | Path, theme_override: str | Path | None = None,
                      vocabulary_override: str | Path | None = None) -> PresentationModel:
    root = Path(path).expanduser().resolve()
    raw = load_config(root)
    if theme_override is not None:
        raw['include_theme'] = str(Path(theme_override).expanduser().resolve())
    if vocabulary_override is not None:
        raw['include_vocabulary'] = str(Path(vocabulary_override).expanduser().resolve())
    model = PresentationModel.model_validate(raw)
    vocabulary = (_load_vocabulary(root.parent / Path(model.include_vocabulary).expanduser())
                  if model.include_vocabulary else {})
    vocabulary = _merge(vocabulary, model.vocabulary)
    slides = {sid: _expand_slide(entry, root, (root,), sid) for sid, entry in model.slides.items()}
    base = _load_theme(root.parent / model.include_theme) if model.include_theme else {}
    effective_theme = Theme.model_validate(_merge(base, _theme_values(model.theme, root.parent)))
    effective_theme.palette = Palette.model_validate(generate_palette(effective_theme))
    result = model.model_dump(exclude_none=True)
    result['slides'] = {sid: slide.model_dump(exclude_none=True) for sid, slide in slides.items()}
    result['theme'] = effective_theme.model_dump()  # Keep explicit logo=null.
    result['vocabulary'] = vocabulary
    return PresentationModel.model_validate(result)
