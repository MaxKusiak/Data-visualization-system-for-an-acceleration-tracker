import numpy as np
from scipy.signal import find_peaks


def detect_threshold_events(data, time, threshold):

    mask = data >= threshold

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
