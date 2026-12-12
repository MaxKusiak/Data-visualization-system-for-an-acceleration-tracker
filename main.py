import sys
import json
import numpy as np
import struct
import pyqtgraph as pg
import serial
from datetime import datetime
import os
from serial.tools import list_ports
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFileDialog, QMainWindow, QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QLineEdit, QCheckBox, QComboBox, QMessageBox, QScrollArea, QRadioButton, QTableWidget, QTableWidgetItem, QDoubleSpinBox
from PySide6.QtCore import Qt, QThread, Signal
from signal_processing import filter_axes, apply_filter
from event_detection import detect_threshold_events, detect_peaks, detect_impacts

def is_float(s):
    try:
        num = float(s.replace(",", "."))
        return not num != num
    except ValueError:
        return False

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.acceleretion_data = [np.array([]), 
                                  np.array([]), 
                                  np.array([])]
        self.module = np.array([])
        self.data_file_path = "data.json"
        with open(self.data_file_path, "w") as file:
            json.dump({"data_file": "data.bin"}, file)
        with open("data.bin", "wb") as file:
            file.write(b"")
        self.frequency = self.get_frequency()
        self.filtered_data = [
            None,
            None,
            None
        ]
        self.filtered_module = None
        self.events = []
        self.impacts = []
        self.tooltip_widgets = []
        self.tooltips_enabled = True

        self.setWindowTitle("Data visualization system for an acceleration tracker")
        self.resize(970, 770)
        with open("assets/style.css", "r") as f:
            self.setStyleSheet(f.read())

        # Main layout
        self.layout = QVBoxLayout()

        self.body_layout = QHBoxLayout()
        # self.body_layout.setAlignment(Qt.AlignLeft)
        self.layout.addLayout(self.body_layout)

        # Settings layout
        settings_scroll_area = QScrollArea()
        settings_scroll_area.setWidgetResizable(True)
        
        self.settings = QWidget()
        self.settings.setMinimumWidth(300)
        self.settings.setObjectName("settings")
        self.settings.setProperty("class", "infoBlock")
        self.settings_layout = QVBoxLayout(self.settings)
        self.settings_label = QLabel("Port settings")
        self.settings_label.setFont(QFont("Arial", 16, QFont.Bold))
        self.settings_layout.addWidget(self.settings_label)
        settings_scroll_area.setWidget(self.settings)
        
        self.is_recording = False
        
        self.ports_label = QLabel("Port")
        self.ports_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.ports_label.setContentsMargins(0, 0, 0, 0)
        self.ports_label.setFont(QFont("Arial", 12))
        self.settings_layout.addWidget(self.ports_label)
        self.ports = list_ports.comports()
        self.ports_list = QComboBox()
        if len(self.ports) != 0:
            for port in self.ports:
                self.ports_list.addItem(port.description, port.device)
        else:
            self.ports_list.addItem("Немає COM портів", None)
        # self.ports_list.currentIndexChanged.connect(self.port_changed)
        self.settings_layout.addWidget(self.ports_list)
        
        self.refresh_ports_but = QPushButton("Refresh ports list")
        self.refresh_ports_but.clicked.connect(self.refresh_ports_list)
        self.refresh_ports_but.setObjectName("refresh_but")
        self.settings_layout.addWidget(self.refresh_ports_but)
        
        self.rate_label = QLabel("Baud Rate")
        self.rate_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.rate_label.setContentsMargins(0, 5, 0, 0)
        self.rate_label.setFont(QFont("Arial", 12))
        self.settings_layout.addWidget(self.rate_label)
        self.rate_list = QComboBox()
        for rate in [9600, 19200, 38400, 57600, 115200]:
            self.rate_list.addItem(str(rate), rate)
        self.settings_layout.addWidget(self.rate_list)
        
        self.connect_port_but = QPushButton("Connect port")
        self.connect_port_but.clicked.connect(self.connect_port)
        self.connect_port_but.setObjectName("connect_but")
        self.settings_layout.addWidget(self.connect_port_but)
        
        self.disconnect_port_but = QPushButton("Disconnect port")
        self.disconnect_port_but.clicked.connect(self.disconnect_port)
        self.settings_layout.addWidget(self.disconnect_port_but)
        
        self.receive_data_but = QPushButton("Receive data")
        self.receive_data_but.clicked.connect(self.receive_data)
        self.settings_layout.addWidget(self.receive_data_but)
        self.receive_data_but.hide()
        
        self.connection_status = QLabel("Status: Disconnected!")
        self.connection_status.setContentsMargins(0, 0, 0, 0)
        self.connection_status.setFont(QFont("Arial", 12))
        self.settings_layout.addWidget(self.connection_status)
        
        self.filter = QWidget()
        self.filter_layout = QVBoxLayout(self.filter)
        
        self.filter_label = QLabel("Filter settings")
        self.filter_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.filter_layout.addWidget(self.filter_label)
        
        # Тип фільтра
        self.filter_type = QComboBox()
        self.filter_type.addItem("Low-pass", "lowpass")
        self.filter_type.addItem("High-pass", "highpass")
        self.filter_layout.addWidget(self.filter_type)

        # Частота зрізу
        self.cutoff_frequency = QDoubleSpinBox()
        self.cutoff_frequency.setRange(0.1, self.frequency / 2 - 0.1)
        self.cutoff_frequency.setValue(self.frequency / 2 - 0.1)
        self.cutoff_frequency.setSuffix(" Hz")
        self.filter_layout.addWidget(self.cutoff_frequency)
        # Вибір осей
        self.filtered_axis_layout = QHBoxLayout()
        self.filter_x = QCheckBox("X-axis")
        self.filter_y = QCheckBox("Y-axis")
        self.filter_z = QCheckBox("Z-axis")
        self.filter_module = QCheckBox("Module")
        self.filtered_axis_layout.addWidget(self.filter_x)
        self.filtered_axis_layout.addWidget(self.filter_y)
        self.filtered_axis_layout.addWidget(self.filter_z)
        self.filtered_axis_layout.addWidget(self.filter_module)
        self.filter_layout.addLayout(self.filtered_axis_layout)

        self.filter_x.setChecked(False)
        self.filter_y.setChecked(False)
        self.filter_z.setChecked(False)
        self.filter_module.setChecked(False)

        # Кнопка застосування
        self.apply_filter_button = QPushButton("Apply filter")
        self.apply_filter_button.clicked.connect(
            self.apply_filter
        )
        self.filter_layout.addWidget(self.apply_filter_button)

        self.filter_layout.addStretch()
        self.settings_layout.addWidget(self.filter)
        self.filter.hide()
        
        # Event detection
        self.events_widget = QWidget()
        self.events_layout = QVBoxLayout(self.events_widget)

        self.events_label = QLabel("Event detection")
        self.events_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.events_layout.addWidget(self.events_label)

        self.intervals_label = QLabel("Intervals detection")
        self.intervals_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.intervals_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.intervals_label.setContentsMargins(0, 0, 0, 0)
        self.events_layout.addWidget(self.intervals_label)
        
        self.event_graph = "M"
        self.event_graph_layout = QHBoxLayout()
        self.event_x = QRadioButton("X-axis")
        self.event_y = QRadioButton("Y-axis")
        self.event_z = QRadioButton("Z-axis")
        self.event_module = QRadioButton("Module")
        self.event_module.setChecked(True)
        self.event_x.toggled.connect(self.event_graph_changed)
        self.event_y.toggled.connect(self.event_graph_changed)
        self.event_z.toggled.connect(self.event_graph_changed)
        self.event_module.toggled.connect(self.event_graph_changed)
        self.event_graph_layout.addWidget(self.event_x)
        self.event_graph_layout.addWidget(self.event_y)
        self.event_graph_layout.addWidget(self.event_z)
        self.event_graph_layout.addWidget(self.event_module)
        self.events_layout.addLayout(self.event_graph_layout)

        # Режим пошуку
        self.event_mode = QComboBox()
        self.event_mode.addItem("Above threshold", "above")
        self.event_mode.addItem("Within range", "range")
        self.events_layout.addWidget(self.event_mode)

        # Порогове значення
        self.event_threshold = QDoubleSpinBox()
        self.event_threshold.setRange(-1e9, 1e9)
        self.event_threshold.setValue(2.0)
        self.event_threshold.setDecimals(3)
        self.event_threshold.setPrefix("Threshold: ")
        self.events_layout.addWidget(self.event_threshold)

        # Нижня та верхня межі
        self.event_lower = QDoubleSpinBox()
        self.event_lower.setRange(-1e9, 1e9)
        self.event_lower.setValue(1.0)
        self.event_lower.setDecimals(3)
        self.event_lower.setPrefix("Lower: ")
        self.events_layout.addWidget(self.event_lower)
        self.event_lower.hide()

        self.event_upper = QDoubleSpinBox()
        self.event_upper.setRange(-1e9, 1e9)
        self.event_upper.setValue(3.0)
        self.event_upper.setDecimals(3)
        self.event_upper.setPrefix("Upper: ")
        self.events_layout.addWidget(self.event_upper)
        self.event_upper.hide()

        # Кнопка пошуку
        self.find_events_button = QPushButton("Find the intervals")
        self.find_events_button.clicked.connect(self.search_events)
        self.events_layout.addWidget(self.find_events_button)

        # Таблиця подій
        self.events_table = QTableWidget(0, 5)
        self.events_table.setHorizontalHeaderLabels([
            "№", "Start", "End", "Duration", "Maximum"
        ])
        self.events_table.setFixedHeight(self.events_table.horizontalHeader().height() + 5 * self.events_table.verticalHeader().defaultSectionSize() + 2)
        self.events_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.events_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.events_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.events_table.cellClicked.connect(self.focus_event)
        self.events_layout.addWidget(self.events_table)
        self.settings_layout.addWidget(self.events_widget)
        self.events_widget.hide()

        # Оновлення видимості полів при зміні режиму
        self.event_mode.currentIndexChanged.connect(self.change_event_mode)

        # Impact / sharp-change detection (separate from interval detection)
        self.impacts_widget = QWidget()
        self.impacts_layout = QVBoxLayout(self.impacts_widget)

        self.impacts_label = QLabel("Impact detection")
        self.impacts_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.impacts_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.impacts_label.setContentsMargins(0, 0, 0, 0)
        self.impacts_layout.addWidget(self.impacts_label)

        self.impact_mode = QComboBox()
        self.impact_mode.addItem("Signal peaks", "peaks")
        self.impact_mode.addItem("Sharp changes", "changes")
        self.impacts_layout.addWidget(self.impact_mode)

        self.impact_height = QDoubleSpinBox()
        self.impact_height.setRange(0.0, 1e9)
        self.impact_height.setDecimals(3)
        self.impact_height.setValue(2.0)
        self.impact_height.setPrefix("Minimum peak strength: ")
        self.impacts_layout.addWidget(self.impact_height)

        self.impact_prominence = QDoubleSpinBox()
        self.impact_prominence.setRange(0.0, 1e9)
        self.impact_prominence.setDecimals(3)
        self.impact_prominence.setValue(1.0)
        self.impact_prominence.setPrefix("Minimum prominence: ")
        self.impacts_layout.addWidget(self.impact_prominence)

        self.impact_distance = QDoubleSpinBox()
        self.impact_distance.setRange(0.001, 60.0)
        self.impact_distance.setDecimals(3)
        self.impact_distance.setValue(0.05)
        self.impact_distance.setSuffix(" s minimum distance")
        self.impacts_layout.addWidget(self.impact_distance)

        self.find_impacts_button = QPushButton("Find impacts")
        self.find_impacts_button.clicked.connect(self.search_impacts)
        self.impacts_layout.addWidget(self.find_impacts_button)

        self.impacts_table = QTableWidget(0, 5)
        self.impacts_table.setHorizontalHeaderLabels([
            "№", "Time", "Signal value", "Peak strength", "Prominence"
        ])
        self.impacts_table.setFixedHeight(
            self.impacts_table.horizontalHeader().height()
            + 5 * self.impacts_table.verticalHeader().defaultSectionSize() + 2
        )
        self.impacts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.impacts_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.impacts_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.impacts_table.cellClicked.connect(self.focus_impact)
        self.impacts_layout.addWidget(self.impacts_table)

        self.settings_layout.addWidget(self.impacts_widget)
        self.impacts_widget.hide()

        self.settings_layout.addStretch()
        self.body_layout.addWidget(settings_scroll_area)

        graph_scroll_area = QScrollArea()
        graph_scroll_area.setWidgetResizable(True)
        
        self.graph_widget = QWidget()
        self.graph_widget.setObjectName("graph")
        self.graph_widget.setProperty("class", "infoBlock")
        self.graph_widget.setContentsMargins(13, 0, 13, 7)
        self.graph_layout = QVBoxLayout(self.graph_widget)
        self.graph_label = QLabel("Graph")
        self.graph_label.setFont(QFont("Arial", 16, QFont.Bold))
        self.graph_layout.addWidget(self.graph_label)
        graph_scroll_area.setWidget(self.graph_widget)
        self.body_layout.addWidget(graph_scroll_area)
        
        self.graph_container = QWidget()
        self.graph_container.setObjectName("graphContainer")
        self.graph_container.setContentsMargins(7, 7, 7, 7)
        self.graph_container_layout = QVBoxLayout(self.graph_container)
        self.graph = pg.PlotWidget()
        self.graph.setMinimumHeight(200)
        self.graph.setMaximumHeight(200)
        self.graph.setBackground("#ffffff")
        self.graph.setLabel("left", "a, m/s²")
        self.graph.setLabel("bottom", "t, s")
        # self.x = np.linspace(0, 10, 11)
        self.axis_label = QLabel("X-axis: <span style='color: red;'>red</span>, Y-axis: <span style='color: green;'>green</span>, Z-axis: <span style='color: blue;'>blue</span>")
        self.graph_container_layout.addWidget(self.axis_label)
        self.graph_container_layout.addWidget(self.graph)
        
        self.x_graph = pg.PlotWidget()
        self.x_graph.setMinimumHeight(200)
        self.x_graph.setMaximumHeight(200)
        self.x_graph.setBackground("#ffffff")
        self.x_graph.setLabel("left", "a_x, m/s²")
        self.x_graph.setLabel("bottom", "t, s")
        self.graph_container_layout.addWidget(self.x_graph)
        self.x_graph.hide()
        self.y_graph = pg.PlotWidget()
        self.y_graph.setMinimumHeight(200)
        self.y_graph.setMaximumHeight(200)
        self.y_graph.setBackground("#ffffff")
        self.y_graph.setLabel("left", "a_y, m/s²")
        self.y_graph.setLabel("bottom", "t, s")
        self.graph_container_layout.addWidget(self.y_graph)
        self.y_graph.hide()
        self.z_graph = pg.PlotWidget()
        self.z_graph.setMinimumHeight(200)
        self.z_graph.setMaximumHeight(200)
        self.z_graph.setBackground("#ffffff")
        self.z_graph.setLabel("left", "a_z, m/s²")
        self.z_graph.setLabel("bottom", "t, s")
        self.graph_container_layout.addWidget(self.z_graph)
        self.z_graph.hide()

        self.module_graph = pg.PlotWidget()
        self.module_graph.setMinimumHeight(200)
        self.module_graph.setMaximumHeight(200)
        self.module_graph.setBackground("#ffffff")
        self.module_graph.setLabel("left", "a, m/s²")
        self.module_graph.setLabel("bottom", "t, s")
        self.module_graph_label = QLabel("Module of acceleration vector")
        self.graph_container_layout.addWidget(self.module_graph_label)
        self.graph_container_layout.addWidget(self.module_graph)

        self.graphs = {"XYZ": self.graph, "X": self.x_graph, "Y": self.y_graph, "Z": self.z_graph, "M": self.module_graph}

        self.sync_layout = QHBoxLayout()
        self.sync_x_axis_checkbox = QCheckBox("Sync X-axis")
        self.sync_x_axis_checkbox.setChecked(False)
        self.sync_x_axis_checkbox.stateChanged.connect(self.sync_graphs)
        self.sync_layout.addWidget(self.sync_x_axis_checkbox)
        self.sync_y_axis_checkbox = QCheckBox("Sync Y-axis")
        self.sync_y_axis_checkbox.setChecked(False)
        self.sync_y_axis_checkbox.stateChanged.connect(self.sync_graphs)
        self.sync_layout.addWidget(self.sync_y_axis_checkbox)
        
        self.separate_graphs_checkbox = QCheckBox("Separate the projection graphs")
        self.separate_graphs_checkbox.setChecked(False)
        self.separate_graphs_checkbox.stateChanged.connect(self.separate_graphs)
        self.sync_layout.addWidget(self.separate_graphs_checkbox)
        
        self.show_cursors_checkbox = QCheckBox("Show cursors")
        self.show_cursors_checkbox.setChecked(False)
        self.show_cursors_checkbox.stateChanged.connect(self.show_cursors)
        self.sync_layout.addWidget(self.show_cursors_checkbox)
        
        self.sync_layout.addStretch()
        self.graph_container_layout.addLayout(self.sync_layout)
        
        self.sync_layout2 = QHBoxLayout()
        self.sync_cursors_checkbox = QCheckBox("Sync cursors")
        self.sync_cursors_checkbox.setChecked(False)
        self.sync_layout2.addWidget(self.sync_cursors_checkbox)
        
        self.show_filtered_data_checkbox = QCheckBox("Show filtered data")
        self.show_filtered_data_checkbox.setChecked(False)
        self.show_filtered_data_checkbox.stateChanged.connect(self.show_filtered_data)
        self.sync_layout2.addWidget(self.show_filtered_data_checkbox)
        
        self.show_event_detection_checkbox = QCheckBox("Show event detection")
        self.show_event_detection_checkbox.setChecked(False)
        self.show_event_detection_checkbox.stateChanged.connect(self.show_event_detection)
        self.sync_layout2.addWidget(self.show_event_detection_checkbox)
        
        self.tooltips_checkbox = QCheckBox("Show tooltips")
        self.tooltips_checkbox.setChecked(True)
        self.tooltips_checkbox.toggled.connect(self.set_tooltips_enabled)
        self.sync_layout2.addWidget(self.tooltips_checkbox)

        self.sync_layout2.addStretch()
        self.graph_container_layout.addLayout(self.sync_layout2)
        
        self.cursor_mode = 0
        self.cursor_mode_layout = QHBoxLayout()
        self.cursor_mode_label = QLabel("Choose cursor mode:")
        self.cursor_mode_label.setFont(QFont("Arial", 9))
        self.cursor_mode_label.setStyleSheet("padding: 0px; margin: 0px;")
        self.cursor_mode_layout.addWidget(self.cursor_mode_label)
        self.cursor_mode_none = QRadioButton("None")
        self.cursor_mode_1 = QRadioButton("First cursor")
        self.cursor_mode_2 = QRadioButton("Second cursor")
        self.cursor_mode_lr = QRadioButton("L-R click mode")
        self.cursor_mode_none.toggled.connect(self.cursor_mode_toggled)
        self.cursor_mode_1.toggled.connect(self.cursor_mode_toggled)
        self.cursor_mode_2.toggled.connect(self.cursor_mode_toggled)
        self.cursor_mode_lr.toggled.connect(self.cursor_mode_toggled)
        self.cursor_mode_none.setChecked(True)
        self.cursor_mode_layout.addWidget(self.cursor_mode_none)
        self.cursor_mode_layout.addWidget(self.cursor_mode_1)
        self.cursor_mode_layout.addWidget(self.cursor_mode_2)
        self.cursor_mode_layout.addWidget(self.cursor_mode_lr)
        self.cursor_mode_layout.addStretch()
        
        self.graph_container_layout.addLayout(self.sync_layout)
        self.graph_container_layout.addLayout(self.cursor_mode_layout)
        self.graph_container_layout.addStretch()
        self.graph_layout.addWidget(self.graph_container)

        self.choose_graph_label = QLabel("Select a graph to display cursor values")
        self.choose_graph_label.setFont(QFont("Arial", 9))
        self.choose_graph_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.choose_graph_label.setContentsMargins(0, 5, 0, 0)
        self.choose_graph = QComboBox()
        for text, graph_name in [("Graph of all projections", "XYZ"), ("X axis graph", "X"), ("Y axis graph", "Y"), ("Z axis graph", "Z"), ("Module graph", "M")]:
            self.choose_graph.addItem(text, graph_name)
        self.choose_graph.currentIndexChanged.connect(self.change_cursor_info)
        self.graph_layout.addWidget(self.choose_graph_label)
        self.graph_layout.addWidget(self.choose_graph)
        self.choose_graph_label.hide()
        self.choose_graph.hide()
        
        self.cursor_data_layout = QHBoxLayout()
        
        self.x1 = QLineEdit("0")
        self.x1.returnPressed.connect(self.change_cursor_x1)
        self.x1_label = QLabel(f"X1: ")
        self.x1_label.setFont(QFont("Arial", 9))
        self.x1_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.y1 = QLabel(f"Y1: ")
        self.y1.setFont(QFont("Arial", 9))
        self.y1.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.cursor_data_layout.addWidget(self.x1_label)
        self.cursor_data_layout.addWidget(self.x1)
        self.cursor_data_layout.addWidget(self.y1)
        self.x1.hide()
        self.x1_label.hide()
        self.y1.hide()

        self.x2 = QLineEdit("0")
        self.x2.returnPressed.connect(self.change_cursor_x2)
        self.x2_label = QLabel(f"X2: ")
        self.x2_label.setFont(QFont("Arial", 9))
        self.x2_label.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.y2 = QLabel(f"Y2: ")
        self.y2.setFont(QFont("Arial", 9))
        self.y2.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.cursor_data_layout.addWidget(self.x2_label)
        self.cursor_data_layout.addWidget(self.x2)
        self.cursor_data_layout.addWidget(self.y2)
        self.x2.hide()
        self.x2_label.hide()
        self.y2.hide()
        
        self.delta = QLabel("")
        self.delta.setFont(QFont("Arial", 9))
        self.delta.setStyleSheet("padding: 0px; margin: 0px; padding-left: 5px;")
        self.graph_layout.addWidget(self.delta)
        self.delta.hide()
        
        self.cursor_data_layout.addStretch()
        self.graph_layout.addLayout(self.cursor_data_layout)
        
        self.graph_layout.addStretch()

        file_menu = self.menuBar().addMenu("File")
        open_file = file_menu.addAction("Open")
        save_file = file_menu.addAction("Save")
        open_file.triggered.connect(self.open_file)
        save_file.triggered.connect(self.save_file)

        self.curves = {
            "XYZ": None,
            "X": None,
            "Y": None,
            "Z": None,
            "M": None,
            "fXYZ": None, 
            "fX": None,
            "fY": None,
            "fZ": None,
            "fM": None
        }
        self.cursors = {}
        self.cursor_positions = {
            name: [None, None, None, None]
            for name in self.graphs
        }
        for name, graph in self.graphs.items():
            cursor1 = pg.InfiniteLine(
                angle=90,
                movable=True,
                pen=pg.mkPen("b", width=2)
            )
            cursor2 = pg.InfiniteLine(
                angle=90,
                movable=True,
                pen=pg.mkPen("r", width=2)
            )
            graph.addItem(cursor1)
            graph.addItem(cursor2)
            cursor1.setVisible(False)
            cursor2.setVisible(False)
            cursor1.sigPositionChanged.connect(lambda line=cursor1, n=name: self.cursor_moves(line, n, 0))
            cursor2.sigPositionChanged.connect(lambda line=cursor2, n=name: self.cursor_moves(line, n, 1))
            self.cursors[name] = [cursor1, cursor2]
        for name, cursors in self.cursors.items():
            for i, cursor in enumerate(cursors):
                cursor.sigPositionChanged.connect(lambda line=cursor, n=name, idx=i: self.sync_cursors(line, n, idx))
        for name, graph in self.graphs.items():
            graph.scene().sigMouseClicked.connect(lambda event, n=name: self.on_graph_clicked(event, n))

        self.centralWidget = QWidget()
        self.centralWidget.setObjectName("centralWidget")
        self.centralWidget.setLayout(self.layout)
        self.setCentralWidget(self.centralWidget)
        
        self.setup_tooltips()

    def open_file(self):
        try:
            file_path, _ = QFileDialog.getOpenFileName(self, "Open File", "", "All Files (*.json);;Text Files (*.json)")
            self.load_file(file_path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to open the file:\n{e}")
        
    def load_file(self, file_path):
        if file_path:
            self.acceleretion_data = [np.array([]), 
                                      np.array([]), 
                                      np.array([])]
            self.data_file_path = file_path
            
            with open(f"{file_path[:-5]}.bin", 'rb') as file:
                data = file.read()
            measurements = list(struct.iter_unpack("<fff", data))
            for measurement in measurements:
                self.acceleretion_data[0] = np.append(self.acceleretion_data[0], measurement[0])
                self.acceleretion_data[1] = np.append(self.acceleretion_data[1], measurement[1])
                self.acceleretion_data[2] = np.append(self.acceleretion_data[2], measurement[2])
            
            if len(measurements) > 0:
                # self.x2_limit.setText(str(len(self.acceleretion_data[0]) - 1))
                # self.x = np.linspace(0, len(self.acceleretion_data[0]) - 1, len(self.acceleretion_data[0]))
                self.x = (np.arange(len(self.acceleretion_data[0])) / self.frequency)
            
            with open(file_path, "r") as json_file:
                data = json.load(json_file)
            self.frequency = data.get("frequency", self.frequency)
            self.filter_x.setChecked(data.get("filtered_axes", [False, False, False, False])[0])
            self.filter_y.setChecked(data.get("filtered_axes", [False, False, False, False])[1])
            self.filter_z.setChecked(data.get("filtered_axes", [False, False, False, False])[2])
            self.filter_module.setChecked(data.get("filtered_axes", [False, False, False, False])[3])
            self.filtered_axes = data.get("filtered_axes", {"x": False, "y": False, "z": False, "module": False})
            self.filter_type.setCurrentIndex(self.filter_type.findData(data.get("filter_type", "lowpass")))
            self.cutoff_frequency.setValue(data.get("cutoff_frequency", self.frequency / 2 - 0.1))
            self.sync_cursors_checkbox.setChecked(data.get("sync_cursors", False))
            self.show_filtered_data_checkbox.setChecked(data.get("show_filtered_data", False))
            self.show_event_detection_checkbox.setChecked(data.get("show_event_detection", False))
            self.tooltips_enabled = data.get("tooltips_enabled", True)
            self.tooltips_checkbox.setChecked(self.tooltips_enabled)
            self.cursor_mode = data.get("cursor_mode", 0)
            self.choose_graph.setCurrentIndex(self.choose_graph.findData(data.get("selected_graph", "M")))
            self.sync_x_axis_checkbox.setChecked(data.get("sync_x_axis", False))
            self.sync_y_axis_checkbox.setChecked(data.get("sync_y_axis", False))
            self.separate_graphs_checkbox.setChecked(data.get("separate_graphs", False))
            self.event_graph = data.get("event_graph", "M")
            self.event_mode.setCurrentIndex(self.event_mode.findData(data.get("event_mode", "above")))
            self.event_threshold.setValue(data.get("event_threshold", 2.0))
            self.event_lower.setValue(data.get("event_lower", 1.0))
            self.event_upper.setValue(data.get("event_upper", 3.0))
            self.impact_mode.setCurrentIndex(self.impact_mode.findData(data.get("impact_mode", "peaks")))
            self.impact_height.setValue(data.get("impact_height", 2.0))
            self.impact_prominence.setValue(data.get("impact_prominence", 1.0))
            self.impact_distance.setValue(data.get("impact_distance", 0.05))
            self.cursor_positions = data.get("cursor_positions", {name: [None, None, None, None] for name in self.graphs})
            self.show_cursors_checkbox.setChecked(data.get("show_cursors", False))
            self.filtered_data = data.get("filtered_data", [None, None, None])
            self.filtered_module = data.get("filtered_module", None)
            self.events = data.get("events", [])
            self.impacts = data.get("impacts", [])
            self.update_intervals_table()
            self.update_impacts_table()
                
            self.update_graph()
        
    def save_file(self):
        now = datetime.now()
        file_name = f"Accelerometer_{now.strftime('%Y%m%d_%H%M%S')}"
        file_path, _ = QFileDialog.getSaveFileName(self, "Save File", f"{file_name}.json", "All Files (*.json);;Text Files (*.json)", options=QFileDialog.Option.DontConfirmOverwrite)
        
        if file_path:
            try:
                if os.path.exists(f"{file_path}"):
                    QMessageBox.critical(self, "Warning", f"File {file_name}.json already exists. Please choose a different name or location.")
                else:
                    with open(f"{file_path[:-5]}.bin", "wb") as file, open(f"{self.data_file_path[:-5]}.bin", "rb") as data:
                        file.write(data.read())
                    with open(file_path, "w") as json_file:
                        json.dump({
                            "data_file": os.path.basename(file_path) + ".bin",
                            "frequency": self.frequency,
                            "filtered_axes": [
                                self.filter_x.isChecked(),
                                self.filter_y.isChecked(),
                                self.filter_z.isChecked(),
                                self.filter_module.isChecked()
                            ],
                            "filtered_data": [
                                self.filtered_data[0].tolist() if self.filtered_data[0] is not None else None,
                                self.filtered_data[1].tolist() if self.filtered_data[1] is not None else None,
                                self.filtered_data[2].tolist() if self.filtered_data[2] is not None else None
                            ],
                            "filtered_module": self.filtered_module.tolist() if self.filtered_module is not None else None,
                            "filter_type": self.filter_type.currentData(),
                            "cutoff_frequency": self.cutoff_frequency.value(),
                            "events": [
                                {
                                    "start_time": event["start_time"],
                                    "end_time": event["end_time"],
                                    "peak_time": event["peak_time"],
                                    "peak_value": event["peak_value"],
                                    "duration": event["duration"],
                                }
                                for event in self.events
                            ],
                            "impacts": [
                                {
                                    "time": impact["time"],
                                    "peak_value": impact["peak_value"],
                                    "peak_strength": impact["peak_strength"],
                                    "prominence": impact["prominence"],
                                    "index": impact["index"]
                                }
                                for impact in self.impacts
                            ],
                            "cursor_positions": self.cursor_positions,
                            "sync_cursors": self.sync_cursors_checkbox.isChecked(),
                            "show_filtered_data": self.show_filtered_data_checkbox.isChecked(),
                            "show_event_detection": self.show_event_detection_checkbox.isChecked(),
                            "tooltips_enabled": self.tooltips_enabled,
                            "cursor_mode": self.cursor_mode,
                            "selected_graph": self.choose_graph.currentData(),
                            "sync_x_axis": self.sync_x_axis_checkbox.isChecked(),
                            "sync_y_axis": self.sync_y_axis_checkbox.isChecked(),
                            "separate_graphs": self.separate_graphs_checkbox.isChecked(),
                            "show_cursors": self.show_cursors_checkbox.isChecked(),
                            "event_graph": self.event_graph,
                            "event_mode": self.event_mode.currentData(),
                            "event_threshold": self.event_threshold.value(),
                            "event_lower": self.event_lower.value(),
                            "event_upper": self.event_upper.value(),
                            "impact_mode": self.impact_mode.currentData(),
                            "impact_height": self.impact_height.value(),
                            "impact_prominence": self.impact_prominence.value(),
                            "impact_distance": self.impact_distance.value()
                        }, json_file, indent=4)
                    QMessageBox.information(self, "Success", "File saved successfully!")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save the file:\n{e}")

    def connect_port(self):
        if not self.is_recording:
            self.serial_reader = SerialReader(port = self.ports_list.currentData(), baudrate=self.rate_list.currentData())
        
            self.serial_reader.connected.connect(self.on_connected)
            self.serial_reader.disconnected.connect(self.on_disconnected)
            self.serial_reader.data_received.connect(self.when_receive_data)
            self.serial_reader.error.connect(self.on_serial_error)
            # self.serial_reader.start()
            self.connection_status.setText("Status: Connected!")
            self.is_recording = True
            self.receive_data_but.show()

    def disconnect_port(self):
        if self.is_recording:
            self.serial_reader.disconnect_port()
            self.connection_status.setText("Status: Disconnected!")
            self.is_recording = False
            self.receive_data_but.hide()

    def on_connected(self):        
        self.binary_file = open(self.data_file_path[:-5] + ".bin", "wb")

    def on_disconnected(self):
        if hasattr(self, "binary_file"):
            if not self.binary_file.closed:
                self.binary_file.close()

    def when_receive_data(self, data):
        # print("Received:", data)

        self.binary_file.write(data)
        self.binary_file.flush()
        self.load_file(self.data_file_path)

    def receive_data(self):
        if self.is_recording:
            print("Receiving data")
            self.serial_reader.start()

    def on_serial_error(self, error):
        QMessageBox.critical(self, "Serial error", error)
    
    def refresh_ports_list(self):
        self.ports = list_ports.comports()
        self.ports_list.clear()
        if len(self.ports) != 0:
            for port in self.ports:
                self.ports_list.addItem(port.description, port.device)
        else:
            self.ports_list.addItem("Немає COM портів", None)

    def clear_graph(self, graph_name):
        graph = self.graphs[graph_name]
        graph.clear()
        for i, cursor in enumerate(self.cursors[graph_name]):
            graph.addItem(cursor)
            if self.show_cursors_checkbox.isChecked() and self.cursor_positions[graph_name][i] is not None:
                cursor.setVisible(True)
            else:
                cursor.setVisible(False)
        # self.cursor_positions[graph_name] = [None, None, None, None]

    def update_graph(self):
        for name in self.graphs:
            self.clear_graph(name)
        
        if len(self.acceleretion_data[0]) > 0 and len(self.acceleretion_data[1]) > 0 and len(self.acceleretion_data[2]) > 0:
            # self.graph.plot(self.x[:len(self.acceleretion_data[0])], self.acceleretion_data[0], pen=pg.mkPen(color="red", width=3), name="X-axis")
            # self.graph.plot(self.x[:len(self.acceleretion_data[1])], self.acceleretion_data[1], pen=pg.mkPen(color="green", width=3), name="Y-axis")
            # self.graph.plot(self.x[:len(self.acceleretion_data[2])], self.acceleretion_data[2], pen=pg.mkPen(color="blue", width=3), name="Z-axis")
            
            curve_x = self.x_graph.plot(self.x[:len(self.acceleretion_data[0])], self.acceleretion_data[0], pen=pg.mkPen(color="red" if not self.show_filtered_data_checkbox.isChecked() else "red" if not self.filter_x.isChecked() else"gray", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_x.isChecked() else 1), name="X-axis")
            curve_y = self.y_graph.plot(self.x[:len(self.acceleretion_data[1])], self.acceleretion_data[1], pen=pg.mkPen(color="green" if not self.show_filtered_data_checkbox.isChecked() else "green" if not self.filter_y.isChecked() else"gray", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_y.isChecked() else 1), name="Y-axis")
            curve_z = self.z_graph.plot(self.x[:len(self.acceleretion_data[2])], self.acceleretion_data[2], pen=pg.mkPen(color="blue" if not self.show_filtered_data_checkbox.isChecked() else "blue" if not self.filter_z.isChecked() else"gray", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_z.isChecked() else 1), name="Z-axis")
            
            self.graph.plot(curve_x.getData()[0], curve_x.getData()[1], pen=pg.mkPen(color="red", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_x.isChecked() else 1), name="X-axis")
            self.graph.plot(curve_y.getData()[0], curve_y.getData()[1], pen=pg.mkPen(color="green", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_y.isChecked() else 1), name="Y-axis")
            self.graph.plot(curve_z.getData()[0], curve_z.getData()[1], pen=pg.mkPen(color="blue", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_z.isChecked() else 1), name="Z-axis")
            
            self.module = np.sqrt(self.acceleretion_data[0]**2 + self.acceleretion_data[1]**2 + self.acceleretion_data[2]**2)
            curve_m = self.module_graph.plot(self.x[:len(self.module)], self.module, pen=pg.mkPen(color="#00a67a" if not self.show_filtered_data_checkbox.isChecked() else "#00a67a" if not self.filter_module.isChecked() else "gray", width=3 if not self.show_filtered_data_checkbox.isChecked() else 3 if not self.filter_module.isChecked() else 1), name="Module")
            
            self.graph.setXRange(0, self.x[-1])
            self.graph.setYRange(min(min(self.acceleretion_data[0]), min(self.acceleretion_data[1]), min(self.acceleretion_data[2])), max(max(self.acceleretion_data[0]), max(self.acceleretion_data[1]), max(self.acceleretion_data[2])))
            self.module_graph.setXRange(0, self.x[-1])
            self.module_graph.setYRange(min(self.module), max(self.module))
            
            f_curves = [curve_x, curve_y, curve_z, curve_m]
            if self.show_filtered_data_checkbox.isChecked():
                colors = ["red", "green", "blue"]
                for i, graph in enumerate([self.x_graph, self.y_graph, self.z_graph]):
                    filtered = self.filtered_data[i]

                    if filtered is not None:
                        f_curves[i] = graph.plot(
                            self.x[:len(filtered)],
                            filtered,
                            pen=pg.mkPen(
                                color=colors[i],
                                width=2
                            ),
                            name="Filtered"
                        )
                        
                for i in range(3):
                    filtered = self.filtered_data[i]

                    if filtered is not None:
                        self.graph.plot(
                            self.x[:len(filtered)],
                            filtered,
                            pen=pg.mkPen(
                                color=colors[i],
                                width=2,
                                style=Qt.PenStyle.DashLine
                            ),
                            name=f"Filtered {colors[i]}"
                        )
                        
                if self.filtered_module is not None:
                    f_curves[3] = self.module_graph.plot(
                        self.x[:len(self.filtered_module)],
                        self.filtered_module,
                        pen=pg.mkPen("#00a67a", width=2),
                        name="Filtered module"
                    )
                                
            if self.show_event_detection_checkbox.isChecked():
                for event in self.events:
                    start = event["start_time"]
                    end = event["end_time"]

                    if end > start:
                        region = pg.LinearRegionItem(
                            values=(start, end),
                            movable=False,
                            brush=pg.mkBrush(255, 165, 0, 45),
                            pen=pg.mkPen(255, 165, 0, 150)
                        )

                        self.graphs[self.event_graph].addItem(region)

                    else:
                        # Якщо подія складається лише з одного виміру
                        marker = pg.InfiniteLine(
                            pos=start,
                            angle=90,
                            movable=False,
                            pen=pg.mkPen(255, 165, 0, width=2)
                        )

                        self.graphs[self.event_graph].addItem(marker)

                target_graph = self.graphs[self.event_graph]
                for impact in self.impacts:
                    marker = pg.InfiniteLine(
                        pos=impact["time"],
                        angle=90,
                        movable=False,
                        pen=pg.mkPen(150, 70, 210, width=2)
                    )
                    target_graph.addItem(marker)

                    point = pg.ScatterPlotItem(
                        x=[impact["time"]],
                        y=[impact["peak_value"]],
                        size=9,
                        symbol="o",
                        pen=pg.mkPen(150, 70, 210, width=1),
                        brush=pg.mkBrush(190, 140, 240, 220)
                    )
                    target_graph.addItem(point)
                                
            self.curves = {
                "XYZ": [curve_x, curve_y, curve_z],
                "X": [curve_x],
                "Y": [curve_y],
                "Z": [curve_z],
                "M": [curve_m],
                "fXYZ": f_curves[:3] if any(f_curves[:3]) else None,
                "fX": [f_curves[0]] if f_curves[0] is not None else None,
                "fY": [f_curves[1]] if f_curves[1] is not None else None,
                "fZ": [f_curves[2]] if f_curves[2] is not None else None,
                "fM": [f_curves[3]] if f_curves[3] is not None else None
            }
    
    def change_cursor_x1(self):
        if is_float(self.x1.text()):
            self.cursor_x_changed(self.choose_graph.currentData(), float(self.x1.text().replace(",", ".")), 0)
    def change_cursor_x2(self):
            if is_float(self.x2.text()):
                self.cursor_x_changed(self.choose_graph.currentData(), float(self.x2.text().replace(",", ".")), 1)

    def sync_graphs(self):
        self.module_graph.getViewBox().setXLink(self.graph.getViewBox() if self.sync_x_axis_checkbox.isChecked() else None)
        self.module_graph.getViewBox().setYLink(self.graph.getViewBox() if self.sync_y_axis_checkbox.isChecked() else None)
        self.x_graph.getViewBox().setXLink(self.graph.getViewBox() if self.sync_x_axis_checkbox.isChecked() else None)
        self.x_graph.getViewBox().setYLink(self.graph.getViewBox() if self.sync_y_axis_checkbox.isChecked() else None)
        self.y_graph.getViewBox().setXLink(self.graph.getViewBox() if self.sync_x_axis_checkbox.isChecked() else None)
        self.y_graph.getViewBox().setYLink(self.graph.getViewBox() if self.sync_y_axis_checkbox.isChecked() else None)
        self.z_graph.getViewBox().setXLink(self.graph.getViewBox() if self.sync_x_axis_checkbox.isChecked() else None)
        self.z_graph.getViewBox().setYLink(self.graph.getViewBox() if self.sync_y_axis_checkbox.isChecked() else None)

    def separate_graphs(self):
        if self.separate_graphs_checkbox.isChecked():
            self.graph.hide()
            self.x_graph.show()
            self.y_graph.show()
            self.z_graph.show()
        else:
            self.graph.show()
            self.x_graph.hide()
            self.y_graph.hide()
            self.z_graph.hide()

    def get_y_text(self, graph_name, cursor_index):
        s = ""
        y_m = []
        if (self.curves[graph_name if not self.show_filtered_data_checkbox.isChecked() else "f" + graph_name] != None) and (self.cursor_positions[graph_name][cursor_index] != None):
            if graph_name == "XYZ":
                m = []
                for curve in self.curves[graph_name if not self.show_filtered_data_checkbox.isChecked() else "f" + graph_name]:
                    x_data, y_data = curve.getData()
                    if x_data is None or len(x_data) == 0:
                        continue
                    
                    y = np.interp(self.cursor_positions[graph_name][cursor_index], x_data, y_data)
                    y_m.append(y)
                    m.append(round(y, 5))
                s = f"Y{cursor_index + 1}: X-axis: {m[0]}\nY-axis: {m[1]}\nZ-axis: {m[2]}"
            else:
                x_data, y_data = self.curves[graph_name if not self.show_filtered_data_checkbox.isChecked() else "f" + graph_name][0].getData()
                if not (x_data is None or len(x_data) == 0):   
                    y = np.interp(self.cursor_positions[graph_name][cursor_index], x_data, y_data)
                    y_m.append(y)
                    s = f"Y{cursor_index + 1}: {round(y, 5)}"
        return s, y_m

    def show_cursor_info(self, graph_name, y1_text, y2_text):
        x1 = self.cursor_positions[graph_name][0]
        y1 = self.cursor_positions[graph_name][2]
        x2 = self.cursor_positions[graph_name][1]
        y2 = self.cursor_positions[graph_name][3]

        index = self.choose_graph.findData(graph_name)
        if index != -1:
            self.choose_graph.setCurrentIndex(index)
        if x1 != None:
            self.x1.show()
            self.x1_label.show()
            self.x1.setText(str(round(x1, 5)))
            self.y1.setText(y1_text)
            self.y1.show()
        else:
            self.x1.hide()
            self.x1_label.hide()
            self.y1.hide()
        if x2 != None:
            self.x2.show()
            self.x2_label.show()
            self.x2.setText(str(round(x2, 5)))
            self.y2.setText(y2_text)
            self.y2.show()
        else:
            self.x2.hide()
            self.x2_label.hide()
            self.y2.hide()
        if x1 != None and x2 != None:
            s = f"Delta X: {abs(round(x1 - x2, 5))} | Delta Y: "
            if len(y1) == 1:
                s += f"{round(abs(y1[0] - y2[0]), 5)}"
            else:
                s += f"x-axis {round(abs(y1[0] - y2[0]), 5)}, y-axis {round(abs(y1[1] - y2[1]), 5)}, z-axis {round(abs(y1[2] - y2[2]), 5)}"
            self.delta.setText(s)
            self.delta.show()
        else:
            self.delta.hide()
                
    def cursor_x_changed(self, graph_name, x, cursor_id):
        self.cursor_positions[graph_name][cursor_id] = x
        y = self.get_y_text(graph_name, cursor_id)[1]
        self.cursor_positions[graph_name][cursor_id + 2] = y
        
        self.cursors[graph_name][cursor_id].setPos(x)
        self.cursors[graph_name][cursor_id].setVisible(True)
        
        self.show_cursor_info(graph_name, self.get_y_text(graph_name, 0)[0], self.get_y_text(graph_name, 1)[0])
    
    def on_graph_clicked(self, event, graph_name):
        if self.cursor_mode != 0 and self.show_cursors_checkbox.isChecked():
            if self.cursor_mode != 3:
                if event.button() != Qt.MouseButton.LeftButton:
                    return
            elif event.button() != Qt.MouseButton.LeftButton and event.button() != Qt.MouseButton.RightButton:
                return

            graph = self.graphs[graph_name]
            view_box = graph.getViewBox()

            mouse_pos = event.scenePos()

            if not view_box.sceneBoundingRect().contains(mouse_pos):
                return

            x = view_box.mapSceneToView(mouse_pos).x()
            
            cursor_id = 0
            if self.cursor_mode != 3:
                cursor_id = self.cursor_mode - 1
            else:
                cursor_id = 0 if event.button() == Qt.MouseButton.LeftButton else 1
            
            self.cursor_x_changed(graph_name, x, cursor_id)
        
    def cursor_mode_toggled(self):
        btn = self.sender()
        if btn.isChecked():
            self.cursor_mode = 0 if btn.text() == "None" else 1 if btn.text() == "First cursor" else 2 if btn.text() == "Second cursor" else 3
            if self.cursor_mode == 3:
                for graph in self.graphs.values():
                    graph.getPlotItem().setMenuEnabled(False)
            else:
                for graph in self.graphs.values():
                    graph.getPlotItem().setMenuEnabled(True)

    def show_cursors(self):
        if self.show_cursors_checkbox.isChecked():
            for name, positions in self.cursor_positions.items():
                if positions[0] != None:
                    self.cursors[name][0].setVisible(True)
                if positions[1] != None:
                    self.cursors[name][1].setVisible(True)
            self.choose_graph_label.show()
            self.choose_graph.show()
            self.show_cursor_info(self.choose_graph.currentData(), self.get_y_text(self.choose_graph.currentData(), 0)[0], self.get_y_text(self.choose_graph.currentData(), 1)[0])
        else:
            for name, cursors in self.cursors.items():
                for i in cursors:
                    i.setVisible(False)
            self.choose_graph_label.hide()
            self.choose_graph.hide()
            self.x1.hide()
            self.x1_label.hide()
            self.y1.hide()
            self.x2.hide()
            self.x2_label.hide()
            self.y2.hide()
            self.delta.hide()

    def change_cursor_info(self):
        self.show_cursor_info(self.choose_graph.currentData(), self.get_y_text(self.choose_graph.currentData(), 0)[0], self.get_y_text(self.choose_graph.currentData(), 1)[0])

    def cursor_moves(self, cursor, graph_name, cursor_id):
        self.cursor_x_changed(graph_name, cursor.value(), cursor_id)
    
    def sync_cursors(self, cursor, graph_name, cursor_id):
        if not self.sync_cursors_checkbox.isChecked():
            return
        x = cursor.value()
        
        for name, cursors in self.cursors.items():
            if name == graph_name:
                continue
            cursors[cursor_id].setValue(x)
    
    def get_frequency(self):
        with open("assets/settings.json", "r") as f:
            data = json.load(f)
        return data["frequency"]
    
    def set_frequency(self, frequency):
        with open("assets/settings.json", "w") as f:
            json.dump({"frequency":frequency}, f, ensure_ascii=False, indent=4)
        self.frequency = frequency
    
    def clear_data(self):
        pass
    
    def apply_filter(self):
        def reload_cursors():
            for name, positions in self.cursor_positions.items():
                if positions[0] is not None:
                    self.cursor_x_changed(name, positions[0], 0)
                if positions[1] is not None:
                    self.cursor_x_changed(name, positions[1], 1)
        # Перевірка наявності даних
        if len(self.acceleretion_data[0]) == 0:
            QMessageBox.warning(
                self,
                "Filter error",
                "No data loaded!"
            )
            return

        axes = [
            self.filter_x.isChecked(),
            self.filter_y.isChecked(),
            self.filter_z.isChecked()
        ]

        if not any(axes) and not self.filter_module.isChecked():
            self.filtered_data = [None, None, None]
            self.filtered_module = None
            self.update_graph()
            reload_cursors()
            return
        try:
            if any(axes):
                self.filtered_data = filter_axes(
                    self.acceleretion_data,
                    axes,
                    self.filter_type.currentData(),
                    self.cutoff_frequency.value(),
                    self.frequency,
                    order=4
                )

            if self.filter_module.isChecked():
                self.filtered_module = apply_filter(
                    self.module,
                    self.filter_type.currentData(),
                    self.cutoff_frequency.value(),
                    self.frequency,
                    order=4
                )
            
            if self.show_event_detection_checkbox.isChecked():
                self.search_events()
                self.search_impacts()
            self.update_graph()
            reload_cursors()

        except (ValueError, TypeError) as e:
            QMessageBox.warning(
                self,
                "Filter error",
                str(e)
            )
    
    def show_filtered_data(self):
        if self.show_filtered_data_checkbox.isChecked():
            self.filter.show()
            self.update_graph()
        else:
            self.filter.hide()
            self.update_graph()
        if self.show_event_detection_checkbox.isChecked():
            self.search_events()
            self.search_impacts()
    
    def update_intervals_table(self):
        self.events_table.setRowCount(0)

        for i, event in enumerate(self.events):
            row = self.events_table.rowCount()
            self.events_table.insertRow(row)

            values = [
                str(i + 1),
                f"{event['start_time']:.3f} s",
                f"{event['end_time']:.3f} s",
                f"{event['duration']:.3f} s",
                f"{event['peak_value']:.3f}"
            ]

            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.events_table.setItem(row, col, item)

        self.events_table.resizeColumnsToContents()
    
    def search_events(self):
        if len(self.acceleretion_data[0]) == 0:
            QMessageBox.warning(self, "Event detection", "No data loaded!")
            return

        # Беремо відфільтровані дані, якщо вони є,
        # інакше використовуємо початкові
        axes = [
            self.filtered_data[i]
            if (self.filtered_data[i] is not None) and self.show_filtered_data_checkbox.isChecked()
            else self.acceleretion_data[i]
            for i in range(3)
        ]

        # Обчислюємо модуль прискорення
        if (self.filtered_module is not None) and self.show_filtered_data_checkbox.isChecked():
            module = self.filtered_module
        else:
            module = self.module
            
        data = []
        if self.event_graph == "X":
            data = axes[0]
        elif self.event_graph == "Y":
            data = axes[1]
        elif self.event_graph == "Z":
            data = axes[2]
        elif self.event_graph == "M":
            data = module

        mode = self.event_mode.currentData()

        try:
            if mode == "above":
                self.events = detect_threshold_events(
                    data,
                    self.x,
                    mode="above",
                    threshold=self.event_threshold.value()
                )

            elif mode == "range":
                self.events = detect_threshold_events(
                    data,
                    self.x,
                    mode="range",
                    lower=self.event_lower.value(),
                    upper=self.event_upper.value()
                )

            self.update_intervals_table()
            self.update_graph()

        except (ValueError, TypeError) as e:
            QMessageBox.warning(self, "Event detection error", str(e))
                
    def change_event_mode(self):
        mode = self.event_mode.currentData()
        self.event_threshold.setVisible(mode == "above")

        self.event_lower.setVisible(mode == "range")
        self.event_upper.setVisible(mode == "range")
    
    def show_event_detection(self):
        if self.show_event_detection_checkbox.isChecked():
            self.events_widget.show()
            self.impacts_widget.show()
            self.update_graph()
        else:
            self.events_widget.hide()
            self.impacts_widget.hide()
            self.update_graph()
    
    def update_impacts_table(self):
        self.impacts_table.setRowCount(0)

        for i, impact in enumerate(self.impacts):
            row = self.impacts_table.rowCount()
            self.impacts_table.insertRow(row)

            values = [
                str(i + 1),
                f"{impact['time']:.4f} s",
                f"{impact['peak_value']:.4f}",
                f"{impact['peak_strength']:.4f}",
                f"{impact['prominence']:.4f}"
            ]

            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.impacts_table.setItem(row, col, item)

        self.impacts_table.resizeColumnsToContents()

    def search_impacts(self):
        if len(self.acceleretion_data[0]) == 0:
            QMessageBox.warning(self, "Impact detection", "No data loaded!")
            return

        axes = [
            self.filtered_data[i]
            if self.filtered_data[i] is not None and self.show_filtered_data_checkbox.isChecked()
            else self.acceleretion_data[i]
            for i in range(3)
        ]

        if self.filtered_module is not None and self.show_filtered_data_checkbox.isChecked():
            module = self.filtered_module
        else:
            module = self.module

        if self.event_graph == "X":
            data = axes[0]
        elif self.event_graph == "Y":
            data = axes[1]
        elif self.event_graph == "Z":
            data = axes[2]
        else:
            data = module

        try:
            data = np.asarray(data, dtype=float)
            time = np.asarray(self.x, dtype=float)
            length = min(len(data), len(time))
            if length < 3:
                raise ValueError("At least three samples are required to detect peaks")

            self.impacts = detect_impacts(
                data[:length],
                time[:length],
                self.frequency,
                height=self.impact_height.value(),
                prominence=self.impact_prominence.value(),
                distance=self.impact_distance.value(),
                mode=self.impact_mode.currentData()
            )

            self.update_impacts_table()
            self.update_graph()

        except (ValueError, TypeError) as e:
            QMessageBox.warning(self, "Impact detection error", str(e))

    def event_graph_changed(self):
        btn = self.sender()
        if btn.isChecked():
            self.event_graph = btn.text()[0]
            self.search_events()
            self.search_impacts()
    
    def focus_event(self, row, column):
        if row >= len(self.events):
            return

        event = self.events[row]

        start = event["start_time"]
        end = event["end_time"]

        # Запас часу навколо інтервалу
        margin = max((end - start) * 0.5, 0.1)

        left = start - margin
        right = end + margin

        graph = self.graphs[self.event_graph]

        graph.setXRange(left, right, padding=0)
        graph.enableAutoRange(axis=pg.ViewBox.YAxis)
    
    def focus_impact(self, row, column):
        if row >= len(self.impacts):
            return

        impact = self.impacts[row]

        impact_time = impact["time"]

        # Показуємо 0.5 секунди до і після удару
        window = 0.5

        left = impact_time - window
        right = impact_time + window

        graph = self.graphs[self.event_graph]

        graph.setXRange(left, right, padding=0)
        graph.enableAutoRange(axis=pg.ViewBox.YAxis)
    
    def setup_tooltips(self):
        """Register English help text for every checkbox, radio button and input."""
        tooltips = [
            # Serial connection settings
            (self.ports_list,
             "Select the serial (COM) port connected to the acceleration tracker."),
            (self.rate_list,
             "Select the baud rate. It must match the baud rate configured on the tracker."),

            # Filter settings
            (self.filter_type,
             "Select the filter type: Low-pass attenuates frequencies above the cutoff; High-pass attenuates frequencies below it."),
            (self.cutoff_frequency,
             "Set the filter cutoff frequency in hertz. It must be below the Nyquist frequency (half the sampling frequency)."),
            (self.filter_x,
             "Apply the selected filter to the X-axis acceleration data."),
            (self.filter_y,
             "Apply the selected filter to the Y-axis acceleration data."),
            (self.filter_z,
             "Apply the selected filter to the Z-axis acceleration data."),
            (self.filter_module,
             "Apply the selected filter to the magnitude of the acceleration vector."),

            # Interval detection
            (self.event_x,
             "Use the X-axis acceleration signal for interval detection."),
            (self.event_y,
             "Use the Y-axis acceleration signal for interval detection."),
            (self.event_z,
             "Use the Z-axis acceleration signal for interval detection."),
            (self.event_module,
             "Use the acceleration-vector magnitude for interval detection."),
            (self.event_mode,
             "Choose how intervals are detected: values above one threshold, or values within a lower and upper boundary."),
            (self.event_threshold,
             "Set the threshold for the Above threshold mode. Samples at or above this value are included in an event."),
            (self.event_lower,
             "Set the lower boundary for the Within range mode. Samples below this value are excluded."),
            (self.event_upper,
             "Set the upper boundary for the Within range mode. Samples above this value are excluded."),

            # Impact detection
            (self.impact_mode,
             "Choose what to detect: Signal peaks finds positive and negative amplitude peaks; Sharp changes finds peaks in the signal's rate of change."),
            (self.impact_height,
             "Set the minimum peak strength. In Signal peaks mode this is the absolute signal amplitude; in Sharp changes mode it is the rate of change."),
            (self.impact_prominence,
             "Set the minimum prominence of a peak. Higher values reject peaks that do not stand out sufficiently from their surroundings."),
            (self.impact_distance,
             "Set the minimum time between detected peaks, in seconds. Peaks closer than this distance are not both retained."),

            # Graph display and synchronization
            (self.sync_x_axis_checkbox,
             "Synchronize the horizontal (time) range of the graphs. Zooming or panning one graph updates the others."),
            (self.sync_y_axis_checkbox,
             "Synchronize the vertical (acceleration) range of the graphs."),
            (self.separate_graphs_checkbox,
             "Show the X, Y and Z projection graphs separately instead of displaying all three projections in one graph."),
            (self.show_cursors_checkbox,
             "Show or hide the measurement cursors and their coordinate readouts."),
            (self.sync_cursors_checkbox,
             "Move cursors at the same time position across all graphs when a cursor is moved."),
            (self.show_filtered_data_checkbox,
             "Display the filtered signals on the graphs. Select the axes to filter in Filter settings."),
            (self.show_event_detection_checkbox,
             "Show or hide the interval- and impact-detection panels and their detected-event markers."),
            (self.tooltips_checkbox,
             "Enable or disable hover help for the application's controls."),

            # Cursor selection and coordinates
            (self.cursor_mode_none,
             "Disable mouse-based cursor placement."),
            (self.cursor_mode_1,
             "Place or move the first cursor using the left mouse button."),
            (self.cursor_mode_2,
             "Place or move the second cursor using the left mouse button."),
            (self.cursor_mode_lr,
             "Use the left mouse button to place the first cursor and the right mouse button to place the second cursor."),
            (self.choose_graph,
             "Select the graph whose cursor coordinates and measured values are displayed below."),
            (self.x1,
             "Enter the time coordinate for the first cursor, in seconds. Press Enter to apply the position."),
            (self.x2,
             "Enter the time coordinate for the second cursor, in seconds. Press Enter to apply the position."),
        ]

        for widget, description in tooltips:
            self.add_tooltip(widget, description)
    
    def add_tooltip(self, widget, text):
        widget.setProperty("help_tooltip", text)
        self.tooltip_widgets.append(widget)

        if self.tooltips_enabled:
            widget.setToolTip(text)
    
    def set_tooltips_enabled(self):
        for widget in self.tooltip_widgets:
            if self.tooltips_checkbox.isChecked():
                widget.setToolTip(
                    widget.property("help_tooltip")
                )
            else:
                widget.setToolTip("")
    
class SerialReader(QThread):
    data_received = Signal(bytes)
    connected = Signal()
    disconnected = Signal()
    error = Signal(str)
    
    def __init__(self, port, baudrate, bytesize=serial.EIGHTBITS, parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE):
        super().__init__()
        
        self.port = port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits

        self.running = False
        self.ser = None
    
    def run(self):
        try:
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                # timeout=0.1
            )

            self.running = True
            self.connected.emit()

            while self.running:
                if self.ser.in_waiting:
                    data = self.ser.read(self.ser.in_waiting)

                    if data:
                        self.data_received.emit(data)

        except serial.SerialException as e:
            self.error.emit(str(e))

        finally:
            if self.ser and self.ser.is_open:
                self.ser.close()

            self.ser = None
            self.running = False
            self.disconnected.emit()

    def disconnect_port(self):
        self.running = False
        self.wait()

if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
