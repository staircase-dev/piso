"""
Tests for timezone-aware data, and for operands whose datetimes, or timedeltas, have
different resolutions.  The latter are common with pandas 3, which no longer defaults to
nanoseconds.
"""
import warnings

import pandas as pd
import pytest

import piso

TZ = "US/Eastern"

domains = pytest.mark.parametrize("domain", ["naive", "aware", "timedelta"])
units = pytest.mark.parametrize(
    "units", [("ns", "ns"), ("us", "ns"), ("ns", "us"), ("s", "us")]
)
closed_values = pytest.mark.parametrize("closed", ["left", "right"])


def make_index(days, domain, unit):
    index = pd.to_timedelta(days, unit="D")
    if domain != "timedelta":
        index = index + pd.Timestamp("2021-10-1")
    if domain == "aware":
        index = index.tz_localize(TZ)
    return index.as_unit(unit)


def make_intervals(tuples, domain, unit, closed):
    lefts, rights = zip(*tuples)
    return pd.IntervalIndex.from_arrays(
        make_index(lefts, domain, unit),
        make_index(rights, domain, unit),
        closed=closed,
    )


def assert_intervals(result, tuples, domain):
    lefts, rights = zip(*tuples)
    assert list(result.left) == list(make_index(lefts, domain, "ns"))
    assert list(result.right) == list(make_index(rights, domain, "ns"))
    if domain == "aware":
        assert str(result.left.tz) == TZ


@domains
@units
@closed_values
@pytest.mark.parametrize("container", [pd.Index, list, pd.Series])
def test_lookup(domain, units, closed, container):
    index = make_intervals([(0, 4), (7, 9)], domain, units[0], closed)
    df = pd.DataFrame({"A": [1, 2], "B": ["x", "y"]}, index=index)
    x = make_index([8, 5, 2], domain, units[1])
    result = piso.lookup(df, container(x))
    assert list(result.index) == list(x)
    assert result["A"].fillna(-1).tolist() == [2, -1, 1]
    assert result["B"].fillna("").tolist() == ["y", "", "x"]


@domains
@units
@closed_values
def test_lookup_scalar(domain, units, closed):
    index = make_intervals([(0, 4), (7, 9)], domain, units[0], closed)
    x = make_index([8], domain, units[1])[0]
    assert piso.lookup(pd.Series([1, 2], index=index), x).tolist() == [2]


@domains
@units
@closed_values
@pytest.mark.parametrize(
    "how, expected, a_values, c_values",
    [
        ("left", [(0, 2), (2, 4), (7, 8)], [1, 1, 2], [-1, 3, -1]),
        ("right", [(2, 4), (4, 5)], [1, -1], [3, 3]),
        ("inner", [(2, 4)], [1], [3]),
        ("outer", [(0, 2), (2, 4), (4, 5), (7, 8)], [1, 1, -1, 2], [-1, 3, 3, -1]),
    ],
)
def test_join(domain, units, closed, how, expected, a_values, c_values):
    df1 = pd.DataFrame(
        {"A": [1, 2]}, make_intervals([(0, 4), (7, 8)], domain, units[0], closed)
    )
    df2 = pd.DataFrame({"C": [3]}, make_intervals([(2, 5)], domain, units[1], closed))
    result = piso.join(df1, df2, how=how, sort=True)
    assert_intervals(result.index, expected, domain)
    assert result["A"].fillna(-1).tolist() == a_values
    assert result["C"].fillna(-1).tolist() == c_values


@domains
@units
@closed_values
@pytest.mark.parametrize("interval_index", [True, False])
def test_split(domain, units, closed, interval_index):
    intervals = make_intervals([(0, 4), (2, 5), (7, 8)], domain, units[0], closed)
    if not interval_index:
        intervals = intervals.array
    result = piso.split(intervals, make_index([3, 7.5], domain, units[1]))
    assert isinstance(result, type(intervals))
    assert result.closed == closed
    assert_intervals(
        result, [(0, 3), (3, 4), (2, 3), (3, 5), (7, 7.5), (7.5, 8)], domain
    )


@domains
@units
@closed_values
def test_contains(domain, units, closed):
    intervals = make_intervals([(0, 4), (2, 5), (7, 8)], domain, units[0], closed)
    x = make_index([3, 6], domain, units[1])
    result = piso.contains(intervals, x)
    pd.testing.assert_index_equal(result.columns, x)
    assert result.values.tolist() == [[True, False], [True, False], [False, False]]
    result = piso.contains(intervals, x, result="points")
    pd.testing.assert_index_equal(result.index, x)
    assert result.tolist() == [True, False]


@pytest.mark.parametrize("domain", ["naive", "aware"])
def test_no_warnings_from_pandas(domain):
    # tz-aware data gives Pandas4Warning with pandas 3.1 if .values is used
    intervals = make_intervals([(0, 4), (7, 8)], domain, "us", "left")
    x = make_index([3, 7.5], domain, "us")
    df = pd.DataFrame({"A": [1, 2]}, index=intervals)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert piso.isdisjoint(intervals)
        piso.contains(intervals, x)
        piso.split(intervals, x)
        piso.lookup(df, x)
        piso.join(df, df, suffixes=["1", "2"])
        piso.adjacency_matrix(intervals)
