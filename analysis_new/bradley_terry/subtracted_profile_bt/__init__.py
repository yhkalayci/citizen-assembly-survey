"""Regular Bradley--Terry models on participant-subtracted profiles."""

from .model import (
    SubtractedProfileBTPredictor,
    SubtractedProfileBTTrainer,
)

__all__ = [
    "SubtractedProfileBTPredictor",
    "SubtractedProfileBTTrainer",
]
