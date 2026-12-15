# Compact, localized diagram labels for presenter notes.
import unicodedata

from ..diagram.model import DiagramFigure
from ..notes import localized, plain_markdown


# Measure multilingual note rows without treating wide CJK letters as narrow characters.
def display_width(text):
    return sum(0 if unicodedata.combining(char) else
               2 if unicodedata.east_asian_width(char) in ('W', 'F') else 1 for char in text)


# Keep each node on one line and nearby horizontal nodes together, without drawn connections.
def render_ascii(diagram, locale):
    spec = diagram if isinstance(diagram, DiagramFigure) else DiagramFigure.model_validate(diagram)
    boxes = [(index, item) for index, item in enumerate(spec.elements) if item.type == 'box']
    containers = {index for index, box in boxes if any(
        other_index != index and box.x <= other.x and box.y <= other.y
        and box.x + box.width >= other.x + other.width
        and box.y + box.height >= other.y + other.height
        and box.width * box.height > other.width * other.height
        for other_index, other in boxes)}
    groups = {}
    for index, item in enumerate(spec.elements):
        if item.type != 'text':
            continue
        owners = [(owner_index, box) for owner_index, box in boxes
                  if box.x <= item.x <= box.x + box.width and box.y <= item.y <= box.y + box.height]
        owner = min(owners, key=lambda pair: pair[1].width * pair[1].height) if owners else None
        grouped = owner is not None and owner[0] not in containers
        key = ('box', owner[0]) if grouped else ('text', index)
        group = groups.setdefault(key, {'x': owner[1].x if grouped else item.x, 'items': []})
        group['items'].append(item)

    blocks = []
    for group in groups.values():
        items = sorted(group['items'], key=lambda item: (item.y, item.x))
        label = ' '.join(' '.join(plain_markdown(localized(item.text, locale)).split()) for item in items)
        if label.strip():
            blocks.append({'x': group['x'], 'y': items[0].y, 'size': items[0].size, 'label': label.strip()})

    rows = []
    for block in sorted(blocks, key=lambda item: (item['y'], item['x'])):
        tolerance = max(spec.height * 0.025, min(block['size'], rows[-1][0]['size']) * 1.2) if rows else 0
        if rows and block['y'] - rows[-1][0]['y'] <= tolerance:
            rows[-1].append(block)
        else:
            rows.append([block])
    return '\n'.join('  '.join('|' + block['label'] + '|' for block in sorted(row, key=lambda item: item['x']))
                     for row in rows)
