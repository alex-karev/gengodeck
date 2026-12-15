---
name: gengodeck
description: Create editable multilingual PowerPoint presentations from TOML with uv and gengodeck. Use for slide decks with reusable themes, diagrams, tables, code, images, or videos.
---

# gengodeck

Resolve engine paths relative to this skill directory. Use `example/` as the working reference: read `presentation.toml`, `theme.toml`, and the relevant files under `diagrams/` and `figures/`. Adapt the examples, not every feature needs to appear in a deck.

Do not run `--help` or explore the engine source, readme or agents.md unless diagnosing an actual bug. Layout limitations are not bugs; adapt the content or choose another supported layout instead.

## Arguments

```text
gengodeck input [output] [--theme THEME] [--vocabulary VOCABULARY] [--notes mobile|print] [--screenshot SELECTOR PNG]
```

- `input`: presentation TOML path, or existing PPTX when using `--screenshot` or `--notes`.
- `output`: optional output base, defaulting to the input path with a `.pptx` suffix; `deck.pptx` produces `deck_<locale>.pptx` for each configured locale. Pass it explicitly as shown below.
- `--theme THEME`: theme TOML path overriding `include_theme`; inline theme fields still win.
- `--vocabulary VOCABULARY`: vocabulary TOML path overriding `include_vocabulary`; inline vocabulary entries still win. Use only when requested.

- `--notes mobile|print`: export saved presenter notes as `<output_stem>_notes_<locale>.pdf` beside the decks. Mobile uses larger text and small margins on narrow pages; print uses A4.
- `--screenshot SELECTOR PNG`: export SVG → PNG previews without Office. Select one-based slides with `2`, `2-4`, or `2,5,8,9`; append `;COLSxROWS` for a grid. Quote selectors containing `;`. `--screenshot '2,5,8,9;2x2' screenshots/grid.png` writes one grid. `--screenshot 2-4 scr.png` writes `scr_2.png` through `scr_4.png`. Overflow grids paginate as `grid_1.png`, etc.; multilingual builds add locale suffixes before numbering. CairoSVG rasterizes the built slide geometry; these previews are not exact Office renders.

## Environment

Use `uv` when available. If `uv` is missing, keep one shared virtual environment at `<absolute skill directory>/.venv`, beside this `SKILL.md`. Resolve the skill directory to its absolute path and use that same path on every run. Do not create a venv in each presentation directory or the current working directory. Do not install into system Python.

First check whether `<absolute skill directory>/.venv/bin/gengodeck` exists and runs. If it works, reuse it and skip setup. Otherwise, create `.venv` only if it does not exist, then install the engine into it:

```bash
python3 -m venv /absolute/path/to/gengodeck/.venv
/absolute/path/to/gengodeck/.venv/bin/python -m pip install -e /absolute/path/to/gengodeck
```

Then replace `uv run --project /absolute/path/to/gengodeck gengodeck` in all commands with `/absolute/path/to/gengodeck/.venv/bin/gengodeck`, including preview commands. The `/absolute/path/to/gengodeck` paths above must all refer to the resolved skill directory. Never delete or recreate an existing `.venv` during routine setup. If Python's venv support or required system libraries are missing, ask the user before installing system packages.

## Workflow

1. Establish the topic, audience, languages, content, and visual style from the user's request. Ask only for missing essentials.
2. Create `<presentation_name>/` in the user's working directory. Keep `presentation.toml`, `theme.toml`, `assets/`, and any `diagrams/` or `figures/` there, following `example/`. Copy only needed assets; replace placeholders with supplied or appropriate media.
3. Use flat `[slides.<id>]` tables and the layouts shown in `example/presentation.toml`. Put diagrams in separate TOML files and include them as figures.
4. Keep slide brief: short labels and points that support the user's spoken explanation. Do not add a summary to every slide. Omit unnecessary footnotes. Do not create vocabulary config or vocabulary includes unless requested.
5. Generate with uv or the virtual environment fallback above, using absolute paths when the presentation is outside this skill directory:

```bash
uv run --project /absolute/path/to/gengodeck gengodeck \
  /absolute/path/to/<presentation_name>/presentation.toml \
  /absolute/path/to/<presentation_name>.pptx
```

The engine writes `<presentation_name>_<locale>.pptx` for each configured locale. Keep these files beside the input directory, not in a separate output directory. Resolve validation errors and inspect representative slides with `--screenshot`; SVG previews do not replace final review in a presentation app.

## Diagrams

The bundled schema example is `example/diagrams/architecture.toml`.

- Design the relationships first. Use aligned layers, balanced columns, consistent box sizes, generous gaps, and clear containment.
- Use transparent canvases, theme palette tones, subtle fills, and dashed outer boundaries for groups. Avoid hardcoded backgrounds or unrelated colors.
- Give each box a short main label and, only when useful, a smaller muted detail. Text coordinates use baselines; leave room for every language.
- Route connectors through gaps, attach at box edges, minimize crossings, and use arrowheads only where direction matters. Keep padding, corner radii, and stroke widths consistent.
- Simplify crowded diagrams or split them across slides instead of shrinking labels.

## Reusable themes

Only when requested, save a reusable theme under this skill's `themes/<theme_name>/theme.toml`, with optional assets such as `logo.png` alongside it. `themes/` is gitignored. Reference it through `include_theme` or `--theme`; paths inside the theme resolve from its directory. For a portable presentation, copy the selected theme and its assets into `<presentation_name>/` and update relative paths.
