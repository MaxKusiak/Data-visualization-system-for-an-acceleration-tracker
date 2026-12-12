# Data visualization system for an acceleration tracker

Desktop application for receiving, visualizing and analyzing measurements from a three-axis accelerometer. The application is built with Python, PySide6, pyqtgraph, NumPy and SciPy.

## Main capabilities

1. **Serial data acquisition** — list and refresh COM ports, select a port and baud rate, connect/disconnect, and receive continuous X/Y/Z samples in a background thread.
2. **Acceleration visualization** — display X, Y and Z components together or separately, as well as the acceleration-vector magnitude \(M=\sqrt{X^2+Y^2+Z^2}\). Graphs support synchronized axes and movable time cursors.
3. **Signal filtering** — apply fourth-order Butterworth low-pass or high-pass filtering to selected axes and/or the magnitude signal. Filtered curves can be displayed with the original data.
4. **Interval detection** — find continuous regions where the selected signal is above a threshold or lies within a specified range. Results include start/end time, duration and maximum value.
5. **Peak and rapid-change detection** — find positive/negative amplitude peaks or peaks in the absolute first derivative. The minimum height, prominence and time distance are configurable.
6. **Session persistence** — save raw samples in a binary `.bin` file and analysis/display settings in a `.json` file; restore a session by opening its JSON file.
7. **Contextual help** — show or hide tooltips for controls.

## Project structure

```text
project/
├── main.py
├── signal_processing.py
├── event_detection.py
├── assets/
│   ├── settings.json
│   └── style.css
├── tests/
│   ├── test_event_detection.py
│   ├── test_filtering.py
│   └── test_data_format.py
├── pytest.ini
└── README.md
```

The application reads the sampling frequency from `assets/settings.json`. The serial device must send each sample as three little-endian 32-bit floating-point numbers in X, Y, Z order (`<fff`, 12 bytes per sample). The selected baud rate must match the device.

## Requirements and installation

- Python 3.10 or newer (choose a version supported by the installed dependencies)
- NumPy, SciPy, PySide6, pyqtgraph, pyserial
- pytest (only for running tests)

Create and activate a virtual environment, then install dependencies:

```bash
# Linux / macOS
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install numpy scipy PySide6 pyqtgraph pyserial pytest
```

```powershell
# Windows PowerShell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install numpy scipy PySide6 pyqtgraph pyserial pytest
```

Example `assets/settings.json`:

```json
{
    "frequency": 100
}
```

Here, `frequency` is the sampling frequency in samples per second (Hz). It must be positive and should match the actual sampling rate of the device.

## Launching

Run from the project root so that relative paths to `assets/` resolve correctly:

```bash
python main.py
```

## Example workflow

1. Connect the accelerometer or a serial-port simulator to the computer.
2. Launch the application. Select the corresponding COM port; use **Refresh ports list** if it is not displayed.
3. Select the device's baud rate and click **Connect port**.
4. Click **Receive data**. The application receives X/Y/Z samples and updates the plots. The magnitude plot is calculated as \(M=\sqrt{X^2+Y^2+Z^2}\).
5. Inspect the combined plot or enable **Separate the projection graphs** to show X, Y and Z independently. Enable **Sync X-axis** and/or **Sync Y-axis** to synchronize graph ranges.
6. To filter measurements, enable **Show filtered data**, choose **Low-pass** or **High-pass**, set the cutoff frequency, select axes and/or **Module**, then click **Apply filter**.
7. To find intervals, enable **Show event detection**, select X, Y, Z or Module, choose **Above threshold** or **Within range**, set the corresponding threshold/bounds and click **Find the intervals**. Click a table row to focus the plot on that interval.
8. To find peaks or sharp changes, choose **Signal peaks** or **Sharp changes**, configure minimum peak strength, prominence and minimum distance, then click **Find impacts**. Select a result to focus the graph around it.
9. Enable **Show cursors** and choose a cursor mode to inspect signal values at specific times. **Sync cursors** synchronizes cursor positions between plots.
10. Choose **File → Save** and save the JSON session file. The matching BIN file is saved beside it. Later, choose **File → Open** and select the JSON file; keep both files together.

## Function and API reference

