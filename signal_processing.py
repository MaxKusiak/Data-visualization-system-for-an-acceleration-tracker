import numpy as np
from scipy.signal import butter, sosfiltfilt


def apply_filter(data, filter_type, cutoff, fs, order=4):
    data = np.asarray(data, dtype=float)

    if data.size == 0:
        raise ValueError("Empty signal")

    if not np.all(np.isfinite(data)):
        raise ValueError("Invalid signal values")

    if fs <= 0:
        raise ValueError("Invalid sampling frequency")

    if not 0 < cutoff < fs / 2:
        raise ValueError("Invalid cutoff frequency")

    if not isinstance(order, int) or order < 1:
        raise ValueError("Invalid filter order")

    sos = butter(
        order,
        cutoff,
        btype=filter_type,
        fs=fs,
        output="sos"
    )

    return sosfiltfilt(sos, data)


def filter_axes(data, axes, filter_type, cutoff, fs, order=4):

    result = [None, None, None]

    for i in range(3):

        if axes[i]:

            result[i] = apply_filter(
                data[i],
                filter_type,
                cutoff,
                fs,
                order
            )

    return result
