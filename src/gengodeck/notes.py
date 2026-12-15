# Slide copy and speaker notes in explicitly selected languages.
import re


# Require copy in the requested language instead of silently mixing languages.
def localized(value, locale):
    if isinstance(value, dict):
        if locale not in value:
            raise ValueError(f'Missing {locale!r} translation: {value!r}')
        return str(value[locale])
    return str(value)


# Keep readable slide copy and list markers without prose markup or code fences.
def plain_markdown(value):
    lines, fence = [], None
    for line in str(value).splitlines():
        match = re.match(r'^\s*(`{3,}|~{3,})', line)
        if fence:
            if re.match(r'^\s*' + re.escape(fence[0]) + '{' + str(len(fence)) + r',}\s*$', line):
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        line = re.sub(r'^\s{0,3}#{1,6}\s+', '', line)
        line = re.sub(r'\s+#+\s*$', '', line)
        line = re.sub(r'^\s*>\s?', '', line)
        if re.fullmatch(r'\s*(?:[-*_]\s*){3,}', line):
            continue
        line = re.sub(r'!\[([^\]]*)\]\([^)]*\)', r'\1', line)
        line = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', line)
        line = re.sub(r'(`+)(.*?)\1', r'\2', line)
        line = re.sub(r'(\*\*|__|~~)(.*?)\1', r'\2', line)
        line = re.sub(r'(?<!\w)([*_])([^\n]+?)\1(?!\w)', r'\2', line)
        line = re.sub(r'<[^>]+>', '', line)
        lines.append(line.rstrip())
    return '\n'.join(lines).strip()


# Collect readable slide copy in one language without copying code into speaker notes.
def _slide_copy(spec, locale, diagram_ascii=False):
    other = locale
    lines = []
    for key, value in spec.items():
        if key in ('title', 'subtitle', 'summary', 'footnote'):
            cleaned = plain_markdown(localized(value, other))
            if cleaned:
                lines.append(cleaned)
        elif key in ('metadata', 'bullets'):
            for item in value:
                cleaned = plain_markdown(localized(item, other))
                if cleaned:
                    lines.append('- ' + cleaned)
        elif key == 'sections':
            for section in value:
                lines.append(plain_markdown(localized(section['heading'], other)))
                for item in section.get('bullets', []):
                    cleaned = plain_markdown(localized(item, other))
                    if cleaned:
                        lines.append('- ' + cleaned)
        elif key == 'metrics':
            for metric in value:
                label = plain_markdown(localized(metric['label'], other))
                amount = plain_markdown(localized(metric['value'], other))
                lines.append(f'- {label}: {amount}')
        elif key in ('figure', 'figures'):
            for figure in (value if key == 'figures' else [value]):
                if figure['type'] == 'timeline':
                    for i, step in enumerate(figure['steps'], 1):
                        label = plain_markdown(localized(step['label'], other))
                        detail = ': ' + plain_markdown(localized(step['text'], other)) if step.get('text') else ''
                        lines.append(f'{i}. {label}{detail}')
                elif figure['type'] == 'diagram':
                    if diagram_ascii:
                        from .diagrams.ascii import render_ascii
                        lines.append(render_ascii(figure, other))
                    else:
                        for item in figure['elements']:
                            if item['type'] == 'text':
                                lines.append('- ' + plain_markdown(localized(item['text'], other)))
                elif figure['type'] == 'table':
                    lines.append('; '.join(plain_markdown(localized(cell, other))
                                           for cell in figure['headers']))
                    for i, row in enumerate(figure['rows'], 1):
                        lines.append(f'{i}. ' + '; '.join(plain_markdown(localized(cell, other))
                                                       for cell in row))
        elif key == 'references':
            for ref in value:
                lines.append(f"{ref['id']}. {plain_markdown(ref['citation'])}\n{ref['url']}")
    return '\n'.join(lines)


# Match vocabulary case-insensitively while retaining one glossary entry per configured term.
def _vocabulary_line(visible, locale, terms):
    matches = []
    for word, translation in terms.items():
        if re.search(re.escape(word), visible, flags=re.IGNORECASE):
            display = word[:1].upper() + word[1:] if locale.split('-')[0] == 'en' else word
            matches.append(f'{display} ({translation})')
    return '; '.join(matches)


# Prepend vocabulary to explicit output-language notes or generated translated copy.
def presenter_notes(spec, locale, note_locale=None, vocabulary=None):
    terms = (vocabulary or {}).get(locale, {})
    lines = []
    if terms:
        visible = _slide_copy(spec, locale)
        code = spec.get('code', {})
        visible += '\n' + (code.get('source') or '') + '\n' + (code.get('output') or '')
        glossary = _vocabulary_line(visible, locale, terms)
        if glossary:
            lines.append(glossary)
    if spec.get('notes') is not None:
        lines.append(localized(spec['notes'], locale))
    else:
        other = (note_locale or {}).get(locale)
        if other is not None:
            copy = _slide_copy(spec, other, diagram_ascii=True)
            if copy:
                lines.append(copy)
    return '\n'.join(lines)