The functions below are documented from the application's `main.py`, `signal_processing.py` and `event_detection.py` modules. `self` in a method signature is the current `MainWindow` or `SerialReader` object and is supplied automatically by Python.

### `signal_processing.py`

#### `apply_filter(data, filter_type, cutoff, fs, order=4)`
Applies a Butterworth filter to one one-dimensional signal and returns the filtered NumPy array.

| Parameter | Meaning |
|---|---|
| `data` | Input signal (array-like numeric samples). Must not be empty and must contain only finite values. |
| `filter_type` | Filter type accepted by SciPy, normally `"lowpass"` or `"highpass"`. |
| `cutoff` | Cutoff frequency in Hz; must satisfy `0 < cutoff < fs / 2`. |
| `fs` | Sampling frequency in Hz; must be positive. |
| `order` | Butterworth filter order; positive integer, default `4`. |

Raises `ValueError` for an empty/invalid signal, invalid sampling/cutoff frequency or invalid filter order. Filtering uses `butter(..., output="sos")` and `sosfiltfilt`, so the filter is applied forward and backward (zero-phase filtering).

#### `filter_axes(data, axes, filter_type, cutoff, fs, order=4)`
Applies `apply_filter` only to the selected acceleration axes. Returns a list `[filtered_x, filtered_y, filtered_z]`; an unselected axis is `None`.

| Parameter | Meaning |
|---|---|
| `data` | Three-element sequence containing X, Y and Z signal arrays, in that order. |
| `axes` | Three-element boolean sequence `[filter_x, filter_y, filter_z]`. `True` means filter that axis. |
| `filter_type` | `"lowpass"` or `"highpass"`. |
| `cutoff` | Cutoff frequency in Hz. |
| `fs` | Sampling frequency in Hz. |
| `order` | Filter order; default `4`. |

### `event_detection.py`

#### `detect_threshold_events(data, time, mode="above", threshold=None, lower=None, upper=None)`
Finds contiguous intervals satisfying the selected condition. Returns a list of dictionaries with `start_time`, `end_time`, `peak_time`, `peak_value` and `duration`.

| Parameter | Meaning |
|---|---|
| `data` | One-dimensional signal to analyze. |
| `time` | Time coordinate for each sample, in seconds; must have the same length as `data`. |
| `mode` | `"above"` to find samples `>= threshold`, or `"range"` to find samples inclusively between `lower` and `upper`. |
| `threshold` | Threshold used in `"above"` mode. Required in that mode. |
| `lower` | Inclusive lower boundary for `"range"` mode. Required in that mode. |
| `upper` | Inclusive upper boundary for `"range"` mode. Required in that mode and must be greater than or equal to `lower`. |

Returns an empty list when the input signal is empty or no interval matches. Raises `ValueError` for mismatched data/time lengths, missing parameters or an unknown mode.

#### `detect_peaks(data, time, fs, height, prominence, distance)`
Finds positive peaks using SciPy's `find_peaks`. Returns a list of event dictionaries containing the peak time/value and prominence.

| Parameter | Meaning |
|---|---|
| `data` | One-dimensional signal. |
| `time` | Time array corresponding to `data`. |
| `fs` | Sampling frequency in Hz; used to convert `distance` from seconds to samples. |
| `height` | Minimum peak height. |
| `prominence` | Minimum peak prominence. |
| `distance` | Minimum separation between peaks, in seconds; internally converted to samples. |

This is a lower-level positive-peak helper. The application's impact panel uses `detect_impacts` instead.

#### `detect_impacts(data, time, fs, height, prominence, distance, mode="peaks")`
Finds signal peaks or rapid changes. Returns a list of dictionaries with `time`, `peak_value`, `peak_strength`, `prominence` and `index`.

| Parameter | Meaning |
|---|---|
| `data` | One-dimensional signal to analyze. |
| `time` | One-dimensional time array in seconds; same length as `data`. |
| `fs` | Positive sampling frequency in Hz. |
| `height` | Minimum peak strength. In `"peaks"` mode this is absolute signal amplitude; in `"changes"` mode it is the approximate absolute derivative (signal units per second). |
| `prominence` | Minimum prominence passed to SciPy peak detection. |
| `distance` | Minimum time between detections, in seconds; cannot be negative. |
| `mode` | `"peaks"` detects positive and negative peaks using `abs(data)`; `"changes"` detects peaks in `abs(diff(data)) * fs`. Default: `"peaks"`. |

