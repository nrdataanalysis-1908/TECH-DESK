"""Professional, lightweight PySide6 observability dashboard for TECH-DESK."""

from __future__ import annotations

import itertools
import sys
from collections import deque
from datetime import datetime

import psutil
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from techdesk.core.maintenance import (
    install_schedule,
    remove_schedule,
    run_maintenance,
    schedule_status,
)
from techdesk.monitoring.collector import collect_snapshot

ACCENT = "#60e6ff"
GREEN = "#35d39a"
PURPLE = "#a78bfa"

STYLESHEET = """
QMainWindow, QWidget#root { background: #080d12; color: #e7f1f5; }
QWidget { font-family: 'Segoe UI'; font-size: 10pt; }
QFrame#sidebar { background: #0b131b; border-right: 1px solid #1b303d; }
QFrame#panel, QFrame.metric {
    background: #101b25; border: 1px solid #1c3442; border-radius: 12px;
}
QFrame#metric:hover, QFrame#panel:hover { border-color: #315365; }
QLabel#brand { color: #60e6ff; font-size: 18pt; font-weight: 800; letter-spacing: 1px; }
QLabel#brand_sub { color: #8299a8; font-size: 8pt; letter-spacing: 2px; }
QLabel#muted { color: #8299a8; }
QLabel#eyebrow { color: #60e6ff; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }
QLabel#page_title { color: #f1f8fb; font-size: 20pt; font-weight: 700; }
QLabel#section_title { color: #eafaff; font-size: 12pt; font-weight: 700; }
QLabel#metric_value { color: #f3fbff; font-size: 24pt; font-weight: 700; }
QLabel#status { color: #35d39a; font-weight: 700; }
QPushButton {
    background: transparent; color: #9bb2bf; border: 1px solid transparent;
    border-radius: 8px; padding: 11px 12px; text-align: left;
}
QPushButton:hover { background: #132532; color: #e8faff; }
QPushButton#nav_active {
    background: #103442; color: #60e6ff; border: 1px solid #22596a;
    font-weight: 700;
}
QPushButton#primary {
    background: #087f98; color: white; border: 0; font-weight: 700;
    padding: 10px 15px;
}
QPushButton#primary:hover { background: #099bb8; }
QPushButton#secondary {
    background: #142632; color: #ccebf4; border: 1px solid #294555;
}
QProgressBar {
    background: #1a2a35; border: 0; border-radius: 4px; height: 7px;
    text-align: center;
}
QProgressBar::chunk { background: #38cde8; border-radius: 4px; }
QTableWidget {
    background: #0e1821; alternate-background-color: #111f2a;
    color: #dceaf0; border: 1px solid #1c3442; border-radius: 8px;
    gridline-color: #1b303d; selection-background-color: #174253;
}
QHeaderView::section {
    background: #142430; color: #8faebb; padding: 10px 8px;
    border: 0; font-size: 8pt; font-weight: 700;
}
QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: #0b141c; width: 9px; margin: 2px; }
QScrollBar::handle:vertical { background: #294655; min-height: 28px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QDialog { background: #0b141c; }
"""

def format_bytes(value: int) -> str:
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} TB"


class TrendChart(QWidget):
    """Small, low-overhead history chart painted directly by Qt."""

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.color = QColor(color)
        self.values: deque[float] = deque(maxlen=48)
        self.setMinimumHeight(74)

    def add_value(self, value: float) -> None:
        self.values.append(max(0.0, min(100.0, float(value))))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = self.rect().adjusted(2, 7, -2, -7)
        for fraction in (0.25, 0.5, 0.75):
            y = area.bottom() - area.height() * fraction
            painter.setPen(QPen(QColor("#203440"), 1))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        if len(self.values) < 2:
            painter.setPen(QPen(QColor("#607987"), 1))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Collecting history...")
            return
        points = []
        step = area.width() / max(1, len(self.values) - 1)
        for index, value in enumerate(self.values):
            x = area.left() + index * step
            y = area.bottom() - (value / 100.0) * area.height()
            points.append(QPointF(x, y))
        painter.setPen(QPen(self.color, 2))
        for first, second in itertools.pairwise(points):
            painter.drawLine(first, second)
        painter.setBrush(self.color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(points[-1], 3.5, 3.5)


class MetricCard(QFrame):
    def __init__(self, title: str, accent: str) -> None:
        super().__init__()
        self.setObjectName("metric")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 15)
        layout.setSpacing(7)
        heading = QLabel(title.upper())
        heading.setObjectName("eyebrow")
        self.value = QLabel("--")
        self.value.setObjectName("metric_value")
        self.detail = QLabel("Waiting for first sample")
        self.detail.setObjectName("muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setValue(0)
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background: {accent}; }}")
        self.chart = TrendChart(accent)
        layout.addWidget(heading)
        layout.addWidget(self.value)
        layout.addWidget(self.detail)
        layout.addWidget(self.bar)
        layout.addWidget(self.chart)


class TechDeskWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("TECH-DESK | NR TECH")
        self.resize(1360, 860)
        self.setMinimumSize(1024, 680)
        self._build_ui()
        self.timer = QTimer(self)
        self.timer.setInterval(3000)
        self.timer.timeout.connect(self.refresh_metrics)
        self.timer.start()
        QTimer.singleShot(200, self.refresh_metrics)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(226)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(17, 25, 17, 20)
        side.setSpacing(9)

        brand = QLabel("NR TECH")
        brand.setObjectName("brand")
        brand_sub = QLabel("IT OPERATIONS PLATFORM")
        brand_sub.setObjectName("brand_sub")
        side.addWidget(brand)
        side.addWidget(brand_sub)
        side.addSpacing(34)

        nav_label = QLabel("WORKSPACE")
        nav_label.setObjectName("eyebrow")
        side.addWidget(nav_label)
        self.dashboard_nav = QPushButton("◈   Dashboard")
        self.processes_nav = QPushButton("▤   Processes")
        self.maintenance_nav = QPushButton("◷   Maintenance")
        self.dashboard_nav.clicked.connect(lambda: self.show_page(0))
        self.processes_nav.clicked.connect(lambda: self.show_page(1))
        self.maintenance_nav.clicked.connect(self.open_maintenance)
        for button in (self.dashboard_nav, self.processes_nav, self.maintenance_nav):
            side.addWidget(button)
        side.addSpacing(24)
        tools_label = QLabel("SYSTEM")
        tools_label.setObjectName("eyebrow")
        side.addWidget(tools_label)
        read_only = QLabel("Live endpoint telemetry\nLocal diagnostics\nScheduled maintenance")
        read_only.setObjectName("muted")
        read_only.setWordWrap(True)
        side.addWidget(read_only)
        side.addStretch()

        health = QFrame()
        health.setObjectName("panel")
        health_layout = QVBoxLayout(health)
        health_layout.setContentsMargins(12, 12, 12, 12)
        health_title = QLabel("ENDPOINT STATUS")
        health_title.setObjectName("eyebrow")
        self.sidebar_status = QLabel("●  Initializing")
        self.sidebar_status.setObjectName("status")
        health_layout.addWidget(health_title)
        health_layout.addWidget(self.sidebar_status)
        side.addWidget(health)
        version = QLabel("TECH-DESK  •  DESKTOP")
        version.setObjectName("muted")
        side.addWidget(version)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_dashboard_page())
        self.pages.addWidget(self._build_process_page())
        outer.addWidget(sidebar)
        outer.addWidget(self.pages, 1)
        self.show_page(0)

    def _page_shell(self, eyebrow: str, title_text: str, subtitle_text: str):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(18)
        eyebrow_label = QLabel(eyebrow)
        eyebrow_label.setObjectName("eyebrow")
        title = QLabel(title_text)
        title.setObjectName("page_title")
        subtitle = QLabel(subtitle_text)
        subtitle.setObjectName("muted")
        heading = QHBoxLayout()
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        title_stack.addWidget(eyebrow_label)
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        heading.addLayout(title_stack)
        heading.addStretch()
        self.status_label = QLabel("●  MONITORING ACTIVE")
        self.status_label.setObjectName("status")
        heading.addWidget(self.status_label, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(heading)
        return page, layout

    def _build_dashboard_page(self) -> QWidget:
        page, layout = self._page_shell(
            "OVERVIEW  /  LIVE TELEMETRY",
            "System dashboard",
            "Real-time visibility into endpoint performance and resource utilization.",
        )
        self.dashboard_status = self.status_label
        toolbar = QHBoxLayout()
        self.host_label = QLabel("Detecting endpoint...")
        self.host_label.setObjectName("muted")
        toolbar.addWidget(self.host_label)
        toolbar.addStretch()
        refresh = QPushButton("↻  Refresh now")
        refresh.setObjectName("primary")
        refresh.clicked.connect(self.refresh_metrics)
        toolbar.addWidget(refresh)
        layout.addLayout(toolbar)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.cpu_card = MetricCard("Processor", ACCENT)
        self.memory_card = MetricCard("Memory", GREEN)
        self.disk_card = MetricCard("Storage", PURPLE)
        for card in (self.cpu_card, self.memory_card, self.disk_card):
            cards.addWidget(card, 1)
        layout.addLayout(cards)

        lower = QHBoxLayout()
        lower.setSpacing(14)
        process_panel = QFrame()
        process_panel.setObjectName("panel")
        process_layout = QVBoxLayout(process_panel)
        process_layout.setContentsMargins(17, 15, 17, 15)
        process_header = QHBoxLayout()
        process_title = QLabel("Top resource consumers")
        process_title.setObjectName("section_title")
        process_header.addWidget(process_title)
        process_header.addStretch()
        view_all = QPushButton("View all  →")
        view_all.clicked.connect(lambda: self.show_page(1))
        process_header.addWidget(view_all)
        process_layout.addLayout(process_header)
        self.dashboard_table = self._create_process_table()
        process_layout.addWidget(self.dashboard_table)
        lower.addWidget(process_panel, 3)

        info_panel = QFrame()
        info_panel.setObjectName("panel")
        info = QVBoxLayout(info_panel)
        info.setContentsMargins(17, 16, 17, 16)
        network_heading = QLabel("NETWORK TRAFFIC")
        network_heading.setObjectName("eyebrow")
        self.network_value = QLabel("Waiting for data")
        self.network_value.setObjectName("section_title")
        self.network_detail = QLabel("Cumulative traffic since startup")
        self.network_detail.setObjectName("muted")
        system_heading = QLabel("SYSTEM INFORMATION")
        system_heading.setObjectName("eyebrow")
        self.system_value = QLabel("—")
        self.system_value.setWordWrap(True)
        self.system_value.setObjectName("section_title")
        self.updated_value = QLabel("Last updated: —")
        self.updated_value.setObjectName("muted")
        info.addWidget(network_heading)
        info.addWidget(self.network_value)
        info.addWidget(self.network_detail)
        info.addSpacing(22)
        info.addWidget(system_heading)
        info.addWidget(self.system_value)
        info.addStretch()
        info.addWidget(self.updated_value)
        lower.addWidget(info_panel, 1)
        layout.addLayout(lower, 1)

        footer = QLabel("NR TECH  /  Read-only telemetry  /  No system changes are performed by monitoring")
        footer.setObjectName("muted")
        layout.addWidget(footer)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _build_process_page(self) -> QWidget:
        page, layout = self._page_shell(
            "RESOURCE MANAGEMENT  /  READ-ONLY",
            "Running processes",
            "Processes are listed by memory consumption. Monitoring does not terminate processes.",
        )
        self.process_status = self.status_label
        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(17, 16, 17, 16)
        self.process_count = QLabel("Waiting for process inventory...")
        self.process_count.setObjectName("muted")
        panel_layout.addWidget(self.process_count)
        self.full_process_table = self._create_process_table()
        panel_layout.addWidget(self.full_process_table)
        layout.addWidget(panel, 1)
        note = QLabel("Process termination is intentionally not available from this monitoring view.")
        note.setObjectName("muted")
        layout.addWidget(note)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    @staticmethod
    def _create_process_table() -> QTableWidget:
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["PROCESS", "PID", "CPU", "MEMORY"])
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3):
            table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        table.setMinimumHeight(260)
        return table

    def show_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.dashboard_nav.setObjectName("nav_active" if index == 0 else "")
        self.processes_nav.setObjectName("nav_active" if index == 1 else "")
        self.dashboard_nav.style().unpolish(self.dashboard_nav)
        self.dashboard_nav.style().polish(self.dashboard_nav)
        self.processes_nav.style().unpolish(self.processes_nav)
        self.processes_nav.style().polish(self.processes_nav)

    def _populate_process_table(self, table: QTableWidget, processes) -> None:
        table.setRowCount(len(processes))
        for row, process in enumerate(processes):
            values = (
                process.name,
                str(process.pid),
                f"{process.cpu_percent:.1f}%",
                format_bytes(process.memory_rss_bytes),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                table.setItem(row, column, item)

    def open_maintenance(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("TECH-DESK | Maintenance Center")
        dialog.setMinimumWidth(500)
        layout = QVBoxLayout(dialog)
        heading = QLabel("MAINTENANCE CENTER")
        heading.setObjectName("section_title")
        description = QLabel(
            "Manage temporary-file cleanup and the Recycle Bin. "
            "The scheduled task runs every eight hours in the background."
        )
        description.setWordWrap(True)
        status = QLabel("Check the current schedule status.")
        status.setObjectName("muted")
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(status)

        run_button = QPushButton("Run maintenance now")
        schedule_button = QPushButton("Enable 8-hour schedule")
        status_button = QPushButton("Check schedule status")
        remove_button = QPushButton("Disable schedule")
        for button in (run_button, schedule_button, status_button, remove_button):
            button.setObjectName("secondary")
            layout.addWidget(button)

        def show_result(result) -> None:
            status.setText(result.message + (("\n" + result.output) if result.output else ""))
            QMessageBox.information(dialog, "TECH-DESK", result.message)

        def run_now() -> None:
            answer = QMessageBox.question(
                dialog,
                "Confirm maintenance",
                "This operation removes eligible files from TEMP and empties the Recycle Bin. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                show_result(run_maintenance())

        def enable_schedule() -> None:
            answer = QMessageBox.question(
                dialog,
                "Enable scheduled maintenance",
                "Windows will register a task to clean TEMP and the Recycle Bin every eight hours. Enable it?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                show_result(install_schedule())

        def disable_schedule() -> None:
            answer = QMessageBox.question(
                dialog,
                "Disable scheduled maintenance",
                "Do you want to remove the TECH-DESK automatic maintenance task?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                show_result(remove_schedule())

        run_button.clicked.connect(run_now)
        schedule_button.clicked.connect(enable_schedule)
        status_button.clicked.connect(lambda: show_result(schedule_status()))
        remove_button.clicked.connect(disable_schedule)
        dialog.exec()

    def refresh_metrics(self) -> None:
        try:
            snapshot = collect_snapshot(top_process_limit=10)
        except (OSError, RuntimeError, ValueError, psutil.Error) as exc:
            self.dashboard_status.setText("●  COLLECTION ERROR")
            self.process_status.setText("●  COLLECTION ERROR")
            self.sidebar_status.setText("●  Telemetry unavailable")
            self.updated_value.setText(f"Error: {exc}")
            return

        cpu = max(0, min(100, round(snapshot.cpu_percent)))
        memory = max(0, min(100, round(snapshot.memory_percent)))
        self.cpu_card.value.setText(f"{snapshot.cpu_percent:.1f}%")
        self.cpu_card.detail.setText(f"{snapshot.logical_cpu_count} logical processors")
        self.cpu_card.bar.setValue(cpu)
        self.cpu_card.chart.add_value(snapshot.cpu_percent)

        self.memory_card.value.setText(f"{snapshot.memory_percent:.1f}%")
        self.memory_card.detail.setText(
            f"{format_bytes(snapshot.memory_available_bytes)} available of "
            f"{format_bytes(snapshot.memory_total_bytes)}"
        )
        self.memory_card.bar.setValue(memory)
        self.memory_card.chart.add_value(snapshot.memory_percent)

        if snapshot.disks:
            disk = max(snapshot.disks, key=lambda item: item.total_bytes)
            disk_percent = max(0, min(100, round(disk.percent_used)))
            self.disk_card.value.setText(f"{disk.percent_used:.1f}%")
            self.disk_card.detail.setText(
                f"{format_bytes(disk.used_bytes)} used of {format_bytes(disk.total_bytes)}"
            )
            self.disk_card.bar.setValue(disk_percent)
            self.disk_card.chart.add_value(disk.percent_used)
        else:
            self.disk_card.value.setText("N/A")
            self.disk_card.detail.setText("No storage volume available")
            self.disk_card.bar.setValue(0)

        self._populate_process_table(self.dashboard_table, snapshot.top_processes[:6])
        self._populate_process_table(self.full_process_table, snapshot.top_processes)
        self.process_count.setText(f"{len(snapshot.top_processes)} processes sampled")

        if snapshot.network:
            self.network_value.setText(
                f"↓ {format_bytes(snapshot.network.bytes_received)}   "
                f"↑ {format_bytes(snapshot.network.bytes_sent)}"
            )
        else:
            self.network_value.setText("Network counters unavailable")

        self.host_label.setText(
            f"{snapshot.hostname}  •  {snapshot.operating_system} "
            f"{snapshot.platform_release}  •  {snapshot.architecture}"
        )
        self.system_value.setText(
            f"{snapshot.operating_system} {snapshot.platform_release}\n"
            f"{snapshot.architecture}\n"
            f"Temperature: {snapshot.temperature_status}"
        )
        self.updated_value.setText(
            f"Last updated: {datetime.now().astimezone().strftime('%H:%M:%S')}"
        )
        self.dashboard_status.setText("●  MONITORING ACTIVE")
        self.process_status.setText("●  MONITORING ACTIVE")
        self.sidebar_status.setText("●  Online")
        self.sidebar_status.setObjectName("status")


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("TECH-DESK")
    app.setStyleSheet(STYLESHEET)
    window = TechDeskWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
