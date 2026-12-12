import numpy as np
import pytest

# signal_processing.py is a project dependency imported by main.py.
# These tests exercise its public API exactly as used by the application.
sp = pytest.importorskip(
    "signal_processing",
    reason="Add the project's signal_processing.py to the project root."
)
apply_filter = sp.apply_filter
filter_axes = sp.filter_axes


def test_lowpass_filter_reduces_high_frequency_component():
    fs = 200
    t = np.arange(0, 2, 1 / fs)
    low = np.sin(2 * np.pi * 2 * t)
    high = 0.7 * np.sin(2 * np.pi * 40 * t)
    signal = low + high

    filtered = apply_filter(signal, "lowpass", 5, fs, order=4)

    assert len(filtered) == len(signal)
    # The filtered signal should retain the slow component while
    # substantially reducing the high-frequency component.
    assert np.std(filtered - low) < np.std(signal - low)


def test_highpass_filter_reduces_low_frequency_component():
    fs = 200
    t = np.arange(0, 3, 1 / fs)
    low = np.sin(2 * np.pi * 2 * t)
    high = 0.7 * np.sin(2 * np.pi * 40 * t)
    signal = low + high

    filtered = apply_filter(signal, "highpass", 10, fs, order=4)

    assert len(filtered) == len(signal)
    assert np.std(filtered - high) < np.std(signal - high)


def test_filter_axes_only_filters_selected_axis():
    fs = 100
    t = np.arange(0, 2, 1 / fs)
    axes = [
        np.sin(2 * np.pi * 2 * t) + 0.5 * np.sin(2 * np.pi * 30 * t),
        np.cos(2 * np.pi * 3 * t),
        np.sin(2 * np.pi * 4 * t),
    ]

    result = filter_axes(
        axes, [True, False, False], "lowpass", 5, fs, order=4
    )

    assert len(result) == 3
    assert result[0] is not None
    assert result[1] is None
    assert result[2] is None


@pytest.mark.parametrize(
    "signal,filter_type,cutoff,fs",
    [
        ([1, 2, 3], "not-a-filter", 5, 100),
        ([1, 2, 3], "lowpass", 0, 100),
        ([1, 2, 3], "lowpass", 60, 100),
    ],
)
def test_filter_rejects_invalid_configuration(signal, filter_type, cutoff, fs):
    with pytest.raises((ValueError, TypeError)):
        apply_filter(signal, filter_type, cutoff, fs, order=4)