Returns an empty list for fewer than three samples. Raises `ValueError` for non-1D arrays, different data/time lengths, invalid sampling frequency, negative distance or unknown mode.

### `main.py` — application helpers and methods

The graphical interface is implemented by `MainWindow(QMainWindow)`. Most methods below are connected to interface controls and normally do not need to be called directly from another module.

| Function / method | Parameters | Purpose |
|---|---|---|
| `is_float(s)` | `s`: text to check; decimal comma is accepted. | Returns `True` if the text can be converted to a finite floating-point number; otherwise `False`. |
| `MainWindow.__init__()` | None (apart from implicit `self`). | Creates the window, initializes measurement/analysis state, builds controls and graphs, reads the stylesheet and registers tooltips. |
| `open_file()` | None. | Opens a file dialog and loads the selected JSON session. |
| `load_file(file_path)` | `file_path`: path to a session `.json` file. | Reads session metadata and the matching `.bin` samples, restores analysis and display settings, refreshes result tables and plots. |
| `save_file()` | None. | Opens a save dialog and writes raw samples to BIN plus settings/results to JSON. |
| `connect_port()` | None. | Creates and starts a `SerialReader` using the currently selected port and baud rate, and connects its signals to the window. |
| `on_connected()` | None. | Handles the serial reader's connected signal and updates the connection/recording state. |
| `on_disconnected()` | None. | Handles the serial reader's disconnected signal and updates the connection state. |
| `disconnect_port()` | None. | Stops the serial reader and updates the connection state. |
| `refresh_ports_list()` | None. | Re-enumerates available serial ports and refreshes the port selector. |
| `receive_data()` | None. | Starts the serial-reading thread when the port is in the recording/connected state. |
| `when_receive_data(data)` | `data`: received bytes from the serial reader. | Appends bytes to the current BIN data file and reloads the measurement data for display. |
| `on_serial_error(error)` | `error`: error message string. | Displays a serial communication error dialog. |
| `get_frequency()` | None. | Reads and returns `frequency` from `assets/settings.json`. |
| `set_frequency(frequency)` | `frequency`: sampling frequency to write to settings, in Hz. | Saves the frequency in `assets/settings.json` and updates the current window value. |
| `apply_filter()` | None. | Applies the chosen filter to the checked axes and/or magnitude using the current cutoff and sampling frequency; refreshes plots and, when enabled, reruns event searches. |
| `search_events()` | None. | Selects the chosen raw/filtered signal and runs interval detection with the current threshold or range settings. Updates the interval table and graph. |
| `search_impacts()` | None. | Selects the chosen raw/filtered signal and runs peak or sharp-change detection with the current height, prominence and distance. Updates the impact table and graph. |
| `update_graph()` | None. | Redraws original/filtered signals, detected-event markers/regions and cursor overlays. Recalculates the magnitude signal from X/Y/Z. |
| `update_intervals_table()` | None. | Rebuilds the interval-results table from `self.events`. |
| `update_impacts_table()` | None. | Rebuilds the impact-results table from `self.impacts`. |
| `focus_event(row, column)` | `row`: selected table row; `column`: clicked column index (provided by Qt). | Changes the graph time range to show the selected interval. |
| `focus_impact(row, column)` | `row`: selected table row; `column`: clicked column index (provided by Qt). | Changes the graph time range to show the selected detection. |
| `sync_graphs()` | None. | Enables/disables linking of graph X and Y ranges according to the synchronization checkboxes. |
| `separate_graphs()` | None. | Switches between the combined XYZ plot and separate X/Y/Z plots. |
| `clear_graph(graph_name)` | `graph_name`: key identifying a graph in `self.graphs` (for example `"X"`, `"Y"`, `"Z"`, `"M"` or `"XYZ"`, as configured by the application). | Clears a plot and restores its cursor items/visibility. |
| `get_y_text(graph_name, cursor_index)` | `graph_name`: selected graph key; `cursor_index`: `0` for first cursor or `1` for second. | Calculates/interpolates signal values at the cursor time and returns display text plus numeric values. |
| `cursor_x_changed(graph_name, x, cursor_id)` | `graph_name`: graph key; `x`: cursor time in seconds; `cursor_id`: `0` or `1`. | Updates cursor position, interpolated Y values and cursor readout. |
| `on_graph_clicked(event, graph_name)` | `event`: pyqtgraph mouse-click event; `graph_name`: graph key. | Places/moves the active cursor when cursor mode is enabled. |
| `cursor_moves(cursor, graph_name, cursor_id)` | `cursor`: moved `InfiniteLine`; `graph_name`: graph key; `cursor_id`: cursor number (`0` or `1`). | Handles a cursor movement and updates its displayed coordinates. |
| `sync_cursors(cursor, graph_name, cursor_id)` | `cursor`: moved cursor object; `graph_name`: source graph key; `cursor_id`: cursor number. | Copies the cursor's time position to corresponding cursors on other graphs when synchronization is enabled. |
| `show_cursors()` | None. | Shows or hides cursor lines according to the interface setting. |
| `change_cursor_x1()` / `change_cursor_x2()` | None. | Reads the first/second cursor time from its text field and applies it if numeric. |
| `show_cursor_info(graph_name, y1_text, y2_text)` | `graph_name`: graph key; `y1_text`, `y2_text`: formatted values for the two cursors. | Updates cursor coordinate/value labels and the delta readout. |
| `cursor_mode_toggled()` | None. | Updates cursor interaction mode when a cursor-mode option changes. |
| `change_cursor_info()` | None. | Refreshes the selected graph's cursor information. |
| `change_event_mode()` | None. | Shows the threshold field or lower/upper range fields according to the selected interval mode. |
| `show_event_detection()` | None. | Shows/hides the interval and impact detection panels and their graph overlays. |
| `event_graph_changed()` | None (Qt supplies the sender). | Changes the signal selected for detection and reruns interval/impact searches. |
| `show_filtered_data()` | None. | Shows/hides filter controls and filtered curves; refreshes detections if their panel is active. |
| `setup_tooltips()` | None. | Registers explanatory tooltip text for interface controls. |
| `add_tooltip(widget, text)` | `widget`: Qt widget receiving the tooltip; `text`: tooltip description. | Stores tooltip text and displays it when tooltips are enabled. |
| `set_tooltips_enabled()` | None. | Applies the current tooltip checkbox state to registered controls. |
| `clear_data()` | None. | Currently a placeholder; no data-clearing behavior is implemented in this method. |


