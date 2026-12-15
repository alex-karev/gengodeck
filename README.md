<a id="readme-top"></a>

[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![License][license-shield]][license-url]

<br />
<div align="center">
  <a href="https://github.com/alex-karev/gengodeck">
    <img src="assets/logo.png" alt="gengodeck logo" width="100" height="100">
  </a>
  <h3 align="center">Gengodeck</h3>
  <p align="center">
    Editable multilingual PowerPoint presentations from TOML
    <br />
    <a href="example/">Explore the examples</a>
    &middot;
    <a href="https://github.com/alex-karev/gengodeck/issues">Report Bug</a>
    &middot;
    <a href="https://github.com/alex-karev/gengodeck/issues/new">Request Feature</a>
  </p>
</div>

<details>
  <summary>Table of Contents</summary>
  <ol>
    <li><a href="#about-the-project">About The Project</a></li>
    <li><a href="#getting-started">Getting Started</a></li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#pi-agent-skill">Pi Agent Skill</a></li>
    <li><a href="#codex-and-other-agents">Codex and Other Agents</a></li>
    <li><a href="#ai-disclosure">AI Disclosure</a></li>
    <li><a href="#license">License</a></li>
  </ol>
</details>

## About The Project

Gengodeck turns TOML content and themes into `.pptx` files, one per language. Use it as a standalone CLI or a skill for Pi, Codex, and other coding agents.

- Reusable TOML themes control colors, fonts, logos, and decorations. Switch between light and dark styles without rewriting slide content.
- Localized slides with presenter notes drawn from the content via `note_locale`. Optional slide `notes = { en = "...", zh = "..." }` replaces that generated copy with explicit notes in the output locale. Provide every output locale; notes never appear on the slide.
- Optional locale-specific vocabulary adds matching terms and translations to presenter notes, not to the slide itself.
- Theme-aware diagrams, editable tables and code, timelines, images, and embedded videos.
- Built-in geometry, text-fit, media, and file validation, plus SVG-to-PNG screenshot exports.

![MicroVM slides in light and dark themes](assets/screenshot.png)

## Getting Started

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv manages Python (3.11+) and project dependencies. Install fonts used by your theme; the example uses Noto Sans CJK SC and DejaVu Sans Mono. SVG rendering requires Cairo; video frame extraction requires FFmpeg.

```sh
git clone https://github.com/alex-karev/gengodeck.git
cd gengodeck
uv sync
```

## Usage

Start with the commented [example presentation](example/presentation.toml), [theme](example/theme.toml), and [diagram](example/diagrams/architecture.toml). Copy the example, edit its content, and generate:

```sh
cp -r example my-talk
uv run gengodeck my-talk/presentation.toml my-talk/my-talk.pptx
```

This creates `my-talk/my-talk_en.pptx` and `my-talk/my-talk_zh.pptx`. Change `locales` in the presentation to select languages. Keep the TOML and assets alongside the generated decks for later edits.

```text
gengodeck input [output] [--theme THEME] [--vocabulary VOCABULARY] [--notes mobile|print] [--screenshot SELECTOR PNG]
```

`input` is the presentation TOML; `output` is the output filename base. When omitted, the base uses the input path with a `.pptx` suffix. The theme and vocabulary flags override included files. Inline settings still take precedence.

Export the final presenter notes alongside each PowerPoint:

```sh
uv run gengodeck my-talk/presentation.toml my-talk/my-talk.pptx --notes mobile
uv run gengodeck my-talk/presentation.toml my-talk/my-talk.pptx --notes print
```

Both commands write `my-talk_notes_en.pdf` and `my-talk_notes_zh.pdf` beside the decks. Choose one format per run: `mobile` uses a narrow portrait page, larger text and small margins; `print` uses A4 pages and print-sized text.

Export slides as individual PNGs or a grid:

```sh
uv run gengodeck my-talk/my-talk_en.pptx --screenshot '2,5,8,9;2x2' screenshots/grid.png
uv run gengodeck my-talk/my-talk_en.pptx --screenshot 2-4 screenshots/slide.png
```

The first command writes one 2×2 grid; the second writes `slide_2.png`, `slide_3.png`, and `slide_4.png`. Grid sizes use columns × rows; longer selections produce numbered grids. For TOML input, screenshots follow generation and add locale suffixes when multiple languages are configured.

## Pi Agent Skill

Clone the repository into Pi's user skills directory:

```sh
mkdir -p ~/.pi/agent/skills
git clone https://github.com/alex-karev/gengodeck.git ~/.pi/agent/skills/gengodeck
```

Install uv as above, then restart Pi or run `/reload`. Invoke the skill with your topic and requirements:

```text
/skill:gengodeck Create a short presentation about Linux containers in English.
```

The skill keeps inputs and localized PowerPoint files together in a named presentation directory. See [SKILL.md](SKILL.md) for its workflow.

## Codex and Other Agents

The repository includes an agent skill in [SKILL.md](SKILL.md). Install the whole repository, not just that file: the skill needs the bundled examples and Python package.

For Codex, clone it into the user-level skills directory:

```sh
mkdir -p ~/.agents/skills
git clone https://github.com/alex-karev/gengodeck.git ~/.agents/skills/gengodeck
```

Start a new Codex session and invoke the skill:

```text
$gengodeck Create a short presentation about Linux containers in English and Chinese.
```

For a project-only install, use that project's `.agents/skills/` directory instead of `~/.agents/skills/`.

For other agents that support `SKILL.md`, follow their skill-directory conventions and point them to the whole checkout. If the agent has no skill discovery, ask it to read the checkout's `SKILL.md` and follow its workflow.

The skill uses uv when available. Otherwise, it sets up and reuses one `.venv` in the repository root, shared across presentations. Fonts, Cairo, and FFmpeg still require the system setup described above.

## AI Disclosure

This project is vibe-coded: AI coding agents generated all of its code and documentation. Expect bugs and rough edges. Review generated presentations before using them.

## License

Distributed under the Apache-2.0 License. See [LICENSE](LICENSE).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

[contributors-shield]: https://img.shields.io/github/contributors/alex-karev/gengodeck.svg?style=for-the-badge
[contributors-url]: https://github.com/alex-karev/gengodeck/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/alex-karev/gengodeck.svg?style=for-the-badge
[forks-url]: https://github.com/alex-karev/gengodeck/network/members
[stars-shield]: https://img.shields.io/github/stars/alex-karev/gengodeck.svg?style=for-the-badge
[stars-url]: https://github.com/alex-karev/gengodeck/stargazers
[issues-shield]: https://img.shields.io/github/issues/alex-karev/gengodeck.svg?style=for-the-badge
[issues-url]: https://github.com/alex-karev/gengodeck/issues
[license-shield]: https://img.shields.io/github/license/alex-karev/gengodeck.svg?style=for-the-badge
[license-url]: https://github.com/alex-karev/gengodeck/blob/HEAD/LICENSE
