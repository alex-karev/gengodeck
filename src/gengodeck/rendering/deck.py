# The presentation canvas and its resolved language and theme settings.
from pptx import Presentation
from pptx.util import Inches

from ..notes import localized, plain_markdown
from ..palette import generate_palette
from .primitives import rgb
from .tokens import W, H, FONT, MONO, TEXT, MUTED, BLUE, RED, GREEN, WHITE, PALE


class Deck:
    # Prepare a presentation with the requested language and resolved appearance.
    def __init__(self, data, locale):
        self.data, self.locale = data, locale
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        first_title = next((s['title'] for s in data['slides'] if s.get('title')), '')
        self.prs.core_properties.title = localized(first_title, locale)
        self.prs.core_properties.author = ''
        self.prs.core_properties.language = locale.replace('_', '-')
        theme = data.get('theme', {})
        self.bg = theme.get('background', WHITE)
        self.fg = theme.get('foreground', TEXT)
        self.accent = theme.get('accent', BLUE)
        self.brand = theme.get('brand_color', RED)
        self.muted = theme.get('muted', MUTED)
        self.font = theme.get('font', FONT)
        self.mono = theme.get('mono_font', MONO)
        self.title_size = theme.get('title_size', 32)
        self.body_size = theme.get('body_size', 21)
        self.logo = theme.get('logo')
        self.page_number = theme.get('page_number', False)
        self.page_size = theme.get('page_number_size', 16)
        self.positive = theme.get('positive_color', GREEN)
        self.link_color = theme.get('link_color', self.accent)
        self.subtitle_color = theme.get('subtitle_color', self.fg)
        self.panel = theme.get('panel', PALE)
        self.panel_alt = theme.get('panel_alt', '#EBF1F8')
        self.table_header = theme.get('table_header', self.accent)
        self.table_header_text = theme.get('table_header_text', WHITE)
        self.decorations = theme.get('title_decorations', {})
        self.cards = theme.get('cards', False)
        self.rounding = theme.get('card_rounding', .065)
        self.rainbow_bullets = theme.get('rainbow_bullets', False)
        self.rainbow_timelines = theme.get('rainbow_timelines', False)
        self.palette = generate_palette(theme)
        self.palette_colors = list(self.palette.values())
        self.code_style = theme.get('code_style', 'friendly')
        self.repo = data.get('repo')
        self.note_locale = data.get('note_locale', {})
        self.vocabulary = data.get('vocabulary', {})
        self.content_scale = 1.0
        self.fit_records = []

    # Add a blank slide that matches the presentation background.
    def new_slide(self):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(self.bg)
        return slide

    # Provide clean visible copy in the current presentation language.
    def t(self, value):
        return plain_markdown(localized(value, self.locale))

    # Reserve space for an optional takeaway without changing the slide canvas.
    def box(self, x, y, w, h):
        return x, 2.0 + (y - 2.0) * self.content_scale, w, h * self.content_scale

    # Keep accents consistent or distinguish successive items with the theme palette.
    def color(self, index, rainbow=False):
        return self.palette_colors[index % len(self.palette_colors)] if rainbow else self.accent

