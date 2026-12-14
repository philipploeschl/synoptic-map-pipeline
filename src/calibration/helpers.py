"""Helpers shared by calibration functions."""

import numpy as np

AU_M = 149597870691.0   # fallback if DSUN_REF is missing from the record


def dsun_au(meta):
    """Observer-Sun distance in AU. Raises instead of guessing a distance."""
    d = float(meta["DSUN_OBS"])
    # get_drms_parameters_* maps InvalidKeyname to 0
    if not np.isfinite(d) or d <= 0:
        raise ValueError(f"invalid DSUN_OBS={meta['DSUN_OBS']!r} for T_REC={meta.get('T_REC')}")

    try:
        ref = float(meta.get("DSUN_REF"))
    except (TypeError, ValueError):
        ref = AU_M
    if not np.isfinite(ref) or ref <= 0:
        ref = AU_M

    return d / ref


def check_range(value, valid_range, what):
    """Raise if value is outside valid_range = [min, max]. valid_range=None disables the check."""
    if valid_range is None:
        return
    lo, hi = valid_range
    if not (lo <= value <= hi):
        raise ValueError(f"{what}={value:.4f} outside the validity range [{lo}, {hi}] of the calibration")
