"""
ui/live_plot.py
Live scrolling plot showing all AIN channels simultaneously.
Uses pyqtgraph (fast) with matplotlib fallback.
"""

from collections import deque

BG      = "#FFFFFF"
SURFACE = "#FFFFFF"
BORDER  = "#CCCCCC"
GRID    = "#E0E0E0"
TEXT    = "#333333"

# One distinct color per channel
CH_COLORS = {
    0: "#E94560",  # red
    1: "#3FB950",  # green
    2: "#58A6FF",  # blue
    4: "#BF5AF2",  # purple
}
CH_LABELS = {0: "Tank", 1: "Shape Holder", 2: "Shape", 4: "AIN4 (LM34)"}
ACTIVE_CHANNELS = [0, 1, 2, 4]


def _try_pyqtgraph():
    try:
        import pyqtgraph as pg
        return pg
    except ImportError:
        return None


pg = _try_pyqtgraph()


if pg:
    from PyQt5.QtWidgets import QWidget, QVBoxLayout

    class LivePlotWidget(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self._xs = {ch: deque() for ch in ACTIVE_CHANNELS}
            self._ys = {ch: deque() for ch in ACTIVE_CHANNELS}
            self._window = 60
            self._y_label = "Value"

            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)

            pg.setConfigOption("background", BG)
            pg.setConfigOption("foreground", TEXT)

            self.plot_widget = pg.PlotWidget()
            self.plot_widget.setLabel("bottom", "Elapsed Time", units="s")
            self.plot_widget.setLabel("left", "Value")
            self.plot_widget.showGrid(x=True, y=True, alpha=0.15)
            self.plot_widget.getPlotItem().getAxis("left").setPen(pg.mkPen(BORDER))
            self.plot_widget.getPlotItem().getAxis("bottom").setPen(pg.mkPen(BORDER))

            legend = self.plot_widget.addLegend(offset=(10, 10))
            legend.setLabelTextColor(TEXT)

            self._curves = {}
            for ch in ACTIVE_CHANNELS:
                self._curves[ch] = self.plot_widget.plot(
                    name=CH_LABELS[ch],
                    pen=pg.mkPen(color=CH_COLORS[ch], width=2),
                    symbol=None,
                )

            layout.addWidget(self.plot_widget)

        def add_points(self, elapsed, values_by_channel, display_unit="°C"):
            """
            values_by_channel: dict {ch_index: scaled_value}
            """
            for ch, value in values_by_channel.items():
                self._xs[ch].append(elapsed)
                self._ys[ch].append(value)

            cutoff = elapsed - self._window
            for ch in ACTIVE_CHANNELS:
                while self._xs[ch] and self._xs[ch][0] < cutoff:
                    self._xs[ch].popleft()
                    self._ys[ch].popleft()
                self._curves[ch].setData(list(self._xs[ch]), list(self._ys[ch]))

            self.plot_widget.setLabel("left", display_unit)

        def clear(self):
            for ch in ACTIVE_CHANNELS:
                self._xs[ch].clear()
                self._ys[ch].clear()
                self._curves[ch].setData([], [])

        def set_window(self, seconds):
            self._window = seconds

else:
    # Matplotlib fallback
    from PyQt5.QtWidgets import QWidget, QVBoxLayout
    import matplotlib
    matplotlib.use("Qt5Agg")
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure

    class LivePlotWidget(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self._xs = {ch: deque() for ch in ACTIVE_CHANNELS}
            self._ys = {ch: deque() for ch in ACTIVE_CHANNELS}
            self._window = 60

            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)

            self.fig = Figure(facecolor=BG, tight_layout=True)
            self.ax = self.fig.add_subplot(111)
            self._style_ax()
            self.canvas = FigureCanvas(self.fig)
            layout.addWidget(self.canvas)

            self._lines = {}
            for ch in ACTIVE_CHANNELS:
                line, = self.ax.plot([], [], color=CH_COLORS[ch], linewidth=2,
                                     label=CH_LABELS[ch])
                self._lines[ch] = line
            self.ax.legend(facecolor=SURFACE, edgecolor=BORDER,
                           labelcolor=TEXT, fontsize=9)

        def _style_ax(self):
            self.ax.set_facecolor(SURFACE)
            self.ax.tick_params(colors=TEXT, labelsize=9)
            for spine in self.ax.spines.values():
                spine.set_color(BORDER)
            self.ax.grid(True, color=GRID, linewidth=0.5)
            self.ax.set_xlabel("Elapsed Time (s)", color=TEXT, fontsize=10)
            self.ax.set_ylabel("Value", color=TEXT, fontsize=10)

        def add_points(self, elapsed, values_by_channel, display_unit="°C"):
            for ch, value in values_by_channel.items():
                self._xs[ch].append(elapsed)
                self._ys[ch].append(value)

            cutoff = elapsed - self._window
            all_xs, all_ys = [], []
            for ch in ACTIVE_CHANNELS:
                while self._xs[ch] and self._xs[ch][0] < cutoff:
                    self._xs[ch].popleft()
                    self._ys[ch].popleft()
                xs, ys = list(self._xs[ch]), list(self._ys[ch])
                self._lines[ch].set_data(xs, ys)
                all_xs.extend(xs)
                all_ys.extend(ys)

            if all_xs:
                self.ax.set_xlim(min(all_xs), max(all_xs) + 1)
            if all_ys:
                margin = (max(all_ys) - min(all_ys)) * 0.1 + 1
                self.ax.set_ylim(min(all_ys) - margin, max(all_ys) + margin)

            self.ax.set_ylabel(display_unit, color=TEXT, fontsize=10)
            self.canvas.draw_idle()

        def clear(self):
            for ch in ACTIVE_CHANNELS:
                self._xs[ch].clear()
                self._ys[ch].clear()
                self._lines[ch].set_data([], [])
            self.canvas.draw_idle()

        def set_window(self, seconds):
            self._window = seconds
