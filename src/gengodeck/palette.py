# Named theme colors shared by diagrams, bullet markers and timelines.
import colorsys
from collections.abc import Mapping
from typing import Literal

from .schema import Color, Model

ColorName = Literal['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'magenta', 'brown']
COLOR_NAMES = ('red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'magenta', 'brown')
HUES = (0, 30, 52, 145, 185, 215, 300, 25)


class Palette(Model):
    red: Color
    orange: Color
    yellow: Color
    green: Color
    cyan: Color
    blue: Color
    magenta: Color
    brown: Color


# Provide numeric color channels for theme-aware surfaces and contrast checks.
def channels(color):
    return tuple(int(color.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))


# Keep derived colors compatible with the presentation's hexadecimal color format.
def hexadecimal(values):
    return '#' + ''.join(f'{max(0, min(255, round(value * 255))):02X}' for value in values)


# Give diagram surfaces a restrained tint that still belongs to the chosen theme.
def blend(background, foreground, amount):
    return hexadecimal(tuple(a + (b - a) * amount for a, b in zip(channels(background), channels(foreground))))


# Describe background brightness so accents remain visible in light and dark themes.
def luminance(color):
    values = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels(color)]
    return sum(v * weight for v, weight in zip(values, (.2126, .7152, .0722)))


# Require visibly distinct foreground colors against the presentation background.
def contrast(first, second):
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + .05) / (dark + .05)


# Supply all eight named accents, preserving configured colors when they are present.
def generate_palette(theme):
    values = dict(theme) if isinstance(theme, Mapping) else theme.model_dump(exclude_none=True)
    supplied = values.get('palette')
    if supplied is None:
        supplied = values.get('pallete')
    if supplied is not None:
        return Palette.model_validate(supplied).model_dump()
    background = values.get('background', '#FFFFFF')
    dark = luminance(background) < .25
    _, _, saturation = colorsys.rgb_to_hls(*channels(values.get('accent', '#205185')))
    saturation = min(.75, max(.45, saturation))
    result = {}
    for name, hue in zip(COLOR_NAMES, HUES):
        lightness = .72 if dark else .43
        strength = .38 if name == 'brown' else saturation
        if name == 'brown':
            lightness = .64 if dark else .36
        color = hexadecimal(colorsys.hls_to_rgb(hue / 360, lightness, strength))
        for _ in range(40):
            if contrast(color, background) >= 4.5:
                break
            lightness = min(.95, lightness + .01) if dark else max(.15, lightness - .01)
            color = hexadecimal(colorsys.hls_to_rgb(hue / 360, lightness, strength))
        result[name] = color
    return result