### `SerialReader(QThread)`

Background thread responsible for opening the serial port and emitting received byte blocks.

#### `SerialReader(port, baudrate, bytesize=serial.EIGHTBITS, parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE)`

| Parameter | Meaning |
|---|---|
| `port` | Serial port name, such as `"COM3"` or the appropriate device path on Linux. |
| `baudrate` | Communication speed; must match the connected device. |
| `bytesize` | Number of data bits; defaults to `serial.EIGHTBITS`. |
| `parity` | Parity mode; defaults to `serial.PARITY_NONE`. |
| `stopbits` | Stop-bit configuration; defaults to `serial.STOPBITS_ONE`. |

#### `run()`
No parameters. Opens the configured serial port, emits `connected`, continuously reads available bytes and emits `data_received(bytes)`. On exit it closes the port and emits `disconnected`; serial errors are emitted through `error(str)`.

#### `SerialReader.disconnect_port()`
No parameters. Requests the reading loop to stop and waits for the thread to finish.

## Automated tests

Run from the directory containing `pytest.ini`:

```bash
python -m pytest
```

For verbose output:

```bash
python -m pytest -v
```

The tests cover interval/impact detection, filtering, binary sample encoding/decoding, acceleration magnitude calculation and JSON serialization. They test processing functions and data formats; they do not launch the full Qt interface or automate its file dialogs.

Keep the copies of `signal_processing.py` and `event_detection.py` in the test package synchronized with the modules used by the application when updating the code.

## Notes about the current implementation

- `load_file(file_path)` currently derives the BIN filename by removing the `.json` suffix and adding `.bin`; both files therefore need matching base names and must be in the same directory.
