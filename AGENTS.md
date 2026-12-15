# Working on gengodeck

## Purpose

gengodeck is a uv-managed Python package that generates editable, multilingual PowerPoint decks from TOML. It also exports SVG-based PNG previews. Keep the engine independent of any presentation's content, branding, or language.

`README.md` is for users. `SKILL.md` describes the presentation-authoring workflow. `example/` is the executable configuration reference. This file describes engine development.

## Project structure

```text
pyproject.toml, uv.lock       Package, dependencies, CLI entry point
src/gengodeck/
  arguments.py               CLI parsing and path checks
  presentation.py            Build orchestration and CLI error reporting
  config.py                  TOML loading
  schema.py                  Shared strict models and scalar types
  model.py                   Presentation/theme/figure schemas; includes and merging
  palette.py                 Named palette and theme-derived colors
  assets.py                  Asset resolution, caching, image conversion, video probing
  notes.py                   Localized presenter notes and vocabulary matching
  validation.py              Geometry, text-fit and saved-package checks
  screenshots.py             Slide selection, PNG naming and grid pagination
  diagram/model.py           Declarative diagram primitives and bounds checks
  diagrams/render.py         Theme-aware diagram SVG/PNG rendering
  diagrams/ascii.py          Compact diagram labels for notes
  rendering/
    tokens.py                Canvas dimensions and default design values
    deck.py                  Per-locale canvas, theme state and fit records
    primitives.py            Basic shapes, images and hyperlinks
    text.py                  Measured text fitting and editable highlighted code
    components.py            Headers, bullets, tables, cards, summaries and QR
    figures.py               Figure dispatch, timelines and embedded video
    layouts.py               Slide composition and layout dispatch
    svg.py                   Built-slide SVG serialization and CairoSVG rasterization
example/                     Commented TOML and local placeholder media
assets/                      Repository logo and README screenshot
themes/                      Local reusable themes, gitignored
```

The `themes/` directory contains optional `<theme_name>/theme.toml` and related assets. `dist/` and `.venv/` are build/environment artifacts, not source. Do not hardcode paths to sibling presentations or temporary files.

## Build pipeline

1. `parse_arguments()` resolves paths and validates CLI options.
2. `load_presentation()` validates TOML, expands includes, resolves relative assets, merges theme/vocabulary settings, and checks localization coverage.
3. `generate()` converts the validated model to rendering data and iterates over `locales`.
4. Each locale gets a `Deck`; `build_slide()` composes slides from reusable components and primitives.
5. Validate the built geometry and measured text, save `<output_stem>_<locale>.pptx`, then validate its package.
6. Optional screenshots read the built PPTX, serialize selected slide geometry to SVG, rasterize through CairoSVG, and compose PNG grids. They do not use Office or PDF conversion.

The screenshot renderer targets gengodeck output, not arbitrary PowerPoint features. It handles native text, shapes, tables, pictures and video posters. SVG previews are not pixel-exact Office renders; keep that distinction in documentation and status messages.

## Configuration contracts

- TOML only. Unknown fields are errors; use shared Pydantic models rather than parallel validation rules.
- Slides are ordered, flat `[slides.<id>]` tables. Table keys supply identity; do not add an `id` field to input slides. Preserve declaration order rather than sorting IDs.
- Layouts enforce required/allowed fields and content counts. Keep `Slide.layout_content()` and layout rendering in sync.
- Figures use a discriminated `type` union. Tables are figures, not a separate slide field. Standalone figure files declare their own type and use generic `{ include = "..." }` references.
- Includes resolve relative to the declaring file. Preserve cycle detection, nesting bounds, and path-aware errors. Include references are replacements, not partial figure overrides.
- Included theme values load first; inline values override them. CLI `--theme` replaces the included theme path, not inline overrides. Vocabulary follows the same precedence pattern.
- Locale tags are arbitrary. Generate every configured locale; there is no `default_locale`. Validate text coverage for output and requested notes languages.
- `note_locale` chooses the language of presenter notes. Optional vocabulary is keyed by slide locale, matches visible copy case-insensitively, and adds matching terms only to notes. Do not generate vocabulary unless requested.

## Rendering patterns

- Compose layouts from shared components; keep geometry out of schema and CLI modules. Extend figure dispatch rather than adding figure-specific slide layouts.
- Text is measured with installed fonts before writing. Generated PPTX text uses explicit soft line breaks and editable runs, including syntax-highlighted code. Preserve breaks, indentation, typography and shared baselines in SVG previews.
- Keep diagrams declarative: boxes, baseline-positioned text and routed connectors on transparent canvases. Use semantic theme colors and the eight named palette tones. Retain finite-coordinate and bounds validation.
- Diagram notes contain compact label rows, not padded ASCII drawings or connectors.
- Ordinary lists are not cards by default. Headers use configured decorations; footers have no divider. Cover and closing summaries have no accent-bar decoration. Fullscreen video has no header/footer chrome.
- Keep content brief; summaries and footnotes are optional, not mandatory layout filler. Adapt content to supported layouts instead of expanding the engine for one presentation.
- Resolve/copy media through shared asset helpers. Cache under `platformdirs.user_cache_path('gengodeck', appauthor=False)`, not fixed home-directory paths.

## Development and verification

Use uv from the repository root:

```sh
uv sync
uv run gengodeck example/presentation.toml /tmp/gengodeck-check/example.pptx
uv run gengodeck /tmp/gengodeck-check/example_en.pptx \
  --screenshot '2,5,8,9;2x2' /tmp/gengodeck-check/grid.png
uv run python -m compileall -q src/gengodeck
```

Single slides, inclusive ranges and comma-separated lists are one-based. Quote `;COLSxROWS` selectors. Individual previews use `<stem>_<slide>.png`; one grid uses the requested filename; overflow grids use `<stem>_<page>.png`. Multilingual builds add locale suffixes before numbering.

Run the example after schema/layout changes and inspect representative previews. Check both languages, light/dark colors, code line breaks, diagram labels, tables and video posters when relevant. Inspect range/grid naming and invalid selectors after screenshot changes. Built-in validation and compilation are not substitutes for visual review.

There is intentionally no test suite. Do not recreate tests or backward-compatibility layers without a request. Update the example and relevant CLI guidance when changing public inputs or behavior.

Keep changes small and generic. Precede every function and method with a short `#` comment explaining its purpose. Do not add presentation-specific content or silent fallbacks that hide unsupported behavior. Do not install system packages without permission.
