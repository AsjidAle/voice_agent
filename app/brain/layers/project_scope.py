"""Layer: Project scope. The job itself: what needs doing, where (postcode, address), how urgent, the property (its
type, how many storeys) and any insurance claim, plus a business's own custom questions.

They're asked one at a time by the details engine in wrap_up.py (flow_turn), in the order the business's question
settings give (app/questions.py; the wording is the industry pack's QUALIFY_FIELDS). Which question belongs to this
layer: layers.QUESTION_LAYERS. Here: understanding the answers about the job.
"""
import re


def _urgency(text):
    t = (text or "").lower()
    if re.search(r"now|today|active|urgent|emergency|asap|leak", t):
        return "emergency"
    if re.search(r"week|soon|few days|month", t):
        return "soon"
    return "planning"


class ProjectScopeLayer:
    """Project scope: the steps and handlers of this layer (mixed into respond._Turn)."""
