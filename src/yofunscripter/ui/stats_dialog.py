"""Statistics window of the merge card: waves and waves per second of the clips.

Read-only: the window shows what the merge folders hold before a threshold is set —
the distribution of the number of waves and the range of waves per second with the
number of clips in each range. The same per-clip numbers the merge stage filters by,
so a threshold picked from this window cuts exactly what the table shows.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from yofunscripter.i18n import tr


def _table(label: str, header: str, rows: list[tuple[str, str]],
           parent: QWidget) -> QVBoxLayout:
    """One block of the window: a caption and a two-column table of value -> clips."""
    box = QVBoxLayout()
    caption = QLabel(label)
    box.addWidget(caption)
    table = QTableWidget(len(rows), 2, parent)
    table.setHorizontalHeaderLabels([header, tr("stats_clips_col")])
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionMode(QAbstractItemView.NoSelection)
    table.setFocusPolicy(Qt.NoFocus)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    for i, (value, count) in enumerate(rows):
        table.setItem(i, 0, QTableWidgetItem(value))
        count_item = QTableWidgetItem(count)
        count_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        table.setItem(i, 1, count_item)
    table.setMinimumHeight(140)
    box.addWidget(table, 1)
    return box


class StatsDialog(QDialog):
    """The summary of the clips: waves ascending and waves per second in ranges."""

    def __init__(self, summary: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("central")
        self.setWindowTitle(tr("stats_title"))
        self.setMinimumSize(560, 320)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("stats_total", total=summary["total"],
                                   empty=summary["empty"])))
        usable = bool(summary["waves"])
        if not usable:
            layout.addWidget(QLabel(tr("stats_empty")))
        else:
            columns = QHBoxLayout()
            columns.addLayout(_table(
                tr("stats_waves"), tr("stats_waves_col"),
                [(str(w), str(n)) for w, n in summary["waves"]], self), 1)
            rate_label = tr("stats_rate", lo=f"{summary['rate_min']:.2f}",
                            hi=f"{summary['rate_max']:.2f}",
                            median=f"{summary['rate_median']:.2f}")
            columns.addLayout(_table(
                rate_label, tr("stats_rate_col"),
                [(f"{lo:.1f} – {hi:.1f}", str(n)) for lo, hi, n in summary["rates"]],
                self), 1)
            layout.addLayout(columns, 1)
            hint = QLabel(tr("stats_hint"))
            hint.setWordWrap(True)
            layout.addWidget(hint)
        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton(tr("close"))
        close.setObjectName("browse")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)
