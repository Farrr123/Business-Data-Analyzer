"""Apple-inspired calm desktop UI package for Business Data Analyzer."""

from analyzer.ui.column_mapper import (
    CANONICAL_FIELDS,
    OPTIONAL_FIELDS,
    REQUIRED_FIELDS,
    suggest_column_mapping,
)
from analyzer.ui.icons import create_app_icon, svg_icon, svg_pixmap
from analyzer.ui.theme import apply_card_shadow, build_stylesheet
from analyzer.ui.widgets import NoScrollComboBox, SegmentedControl, StyledCheckBox

__all__ = [
    "CANONICAL_FIELDS",
    "OPTIONAL_FIELDS",
    "REQUIRED_FIELDS",
    "NoScrollComboBox",
    "SegmentedControl",
    "StyledCheckBox",
    "apply_card_shadow",
    "build_stylesheet",
    "create_app_icon",
    "suggest_column_mapping",
    "svg_icon",
    "svg_pixmap",
]
