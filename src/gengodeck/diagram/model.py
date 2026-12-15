# Transparent diagram canvases with ordered boxes, localized labels and connectors.
from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..palette import ColorName
from ..schema import Localized, Model

Coordinate = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Point = Annotated[list[Coordinate], Field(min_length=2, max_length=2)]
Tone = Literal['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'magenta', 'brown', 'neutral']
Ink = ColorName | Literal['foreground', 'muted', 'accent']


class DiagramBox(Model):
    type: Literal['box']
    x: Coordinate
    y: Coordinate
    width: Positive
    height: Positive
    tone: Tone = 'blue'
    fill: Literal['subtle', 'solid', 'none', 'background'] = 'subtle'
    border: Literal['solid', 'dashed', 'none'] = 'solid'
    radius: Coordinate = 14.0
    stroke_width: Coordinate = 2.0
    fill_opacity: Annotated[float, Field(ge=0, le=1)] = 1.0


class DiagramText(Model):
    type: Literal['text']
    x: Coordinate
    y: Coordinate  # Text baseline, not the top of a text box.
    text: Localized
    size: Positive = 27.0
    weight: Annotated[int, Field(ge=100, le=900)] = 400
    align: Literal['left', 'center', 'right'] = 'center'
    color: Ink = 'foreground'
    max_width: Positive | None = None
    line_height: Positive = 1.25


class DiagramConnector(Model):
    type: Literal['connector']
    points: list[Point] = Field(min_length=2)
    color: Ink = 'muted'
    stroke_width: Positive = 2.6
    head: Literal['none', 'start', 'end', 'both'] = 'end'
    dashed: bool = False


DiagramElement = Annotated[DiagramBox | DiagramText | DiagramConnector, Field(discriminator='type')]


class DiagramFigure(Model):
    type: Literal['diagram'] = 'diagram'
    width: Positive = 1200.0
    height: Positive = 600.0
    title: Localized | None = None
    elements: list[DiagramElement] = Field(min_length=1)

    # Keep boxes, labels and connector routes inside the declared drawing area.
    @model_validator(mode='after')
    def inside_canvas(self):
        for index, element in enumerate(self.elements):
            if isinstance(element, DiagramBox):
                valid = element.x + element.width <= self.width and element.y + element.height <= self.height
            elif isinstance(element, DiagramConnector):
                valid = all(x <= self.width and y <= self.height for x, y in element.points)
            else:
                valid = element.x <= self.width and element.y <= self.height
                extra_lines = max(len(text.splitlines()) - 1 for text in element.text.values())
                valid = valid and element.y + extra_lines * element.size * element.line_height <= self.height
                if element.max_width:
                    left = element.x - element.max_width * ({'left': 0, 'center': .5, 'right': 1}[element.align])
                    valid = valid and left >= 0 and left + element.max_width <= self.width
            if not valid:
                raise ValueError(f'Diagram element {index} extends outside its canvas')
        return self
