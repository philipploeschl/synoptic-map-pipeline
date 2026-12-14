"""Calibration functions. Each one is registered by name and selectable from the config.

To add a calibration, write a function  fn(data, meta, **args) -> (data, info)  here (or in a new
module that is imported in __init__.py) and decorate it with @register("my_name").
"""

import numpy as np

from .helpers import check_range, dsun_au
from .registry import register


@register("none")
def none(data, meta):
    """Identity. Default for all instruments."""
    return data, {"factor": 1.0}


@register("dsun_linear")
def dsun_linear(data, meta, *, a=1.0, b=0.0, valid_range_au=None):
    """B_cal = B * (a + b * d), d = DSUN_OBS / DSUN_REF in AU.

    The defaults a=1.0, b=0.0 give a factor of exactly 1 (data unchanged).
    valid_range_au=[min, max] restricts the distances the fit may be applied to.
    """
    d = dsun_au(meta)
    check_range(d, valid_range_au, "DSUN_OBS [AU]")

    factor = float(a) + float(b) * d
    if not np.isfinite(factor) or factor <= 0:
        # a non-positive factor would zero the data or flip the field polarity
        raise ValueError(f"dsun_linear gives a non-positive factor {factor} at d={d:.4f} AU (a={a}, b={b})")

    return data * factor, {"factor": factor, "dsun_au": d}
