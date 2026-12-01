"""Native PySide6 desktop dashboard for TECH-DESK."""

from __future__ import annotations

import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import psutil

from techdesk.core.maintenance import (
    install_schedule,
    remove_schedule,
    run_maintenance,
    schedule_status,
)
from techdesk.monitoring.collector import collect_snapshot


STYLESHEET = """
QMainWindow, QWidget#root { background: #080d12; color: #e7f1f5; }
QWidget { font-family: 'Segoe UI'; font-size: 10pt; }
QFrame#sidebar { background: #0c141c; border-right: 1px solid #1b303d; }
QFrame#panel, QFrame.metric { background: #101b25; border: 1px solid #1c3442; border-radius: 12px; }
QLabel#brand { color: #60e6ff; font-size: 17pt; font-weight: 800; }
QLabel#muted { color: #8299a8; }
QLabel#metric_value { color: #f3fbff; font-size: 23pt; font-weight: 700; }
QLabel#section_title { color: #eafaff; font-size: 13pt; font-weight: 700; }
QPushButton { background: #122432; color: #ccebf4; border: 1px solid #244657;
              border-radius: 8px; padding: 10px 14px; text-align: left; }
QPushButton:hover { background: #173447; border-color: #60e6ff; }
QPushButton#active { background: #103442; color: #60e6ff; border: 1px solid #27849a; }
QPushButton#primary { background: #087f98; color: white; border: 0; font-weight: 700; }
QPushButton#primary:hover { background: #099bb8; }
QProgressBar { background: #1a2a35; border: 0; border-radius: 5px; height: 9px;
               text-align: center; }
QProgressBar::chunk { background: #38cde8; border-radius: 5px; }
QTableWidget { background: #0e1821; alternate-background-color: #111f2a;
               color: #dceaf0; border: 1px solid #1c3442; border-radius: 8px;
               gridline-color: #1b303d; }
QHeaderView::section { background: #142430; color: #8faebb; padding: 9px;
                       border: 0; font-weight: 600; }
"""


def _format_bytes(value: int) -> str:
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} TB"


class MetricCard(QFrame):
    def __init__(self, title: str, accent: str = "#60e6ff") -> None:
        super().__init__()
        self.setObjectName("metric")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 15, 18, 15)
        layout.setSpacing(8)
        heading = QLabel(title.upper())
        heading.setObjectName("muted")
        self.value = QLabel("--")
        self.value.setObjectName("metric_value")
        self.detail = QLabel("Aguardando coleta")
        self.detail.setObjectName("muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background: {accent}; }}")
        layout.addWidget(heading)
        layout.addWidget(self.value)
        layout.addWidget(self.detail)
        layout.addWidget(self.bar)


class TechDeskWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("TECH-DESK | NR TECH")
        self.resize(1240, 790)
        self.setMinimumSize(980, 650)
        self._build_ui()
        self.timer = QTimer(self)
        self.timer.setInterval(2500)
        self.timer.timeout.connect(self.refresh_metrics)
        self.timer.start()
        QTimer.singleShot(250, self.refresh_metrics)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(218)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 20)
        side.setSpacing(12)

        brand = QLabel("NR TECH")
        brand.setObjectName("brand")
        subbrand = QLabel("TECH-DESK")
        subbrand.setObjectName("muted")
        side.addWidget(brand)
        side.addWidget(subbrand)
        side.addSpacing(28)
        self.nav_dashboard = QPushButton("◈   Visão geral")
        self.nav_dashboard.setObjectName("active")
        self.nav_processes = QPushButton("▤   Processos")
        self.nav_processes.clicked.connect(lambda: self.process_table.setFocus())
        side.addWidget(self.nav_dashboard)
        side.addWidget(self.nav_processes)
        self.nav_maintenance = QPushButton("◷   Manutenção")
        self.nav_maintenance.clicked.connect(self.open_maintenance)
        side.addWidget(self.nav_maintenance)
        side.addSpacing(20)
        side.addWidget(QLabel("CENTRAL DE SUPORTE"))
        support = QLabel("Diagnóstico e manutenção\nAgendamento automático")
        support.setObjectName("muted")
        support.setWordWrap(True)
        side.addWidget(support)
        side.addStretch()
        version = QLabel("DESKTOP PREVIEW  •  0.1.x")
        version.setObjectName("muted")
        side.addWidget(version)

        content = QWidget()
        main = QVBoxLayout(content)
        main.setContentsMargins(30, 25, 30, 24)
        main.setSpacing(18)

        top = QHBoxLayout()
        title_stack = QVBoxLayout()
        title = QLabel("Painel de observabilidade")
        title.setObjectName("section_title")
        subtitle = QLabel("Monitoramento local do endpoint em tempo real")
        subtitle.setObjectName("muted")
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        top.addLayout(title_stack)
        top.addStretch()
        self.status_label = QLabel("●  INICIALIZANDO")
        self.status_label.setStyleSheet("color: #e8bd65; font-weight: 700;")
        top.addWidget(self.status_label)
        refresh = QPushButton("↻  Atualizar agora")
        refresh.setObjectName("primary")
        refresh.clicked.connect(self.refresh_metrics)
        top.addWidget(refresh)
        main.addLayout(top)

        self.host_label = QLabel("Dispositivo: detectando...")
        self.host_label.setObjectName("muted")
        main.addWidget(self.host_label)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.cpu_card = MetricCard("Processador")
        self.memory_card = MetricCard("Memória", "#35d39a")
        self.disk_card = MetricCard("Armazenamento", "#a78bfa")
        self.disk_card.bar.setStyleSheet(
            "QProgressBar::chunk { background: #a78bfa; }"
        )
        for card in (self.cpu_card, self.memory_card, self.disk_card):
            cards.addWidget(card)
        main.addLayout(cards)

        lower = QHBoxLayout()
        lower.setSpacing(14)
        process_panel = QFrame()
        process_panel.setObjectName("panel")
        process_layout = QVBoxLayout(process_panel)
        process_layout.setContentsMargins(16, 14, 16, 14)
        process_heading = QLabel("Processos com maior consumo")
        process_heading.setObjectName("section_title")
        process_layout.addWidget(process_heading)
        self.process_table = QTableWidget(0, 4)
        self.process_table.setHorizontalHeaderLabels(
            ["PROCESSO", "PID", "CPU", "MEMÓRIA"]
        )
        self.process_table.horizontalHeader().setStretchLastSection(True)
        self.process_table.setAlternatingRowColors(True)
        self.process_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.process_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.process_table.verticalHeader().setVisible(False)
        process_layout.addWidget(self.process_table)
        lower.addWidget(process_panel, 3)

        info_panel = QFrame()
        info_panel.setObjectName("panel")
        info = QVBoxLayout(info_panel)
        info.setContentsMargins(17, 16, 17, 16)
        network_title = QLabel("REDE")
        network_title.setObjectName("muted")
        self.network_value = QLabel("Aguardando...")
        self.network_value.setObjectName("section_title")
        self.network_detail = QLabel("Tráfego acumulado desde a inicialização")
        self.network_detail.setObjectName("muted")
        disk_title = QLabel("SISTEMA")
        disk_title.setObjectName("muted")
        self.system_value = QLabel("—")
        self.system_value.setWordWrap(True)
        self.system_value.setObjectName("section_title")
        self.updated_value = QLabel("Última coleta: —")
        self.updated_value.setObjectName("muted")
        info.addWidget(network_title)
        info.addWidget(self.network_value)
        info.addWidget(self.network_detail)
        info.addSpacing(24)
        info.addWidget(disk_title)
        info.addWidget(self.system_value)
        info.addStretch()
        info.addWidget(self.updated_value)
        lower.addWidget(info_panel, 1)
        main.addLayout(lower, 1)

        footer = QLabel(
            "NR TECH  /  Coleta somente leitura  /  Nenhuma alteração é feita no sistema"
        )
        footer.setObjectName("muted")
        main.addWidget(footer)
        outer.addWidget(sidebar)
        outer.addWidget(content, 1)

    def open_maintenance(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("TECH-DESK | Manutenção automática")
        dialog.setMinimumWidth(480)
        layout = QVBoxLayout(dialog)
        heading = QLabel("CENTRAL DE MANUTENÇÃO")
        heading.setObjectName("section_title")
        description = QLabel(
            "Agende a limpeza da pasta TEMP e da Lixeira a cada oito horas. "
            "O Windows executará a rotina em segundo plano, mesmo com o dashboard fechado."
        )
        description.setWordWrap(True)
        status = QLabel("Consulte o estado do agendamento.")
        status.setObjectName("muted")
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(status)

        run_button = QPushButton("Executar limpeza agora")
        schedule_button = QPushButton("Ativar agendamento a cada 8 horas")
        status_button = QPushButton("Consultar agendamento")
        remove_button = QPushButton("Desativar agendamento")
        for button in (run_button, schedule_button, status_button, remove_button):
            layout.addWidget(button)

        def show_result(result) -> None:
            status.setText(result.message + (("\\n" + result.output) if result.output else ""))
            QMessageBox.information(dialog, "TECH-DESK", result.message)

        def run_now() -> None:
            answer = QMessageBox.question(
                dialog, "Confirmar limpeza",
                "A limpeza removerá arquivos elegíveis da pasta TEMP e esvaziará a Lixeira. Continuar?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                show_result(run_maintenance())

        def enable_schedule() -> None:
            answer = QMessageBox.question(
                dialog, "Ativar agendamento",
                "O Windows registrará uma tarefa para limpar TEMP e Lixeira a cada oito horas. Ativar?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                show_result(install_schedule())

        def disable_schedule() -> None:
            answer = QMessageBox.question(
                dialog, "Desativar agendamento",
                "Deseja remover o agendamento automático do TECH-DESK?",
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
            snapshot = collect_snapshot(top_process_limit=8)
        except (OSError, RuntimeError, ValueError, psutil.Error) as exc:
            self.status_label.setText("●  FALHA NA COLETA")
            self.status_label.setStyleSheet("color: #ff7777; font-weight: 700;")
            self.updated_value.setText(f"Falha: {exc}")
            return

        cpu = max(0, min(100, round(snapshot.cpu_percent)))
        memory = max(0, min(100, round(snapshot.memory_percent)))
        self.cpu_card.value.setText(f"{snapshot.cpu_percent:.1f}%")
        self.cpu_card.detail.setText(
            f"{snapshot.logical_cpu_count} processadores lógicos"
        )
        self.cpu_card.bar.setValue(cpu)
        self.memory_card.value.setText(f"{snapshot.memory_percent:.1f}%")
        self.memory_card.detail.setText(
            f"{_format_bytes(snapshot.memory_available_bytes)} disponíveis de "
            f"{_format_bytes(snapshot.memory_total_bytes)}"
        )
        self.memory_card.bar.setValue(memory)

        if snapshot.disks:
            disk = max(snapshot.disks, key=lambda item: item.total_bytes)
            disk_percent = max(0, min(100, round(disk.percent_used)))
            self.disk_card.value.setText(f"{disk.percent_used:.1f}%")
            self.disk_card.detail.setText(
                f"{_format_bytes(disk.used_bytes)} usados de "
                f"{_format_bytes(disk.total_bytes)}"
            )
            self.disk_card.bar.setValue(disk_percent)
        else:
            self.disk_card.value.setText("N/D")
            self.disk_card.detail.setText("Unidades não disponíveis")
            self.disk_card.bar.setValue(0)

        self.process_table.setRowCount(len(snapshot.top_processes))
        for row, process in enumerate(snapshot.top_processes):
            values = (
                process.name,
                str(process.pid),
                f"{process.cpu_percent:.1f}%",
                _format_bytes(process.memory_rss_bytes),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (1, 2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.process_table.setItem(row, column, item)
        self.process_table.resizeColumnsToContents()

        if snapshot.network:
            self.network_value.setText(
                f"↓ {_format_bytes(snapshot.network.bytes_received)}   "
                f"↑ {_format_bytes(snapshot.network.bytes_sent)}"
            )
        else:
            self.network_value.setText("Dados indisponíveis")

        self.host_label.setText(
            f"{snapshot.hostname}  •  {snapshot.operating_system} "
            f"{snapshot.platform_release}  •  {snapshot.architecture}"
        )
        self.system_value.setText(
            f"{snapshot.operating_system} {snapshot.platform_release}\n"
            f"{snapshot.architecture}\n"
            f"Temperatura: {snapshot.temperature_status}"
        )
        self.updated_value.setText(
            f"Última coleta: {datetime.now().astimezone().strftime('%H:%M:%S')}"
        )
        self.status_label.setText("●  MONITORAMENTO ATIVO")
        self.status_label.setStyleSheet("color: #35d39a; font-weight: 700;")


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("TECH-DESK")
    app.setStyleSheet(STYLESHEET)
    window = TechDeskWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
