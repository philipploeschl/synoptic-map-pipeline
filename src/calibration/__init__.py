"""Pluggable per-frame magnetogram calibration.

    registry.py   register decorator, Calibration / CalibrationSet (config -> callable)
    helpers.py    helpers shared by calibration functions (distance in AU, validity range)
    functions.py  the calibration functions themselves

See registry.py for the function signature and the config format.
"""

from .registry import CALIBRATIONS, Calibration, CalibrationSet, register
from .helpers import AU_M, check_range, dsun_au
from . import functions  # noqa: F401  (importing registers the built-in calibrations)

__all__ = ["CALIBRATIONS", "Calibration", "CalibrationSet", "register",
           "AU_M", "check_range", "dsun_au", "functions"]
