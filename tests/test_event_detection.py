import numpy as np
import pytest

from event_detection import detect_threshold_events, detect_impacts


def test_above_threshold_finds_contiguous_intervals():
    data = np.array([0, 2, 3, 0, 4, 5, 0], dtype=float)
    time = np.arange(len(data), dtype=float) / 10

    events = detect_threshold_events(data, time, mode="above", threshold=2)

    assert len(events) == 2
    assert events[0]["start_time"] == pytest.approx(0.1)
    assert events[0]["end_time"] == pytest.approx(0.2)
    assert events[0]["peak_value"] == pytest.approx(3)
    assert events[1]["start_time"] == pytest.approx(0.4)
    assert events[1]["end_time"] == pytest.approx(0.5)


def test_range_mode_includes_both_boundaries():
    data = np.array([0, 1, 2, 3, 4, 2, 0], dtype=float)
    time = np.arange(len(data), dtype=float)

    events = detect_threshold_events(
        data, time, mode="range", lower=1, upper=3
    )

    assert len(events) == 2
    assert events[0]["start_time"] == pytest.approx(1)
    assert events[0]["end_time"] == pytest.approx(3)
    assert events[1]["start_time"] == pytest.approx(5)


def test_single_sample_event_is_detected():
    events = detect_threshold_events(
        [0, 5, 0], [0, 1, 2], mode="above", threshold=4
    )
    assert len(events) == 1
    assert events[0]["start_time"] == events[0]["end_time"] == 1
    assert events[0]["duration"] == 0


def test_empty_input_returns_no_events():
    assert detect_threshold_events([], [], mode="above", threshold=1) == []


def test_mismatched_data_and_time_lengths_raise_error():
    with pytest.raises(ValueError):
        detect_threshold_events([1, 2], [0], mode="above", threshold=1)


def test_missing_threshold_raises_error():
    with pytest.raises(ValueError):
        detect_threshold_events([1, 2], [0, 1], mode="above")


def test_invalid_range_raises_error():
    with pytest.raises(ValueError):
        detect_threshold_events(
            [1, 2], [0, 1], mode="range", lower=3, upper=1
        )


def test_unknown_mode_raises_error():
    with pytest.raises(ValueError):
        detect_threshold_events([1], [0], mode="unknown")


def test_impact_detection_finds_positive_and_negative_peaks():
    data = np.array([0, 1, 4, 1, 0, -1, -5, -1, 0], dtype=float)
    time = np.arange(len(data), dtype=float) / 10

    impacts = detect_impacts(
        data, time, fs=10, height=3, prominence=2,
        distance=0.1, mode="peaks"
    )

    assert len(impacts) == 2
    assert [item["peak_value"] for item in impacts] == pytest.approx([4, -5])


def test_impact_changes_mode_detects_rapid_transition():
    data = np.array([0, 0, 0, 5, 5, 5, 0, 0], dtype=float)
    time = np.arange(len(data), dtype=float) / 10

    impacts = detect_impacts(
        data, time, fs=10, height=20, prominence=10,
        distance=0.1, mode="changes"
    )

    assert len(impacts) >= 1
    assert all(item["peak_strength"] >= 20 for item in impacts)


@pytest.mark.parametrize("fs,distance", [(0, 0.1), (-1, 0.1), (10, -0.1)])
def test_impact_detection_rejects_invalid_parameters(fs, distance):
    with pytest.raises(ValueError):
        detect_impacts(
            [0, 1, 0], [0, 1, 2], fs=fs, height=0,
            prominence=0, distance=distance
        )
