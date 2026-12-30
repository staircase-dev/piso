import pandas as pd
import staircase as sc

from piso._exceptions import ClosedValueError, DegenerateIntervalError


def _to_numpy(index):
    # Timezone-aware indexes give UTC times as datetime64 values.  This is explicit since
    # .values, for timezone-aware data, is deprecated in pandas 3.1 and will change.
    if getattr(index, "tz", None) is not None:
        index = index.tz_convert(None)
    return index.values


def _get_indexer(interval_index, x):
    # Equivalent to interval_index.get_indexer(x), but allows datetimes, or timedeltas,
    # to have different resolutions.  Versions of pandas before 3.1 raise a ValueError.
    x = pd.Index(x)
    units = [getattr(index, "unit", None) for index in (interval_index.left, x)]
    if None not in units and units[0] != units[1]:
        unit = max(units, key=["s", "ms", "us", "ns"].index)
        x = x.as_unit(unit)
        interval_index = pd.IntervalIndex.from_arrays(
            interval_index.left.as_unit(unit),
            interval_index.right.as_unit(unit),
            closed=interval_index.closed,
        )
    return interval_index.get_indexer(x)


def _validate_intervals(interval_array):
    if not all(interval_array.length):  # test for degenerate intervals
        raise DegenerateIntervalError(interval_array)
    if interval_array.closed not in ("left", "right"):
        raise ClosedValueError(interval_array.closed)


def _interval_x_to_stairs(interval_array):
    # can be used with interval, interval array, interval index
    assert interval_array.closed in {"left", "right"}
    return sc.Stairs(
        start=interval_array.left,
        end=interval_array.right,
        closed=interval_array.closed,
    )


def _boolean_stairs_to_interval_array(stairs, cls):
    if stairs.identical(0):
        return cls([], closed=stairs.closed)
    return cls.from_arrays(
        stairs.step_changes.index[::2],
        stairs.step_changes.index[1::2],
        closed=stairs.closed,
    )
