"""Unit tests for src/calibration (no DRMS access needed)."""

import sys
from pathlib import Path

import numpy as np
import pytest

SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from calibration import CALIBRATIONS, Calibration, CalibrationSet, dsun_au, register
from config.config import Config
from utils.utils import create_src_fits_table

AU = 149597870691.0


def meta(d_au=0.5, **kw):
    # DRMS values come out of show_info as strings
    m = {"DSUN_OBS": str(d_au * AU), "DSUN_REF": "149597870691.0", "T_REC": "2025.03.18_19:00:46_TAI", "INSTRUME": "PHI"}
    m.update(kw)
    return m


def frame():
    return np.array([[1.0, -2.0], [np.nan, 4.0]], dtype=np.float32)


def test_registry_contains_builtins():
    assert {"none", "dsun_linear"} <= set(CALIBRATIONS)


def test_register_rejects_duplicate_name():
    with pytest.raises(ValueError, match="registered twice"):
        register("none")(lambda data, meta: (data, {}))


def test_none_is_identity():
    data = frame()
    out, info = Calibration("none")(data, meta())
    assert out is data
    assert info["factor"] == 1.0


def test_dsun_linear_defaults_scale_by_one():
    data = frame()
    out, info = Calibration("dsun_linear")(data, meta(0.3))
    np.testing.assert_array_equal(out, data)   # includes NaN positions
    assert info["factor"] == 1.0
    assert out.dtype == np.float32


def test_dsun_linear_factor():
    # factor = a + b*d = 2.0 + 0.5*0.4 = 2.2
    out, info = Calibration("dsun_linear", {"a": 2.0, "b": 0.5})(frame(), meta(0.4))
    assert info["factor"] == pytest.approx(2.2)
    assert info["dsun_au"] == pytest.approx(0.4)
    np.testing.assert_allclose(out[0], np.array([1.0, -2.0]) * 2.2, rtol=1e-6)
    assert np.isnan(out[1, 0])
    assert out.dtype == np.float32             # no silent upcast


def test_dsun_linear_does_not_modify_input():
    data = frame()
    before = data.copy()
    Calibration("dsun_linear", {"a": 3.0})(data, meta())
    np.testing.assert_array_equal(data, before)


@pytest.mark.parametrize("bad", ["0", 0, "nan", "-1.0", "InvalidKeyname"])
def test_invalid_dsun_obs_raises(bad):
    with pytest.raises(ValueError):
        Calibration("dsun_linear")(frame(), meta(DSUN_OBS=bad))


def test_dsun_ref_fallback():
    # missing / invalid DSUN_REF falls back to 1 AU
    for ref in (None, 0, "0", "nan"):
        m = meta(0.5, DSUN_REF=ref)
        assert dsun_au(m) == pytest.approx(0.5)


def test_valid_range():
    cal = Calibration("dsun_linear", {"a": 1.1, "valid_range_au": [0.28, 1.0]})
    cal(frame(), meta(0.5))
    with pytest.raises(ValueError, match="validity range"):
        cal(frame(), meta(0.2))
    with pytest.raises(ValueError, match="validity range"):
        cal(frame(), meta(1.2))


def test_non_positive_factor_raises():
    with pytest.raises(ValueError, match="non-positive"):
        Calibration("dsun_linear", {"a": 1.0, "b": -3.0})(frame(), meta(0.5))   # 1 - 1.5 < 0


def test_unknown_function_fails_at_build_time():
    with pytest.raises(ValueError, match="unknown calibration"):
        Calibration("dsun_linar")


def test_bad_args_fail_at_build_time():
    with pytest.raises(ValueError, match="bad args"):
        Calibration("dsun_linear", {"c": 1.0})        # unknown arg
    with pytest.raises(ValueError, match="bad args"):
        Calibration("none", {"a": 1.0})                # none takes no args


def test_calibration_set_dispatch():
    cs = CalibrationSet({"phi": {"function": "dsun_linear", "args": {"a": 2.0}},
                         "hmi": {"function": "none"}})
    assert cs.for_instrument("PHI").name == "dsun_linear"
    for inst in ("HMI_FRONT2", "HMI_SIDE1", "HMI_COMBINED"):
        assert cs.for_instrument(inst).name == "none"
    assert cs.for_instrument("SOMETHING_ELSE").name == "none"
    assert cs.describe("PHI") == "dsun_linear(a=2.0)"
    assert cs.describe("HMI") == "none()"


def test_empty_calibration_set_is_identity():
    assert CalibrationSet(None).for_instrument("PHI").name == "none"


def test_config_default_is_none(tmp_path):
    cfg = Config(tmp_path / "missing.yaml")        # warns, uses all defaults
    assert cfg.calibration["phi"] == {"function": "none", "args": {}}
    assert cfg.calibration["hmi"] == {"function": "none", "args": {}}


def test_config_yaml_overrides_per_instrument(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("calibration:\n  phi:\n    function: dsun_linear\n    args: {a: 1.2, b: 0.1}\n")
    cfg = Config(p)
    assert cfg.calibration["phi"] == {"function": "dsun_linear", "args": {"a": 1.2, "b": 0.1}}
    assert cfg.calibration["hmi"] == {"function": "none", "args": {}}   # default kept
    cs = CalibrationSet(cfg.calibration)
    assert cs.for_instrument("PHI").args == {"a": 1.2, "b": 0.1}


def test_source_table_has_calfac():
    imrec = [
        {"src": "PHI", "crln_obs": 10.0, "tobs": "t1", "filename": "f1", "cal": {"factor": 1.25}},
        {"src": "PHI", "crln_obs": 12.0, "tobs": "t2", "filename": "f2"},     # no cal info -> NaN
    ]
    table = create_src_fits_table(imrec)
    assert "CALFAC" in table.columns.names
    assert table.data["CALFAC"][0] == pytest.approx(1.25)
    assert np.isnan(table.data["CALFAC"][1])
