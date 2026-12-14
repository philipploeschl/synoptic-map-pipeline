"""Registry and config binding for calibration functions.

A calibration is a function

    fn(data, meta, **args) -> (data, info)

    data : 2D frame array (remap frame, in Gauss)
    meta : the frame's DRMS keywords (DSUN_OBS, DSUN_REF, T_REC, INSTRUME, ...)
    args : keyword arguments from the config block of the instrument
    info : small dict describing what was applied, e.g. {"factor": 1.07, "dsun_au": 0.4};
           it ends up in the synoptic map's source table

Functions register themselves by name with @register("name") (see functions.py). The config
selects one per instrument:

    calibration:
      phi:
        function: dsun_linear
        args: {a: 1.0, b: 0.0}
      hmi:
        function: none
"""

import inspect

CALIBRATIONS = {}       # name -> function


def register(name):
    """Decorator: make a calibration function selectable by name from the config."""
    def deco(fn):
        if name in CALIBRATIONS:
            raise ValueError(f"calibration '{name}' registered twice")
        CALIBRATIONS[name] = fn
        return fn
    return deco


class Calibration:
    """A registered calibration function bound to its config args."""

    def __init__(self, name, args=None):
        if name not in CALIBRATIONS:
            raise ValueError(f"unknown calibration '{name}'. Available: {sorted(CALIBRATIONS)}")
        self.name = name
        self.args = dict(args or {})
        self.fn = CALIBRATIONS[name]

        # fail at startup on unknown or missing args, not after the DRMS queries
        try:
            inspect.signature(self.fn).bind(None, None, **self.args)
        except TypeError as e:
            raise ValueError(f"calibration '{name}': bad args {self.args}: {e}") from None

    def __call__(self, data, meta):
        return self.fn(data, meta, **self.args)

    def describe(self):
        """Short string for logs and the synoptic map header."""
        return f"{self.name}({', '.join(f'{k}={v}' for k, v in self.args.items())})"


class CalibrationSet:
    """One Calibration per instrument, built from the config 'calibration' block."""

    def __init__(self, block=None):
        block = block or {}
        self.by_instrument = {}
        for inst, entry in block.items():
            entry = entry or {}
            self.by_instrument[str(inst).upper()] = Calibration(entry.get("function", "none"),
                                                                entry.get("args"))
        self.default = Calibration("none")

    def for_instrument(self, instrume):
        # INSTRUME is "PHI" for PHI, and HMI_FRONT2 / HMI_SIDE1 / HMI_COMBINED for HMI
        key = str(instrume).upper().split("_")[0]
        return self.by_instrument.get(key, self.default)

    def describe(self, instrument):
        return self.for_instrument(instrument).describe()
