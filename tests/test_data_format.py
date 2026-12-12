import json
import struct

import numpy as np
import pytest


def test_binary_measurements_round_trip(tmp_path):
    measurements = [
        (1.0, 2.0, 2.0),
        (-1.5, 0.25, 4.0),
        (0.0, 0.0, 9.81),
    ]
    binary_path = tmp_path / "measurements.bin"

    with binary_path.open("wb") as file:
        for row in measurements:
            file.write(struct.pack("<fff", *row))

    raw = binary_path.read_bytes()
    restored = list(struct.iter_unpack("<fff", raw))

    assert np.asarray(restored) == pytest.approx(np.asarray(measurements))


def test_incomplete_binary_record_is_rejected(tmp_path):
    binary_path = tmp_path / "broken.bin"
    binary_path.write_bytes(b"12345")  # One record must contain 12 bytes.

    with binary_path.open("rb") as file:
        raw = file.read()

    with pytest.raises(struct.error):
        list(struct.iter_unpack("<fff", raw))


def test_acceleration_vector_magnitude():
    x = np.array([3.0, 0.0, 1.0])
    y = np.array([4.0, 0.0, 2.0])
    z = np.array([0.0, 5.0, 2.0])

    magnitude = np.sqrt(x**2 + y**2 + z**2)

    assert magnitude == pytest.approx([5.0, 5.0, 3.0])


def test_json_metadata_round_trip(tmp_path):
    metadata = {
        "frequency": 100,
        "filter_type": "lowpass",
        "cutoff_frequency": 10.0,
        "event_mode": "above",
        "event_threshold": 2.0,
        "show_filtered_data": True,
        "events": [
            {
                "start_time": 0.1,
                "end_time": 0.3,
                "peak_time": 0.2,
                "peak_value": 3.5,
                "duration": 0.2,
            }
        ],
    }
    json_path = tmp_path / "session.json"
    json_path.write_text(json.dumps(metadata), encoding="utf-8")

    restored = json.loads(json_path.read_text(encoding="utf-8"))

    assert restored == metadata
