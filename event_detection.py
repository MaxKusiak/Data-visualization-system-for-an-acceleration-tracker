import numpy as np
from scipy.signal import find_peaks


def detect_threshold_events(data, time, mode="above",
                            threshold=None, lower=None, upper=None):

    data = np.asarray(data, dtype=float)
    time = np.asarray(time, dtype=float)

    if len(data) != len(time):
        raise ValueError("Data and time arrays must have the same length")

    if len(data) == 0:
        return []

    # Формуємо маску відповідно до режиму
    if mode == "above":
        if threshold is None:
            raise ValueError("Threshold is not specified")

        mask = data >= threshold

    elif mode == "range":
        if lower is None or upper is None:
            raise ValueError("Both range boundaries must be specified")

        if lower > upper:
            raise ValueError("Lower boundary cannot be greater than upper")

        mask = (data >= lower) & (data <= upper)

    else:
        raise ValueError(f"Unknown detection mode: {mode}")

    # Знаходимо переходи False -> True та True -> False
    changes = np.diff(
        np.concatenate(([False], mask, [False])).astype(int)
    )

    starts = np.where(changes == 1)[0]
    ends = np.where(changes == -1)[0] - 1

    events = []

    for start, end in zip(starts, ends):

        peak = start + np.argmax(data[start:end + 1])

        events.append({
            "start_time": time[start],
            "end_time": time[end],
            "peak_time": time[peak],
            "peak_value": data[peak],
            "duration": time[end] - time[start]
        })

    return events


def detect_peaks(data, time, fs,
                 height, prominence, distance):

    peaks, properties = find_peaks(
        data,
        height=height,
        prominence=prominence,
        distance=max(1, int(distance * fs))
    )

    events = []

    for i, peak in enumerate(peaks):

        events.append({
            "start_time": time[peak],
            "end_time": time[peak],
            "peak_time": time[peak],
            "peak_value": data[peak],
            "duration": 0,
            "prominence": properties["prominences"][i]
        })

    return events



def detect_impacts(data, time, fs, height, prominence, distance, mode="peaks"):
    """Find impact-like peaks or rapid changes in a sampled signal.

    mode="peaks": finds positive and negative signal peaks by using abs(data).
    mode="changes": finds peaks of the absolute first derivative.
    """
    data = np.asarray(data, dtype=float)
    time = np.asarray(time, dtype=float)

    if data.ndim != 1 or time.ndim != 1:
        raise ValueError("Data and time must be one-dimensional arrays")
    if len(data) != len(time):
        raise ValueError("Data and time arrays must have the same length")
    if len(data) < 3:
        return []
    if fs <= 0:
        raise ValueError("Sampling frequency must be greater than zero")
    if distance < 0:
        raise ValueError("Minimum distance cannot be negative")

    if mode == "peaks":
        peak_signal = np.abs(data)
    elif mode == "changes":
        # Approximate signal derivative in signal-units per second.
        peak_signal = np.abs(np.diff(data, prepend=data[0])) * fs
    else:
        raise ValueError(f"Unknown impact detection mode: {mode}")

    peaks, properties = find_peaks(
        peak_signal,
        height=height,
        prominence=prominence,
        distance=max(1, int(round(distance * fs)))
    )

    impacts = []
    for i, peak in enumerate(peaks):
        impacts.append({
            "time": float(time[peak]),
            "peak_value": float(data[peak]),
            "peak_strength": float(peak_signal[peak]),
            "prominence": float(properties["prominences"][i]),
            "index": int(peak)
        })

    return impacts
