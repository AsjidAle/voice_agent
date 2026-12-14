"""Layer: Style and color. Choosing the look: the style of tiles, slates or gutters, and their color.

No step asks about style or color yet. A caller's question about them is answered by the Questions layer (the
business's approved answers and its website) and tagged as this layer (layers.TOPICS), so it shows up here when
reviewing calls. To make it a stage of its own: add its steps and handlers here, its questions to
layers.QUESTION_LAYERS, and the steps to respond._Turn.STEPS.
"""


class StyleColorLayer:
    """Style and color: the steps and handlers of this layer (mixed into respond._Turn)."""
