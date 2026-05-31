"""
YT Playlist → MP3/MP4 Downloader
==================================
Desktop GUI app untuk download playlist/video YouTube ke MP3 atau MP4.
Menggunakan PyQt5 + yt-dlp + ffmpeg.

Author: Dx Project
GitHub: https://github.com/YOUR_USERNAME/yt-mp3-downloader
"""

import sys
import os
import shutil
from pathlib import Path
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFileDialog, QTableWidget,
    QTableWidgetItem, QProgressBar, QHeaderView, QMessageBox,
    QCheckBox, QGroupBox, QComboBox, QTextEdit, QFrame,
    QGraphicsDropShadowEffect
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QColor, QIcon


# ─────────────────────────────────────────────
#  Auto-detect ffmpeg
# ─────────────────────────────────────────────
def find_ffmpeg():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return os.path.dirname(ffmpeg_path)
    common_paths = [
        r"C:\ffmpeg\bin",
        r"C:\Program Files\ffmpeg\bin",
        r"C:\Program Files (x86)\ffmpeg\bin",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links"),
    ]
    winget_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages")
    if os.path.exists(winget_dir):
        for folder in os.listdir(winget_dir):
            if "FFmpeg" in folder:
                for root, dirs, files in os.walk(os.path.join(winget_dir, folder)):
                    if "ffmpeg.exe" in files:
                        common_paths.append(root)
    for path in common_paths:
        if os.path.exists(os.path.join(path, "ffmpeg.exe")):
            return path
    return None


FFMPEG_DIR = find_ffmpeg()


# ─────────────────────────────────────────────
#  Format Card Widget
# ─────────────────────────────────────────────
class FormatCard(QFrame):
    clicked = pyqtSignal()

    def __init__(self, icon_char, title, subtitle, accent_color, parent=None):
        super().__init__(parent)
        self.accent = accent_color
        self.setFixedHeight(80)
        self.setCursor(Qt.PointingHandCursor)
        self._selected = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(14)

        # Icon circle
        self.icon_label = QLabel(icon_char)
        self.icon_label.setFixedSize(44, 44)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        self.icon_label.setStyleSheet(f"""
            background-color: {accent_color};
            color: white;
            border-radius: 22px;
            border: none;
        """)
        layout.addWidget(self.icon_label)

        # Text
        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)

        self.title_label = QLabel(title)
        self.title_label.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.title_label.setStyleSheet("color: #ffffff; border: none; background: transparent;")
        text_layout.addWidget(self.title_label)

        self.sub_label = QLabel(subtitle)
        self.sub_label.setFont(QFont("Segoe UI", 10))
        self.sub_label.setStyleSheet("color: #7a8ba8; border: none; background: transparent;")
        text_layout.addWidget(self.sub_label)

        layout.addLayout(text_layout)
        layout.addStretch()

        self.update_style()

    def set_selected(self, selected):
        self._selected = selected
        self.update_style()

    def update_style(self):
        if self._selected:
            self.setStyleSheet(f"""
                FormatCard {{
                    background-color: rgba({self._hex_to_rgb(self.accent)}, 0.12);
                    border: 2px solid {self.accent};
                    border-radius: 12px;
                }}
            """)
        else:
            self.setStyleSheet("""
                FormatCard {
                    background-color: #152035;
                    border: 2px solid #1e3050;
                    border-radius: 12px;
                }
                FormatCard:hover {
                    border-color: #2a4060;
                    background-color: #1a2845;
                }
            """)

    def _hex_to_rgb(self, hex_color):
        h = hex_color.lstrip('#')
        return f"{int(h[0:2],16)}, {int(h[2:4],16)}, {int(h[4:6],16)}"

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


# ─────────────────────────────────────────────
#  Fetch Playlist Worker
# ─────────────────────────────────────────────
class FetchWorker(QThread):
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            import yt_dlp
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                'skip_download': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

            entries = []
            if 'entries' in info:
                for i, entry in enumerate(info['entries']):
                    if entry:
                        entries.append({
                            'index': i + 1,
                            'title': entry.get('title', f'Video {i+1}'),
                            'url': entry.get('url') or entry.get('id', ''),
                            'duration': entry.get('duration', 0),
                        })
            else:
                entries.append({
                    'index': 1,
                    'title': info.get('title', 'Video'),
                    'url': info.get('webpage_url', self.url),
                    'duration': info.get('duration', 0),
                })
            self.finished.emit(entries)
        except Exception as e:
            self.error.emit(str(e))


# ─────────────────────────────────────────────
#  Download Worker
# ─────────────────────────────────────────────
class DownloadWorker(QThread):
    progress = pyqtSignal(int, str)
    log = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(int, str)

    def __init__(self, entries, output_dir, fmt, quality):
        super().__init__()
        self.entries = entries
        self.output_dir = output_dir
        self.fmt = fmt
        self.quality = quality
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        import yt_dlp

        for i, entry in enumerate(self.entries):
            if self._is_cancelled:
                self.log.emit("[STOP] Download dibatalkan.")
                break

            title = entry['title']
            url = entry['url']
            if not url.startswith('http'):
                url = f"https://www.youtube.com/watch?v={url}"

            self.progress.emit(i, "downloading")
            self.log.emit(f"[{i+1}/{len(self.entries)}] Downloading: {title}")

            if self.fmt == "mp3":
                ydl_opts = {
                    'format': 'bestaudio/best',
                    'outtmpl': os.path.join(self.output_dir, '%(title)s.%(ext)s'),
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': self.quality,
                    }],
                    'quiet': True,
                    'no_warnings': True,
                }
            else:
                quality_map = {
                    '2160': 'bestvideo[height<=2160][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                    '1080': 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                    '720': 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                    '480': 'bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                    '360': 'bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                }
                fmt_str = quality_map.get(self.quality, quality_map['1080'])
                ydl_opts = {
                    'format': fmt_str,
                    'outtmpl': os.path.join(self.output_dir, '%(title)s.%(ext)s'),
                    'merge_output_format': 'mp4',
                    'quiet': True,
                    'no_warnings': True,
                }

            if FFMPEG_DIR:
                ydl_opts['ffmpeg_location'] = FFMPEG_DIR

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                self.progress.emit(i, "done")
                self.log.emit(f"[OK] {title}")
            except Exception as e:
                self.progress.emit(i, "error")
                self.error.emit(i, str(e))
                self.log.emit(f"[FAIL] {title} - {e}")

        self.finished.emit()


# ─────────────────────────────────────────────
#  Main Window
# ─────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YT Downloader  |  Bang XD")
        self.setMinimumSize(920, 720)
        self.entries = []
        self.download_worker = None
        self.selected_format = "mp3"

        icon_path = os.path.join(os.path.dirname(__file__), "assets", "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.apply_style()
        self.init_ui()
        self.check_dependencies()

    def check_dependencies(self):
        errors = []
        try:
            import yt_dlp
        except ImportError:
            errors.append("yt-dlp belum terinstall. Jalankan: pip install yt-dlp")
        if not FFMPEG_DIR:
            errors.append("ffmpeg tidak ditemukan. Jalankan: winget install Gyan.FFmpeg")
        if errors:
            for e in errors:
                self.log_box.append(f"[!] {e}")
            QMessageBox.warning(self, "Dependency Missing", "\n".join(errors))
        else:
            self.log_box.append("[OK] yt-dlp ready")
            self.log_box.append(f"[OK] ffmpeg: {FFMPEG_DIR}")
            self.log_box.append("-" * 55)
            self.log_box.append("Paste link lalu klik Generate untuk mulai.\n")

    def apply_style(self):
        self.setStyleSheet("""
            * { font-family: "Segoe UI", "Arial", sans-serif; }

            QMainWindow {
                background: qlineargradient(
                    x1:0, y1:0, x2:0.5, y2:1,
                    stop:0 #080d1a,
                    stop:0.4 #0c1528,
                    stop:1 #0a1020
                );
            }

            QLabel { color: #c8d4e8; font-size: 13px; }

            QLineEdit {
                background-color: #101c32;
                color: #d0daf0;
                border: 2px solid #1a2e50;
                border-radius: 8px;
                padding: 9px 14px;
                font-size: 13px;
                selection-background-color: #e94560;
            }
            QLineEdit:focus { border-color: #e94560; }

            QPushButton {
                border: none; border-radius: 8px;
                padding: 9px 20px; font-size: 13px;
                font-weight: bold; color: #ffffff;
            }
            QPushButton:disabled { background-color: #162030; color: #3a4a60; }

            QPushButton#btnPrimary {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #e94560, stop:1 #d63851);
            }
            QPushButton#btnPrimary:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #f05070, stop:1 #e94560);
            }

            QPushButton#btnSecondary { background-color: #15253f; color: #8095b5; }
            QPushButton#btnSecondary:hover { background-color: #1c3050; color: #c0d0e8; }

            QPushButton#btnStop {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #b5301e, stop:1 #d44030);
            }
            QPushButton#btnStop:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #d44030, stop:1 #b5301e);
            }

            QPushButton#btnFolder {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0d8a6a, stop:1 #10a37f);
            }
            QPushButton#btnFolder:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #10a37f, stop:1 #0d8a6a);
            }

            QTableWidget {
                background-color: #0b1525;
                alternate-background-color: #0f1c30;
                color: #c8d4e8;
                border: 2px solid #162840;
                border-radius: 8px;
                gridline-color: transparent;
                font-size: 12px;
                selection-background-color: rgba(233,69,96,0.25);
                selection-color: #ffffff;
            }
            QTableWidget::item { padding: 5px 8px; }

            QHeaderView::section {
                background-color: #12203a;
                color: #6880a0;
                padding: 7px 8px;
                border: none;
                border-bottom: 2px solid #e94560;
                font-weight: bold; font-size: 11px;
            }

            QProgressBar {
                background-color: #101c32;
                border: 2px solid #1a2e50;
                border-radius: 7px;
                text-align: center;
                color: #c8d4e8; font-size: 12px; font-weight: bold;
                min-height: 20px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #e94560, stop:1 #ff6b81);
                border-radius: 5px;
            }

            QComboBox {
                background-color: #101c32;
                color: #c8d4e8;
                border: 2px solid #1a2e50;
                border-radius: 8px;
                padding: 7px 12px;
                font-size: 13px;
            }
            QComboBox:hover { border-color: #e94560; }
            QComboBox::drop-down { border: none; padding-right: 8px; }
            QComboBox QAbstractItemView {
                background-color: #101c32; color: #c8d4e8;
                selection-background-color: #e94560;
                border: 2px solid #1a2e50;
            }

            QTextEdit {
                background-color: #060c18;
                color: #50e8b4;
                border: 2px solid #162840;
                border-radius: 8px;
                font-family: "Cascadia Code", "Consolas", monospace;
                font-size: 11px;
                padding: 6px;
            }

            QCheckBox { color: #c8d4e8; font-size: 12px; }
            QCheckBox::indicator {
                width: 16px; height: 16px;
                border-radius: 3px;
                border: 2px solid #1a2e50;
                background-color: #101c32;
            }
            QCheckBox::indicator:checked {
                background-color: #e94560; border-color: #e94560;
            }

            QGroupBox {
                color: #6880a0;
                border: 2px solid #162840;
                border-radius: 10px;
                margin-top: 10px;
                padding: 14px 10px 8px 10px;
                font-weight: bold; font-size: 11px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; padding: 0 6px;
                color: #e94560;
            }

            QScrollBar:vertical {
                background: transparent; width: 6px;
            }
            QScrollBar::handle:vertical {
                background: #1a2e50; border-radius: 3px; min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: #e94560; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main = QVBoxLayout(central)
        main.setSpacing(10)
        main.setContentsMargins(22, 18, 22, 14)

        # ── Header ──
        title = QLabel("YT  DOWNLOADER")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #e94560; letter-spacing: 3px;")
        main.addWidget(title)

        sub = QLabel("Download YouTube Playlist & Video  —  MP3 / MP4")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #3e5070; font-size: 11px; margin-bottom: 4px;")
        main.addWidget(sub)

        # ── URL Bar ──
        url_row = QHBoxLayout()
        url_row.setSpacing(8)

        self.txt_url = QLineEdit()
        self.txt_url.setPlaceholderText("Paste link YouTube di sini ...")
        self.txt_url.returnPressed.connect(self.fetch_playlist)
        url_row.addWidget(self.txt_url)

        self.btn_fetch = QPushButton("GENERATE")
        self.btn_fetch.setObjectName("btnPrimary")
        self.btn_fetch.setCursor(Qt.PointingHandCursor)
        self.btn_fetch.setFixedWidth(130)
        self.btn_fetch.setFixedHeight(38)
        self.btn_fetch.clicked.connect(self.fetch_playlist)
        url_row.addWidget(self.btn_fetch)
        main.addLayout(url_row)

        # ── Format Cards ──
        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(10)

        self.card_mp3 = FormatCard("MP3", "MP3  —  Audio Only", "Download audio, convert ke .mp3", "#e94560")
        self.card_mp4 = FormatCard("MP4", "MP4  —  Video + Audio", "Download video lengkap .mp4", "#0ea5e9")
        self.card_mp3.set_selected(True)
        self.card_mp3.clicked.connect(lambda: self.set_format("mp3"))
        self.card_mp4.clicked.connect(lambda: self.set_format("mp4"))

        fmt_row.addWidget(self.card_mp3)
        fmt_row.addWidget(self.card_mp4)
        main.addLayout(fmt_row)

        # ── Settings ──
        settings_row = QHBoxLayout()
        settings_row.setSpacing(10)

        folder_group = QGroupBox("FOLDER OUTPUT")
        fg = QHBoxLayout(folder_group)
        self.txt_folder = QLineEdit()
        self.txt_folder.setText(str(Path.home() / "Music" / "YT_Downloads"))
        fg.addWidget(self.txt_folder)
        btn_browse = QPushButton("...")
        btn_browse.setObjectName("btnSecondary")
        btn_browse.setFixedSize(38, 34)
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self.browse_folder)
        fg.addWidget(btn_browse)
        settings_row.addWidget(folder_group, stretch=3)

        quality_group = QGroupBox("KUALITAS")
        qg = QHBoxLayout(quality_group)
        self.combo_mp3 = QComboBox()
        self.combo_mp3.addItems(["128 kbps", "192 kbps", "256 kbps", "320 kbps"])
        self.combo_mp3.setCurrentIndex(3)
        self.combo_mp4 = QComboBox()
        self.combo_mp4.addItems(["360p", "480p", "720p", "1080p", "4K (2160p)"])
        self.combo_mp4.setCurrentIndex(3)
        self.combo_mp4.hide()
        qg.addWidget(self.combo_mp3)
        qg.addWidget(self.combo_mp4)
        settings_row.addWidget(quality_group, stretch=1)
        main.addLayout(settings_row)

        # ── Table ──
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["", "#", "JUDUL VIDEO", "STATUS"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 32)
        self.table.setColumnWidth(1, 38)
        self.table.setColumnWidth(3, 130)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setShowGrid(False)
        main.addWidget(self.table)

        # ── Controls row ──
        ctrl = QHBoxLayout()
        ctrl.setSpacing(6)

        btn_all = QPushButton("Pilih Semua")
        btn_all.setObjectName("btnSecondary")
        btn_all.setCursor(Qt.PointingHandCursor)
        btn_all.setFixedWidth(100)
        btn_all.clicked.connect(lambda: self.toggle_all(True))
        ctrl.addWidget(btn_all)

        btn_none = QPushButton("Batal Semua")
        btn_none.setObjectName("btnSecondary")
        btn_none.setCursor(Qt.PointingHandCursor)
        btn_none.setFixedWidth(100)
        btn_none.clicked.connect(lambda: self.toggle_all(False))
        ctrl.addWidget(btn_none)

        ctrl.addStretch()

        self.lbl_count = QLabel("0 video")
        self.lbl_count.setStyleSheet("color: #3e5070; font-size: 12px;")
        ctrl.addWidget(self.lbl_count)

        self.lbl_badge = QLabel(" MP3 ")
        self.lbl_badge.setAlignment(Qt.AlignCenter)
        self.lbl_badge.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.lbl_badge.setFixedHeight(24)
        self.lbl_badge.setMinimumWidth(48)
        self.lbl_badge.setStyleSheet("""
            background-color: #e94560; color: white;
            border-radius: 5px; padding: 2px 10px;
        """)
        ctrl.addWidget(self.lbl_badge)
        main.addLayout(ctrl)

        # ── Progress ──
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setFormat("%v / %m selesai")
        main.addWidget(self.progress)

        # ── Log ──
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(95)
        self.log_box.setPlaceholderText("Log akan muncul di sini ...")
        main.addWidget(self.log_box)

        # ── Buttons ──
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_download = QPushButton("DOWNLOAD SEMUA")
        self.btn_download.setObjectName("btnPrimary")
        self.btn_download.setEnabled(False)
        self.btn_download.setFixedHeight(46)
        self.btn_download.setCursor(Qt.PointingHandCursor)
        self.btn_download.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.btn_download.clicked.connect(self.start_download)
        btn_row.addWidget(self.btn_download)

        self.btn_cancel = QPushButton("STOP")
        self.btn_cancel.setObjectName("btnStop")
        self.btn_cancel.setFixedHeight(46)
        self.btn_cancel.setFixedWidth(90)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel_download)
        btn_row.addWidget(self.btn_cancel)

        self.btn_open = QPushButton("BUKA FOLDER")
        self.btn_open.setObjectName("btnFolder")
        self.btn_open.setFixedHeight(46)
        self.btn_open.setFixedWidth(130)
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.clicked.connect(self.open_output_folder)
        btn_row.addWidget(self.btn_open)

        main.addLayout(btn_row)

        # ── Footer ──
        footer = QLabel("Made with love by Bang XD   |   Powered by yt-dlp + ffmpeg")
        footer.setAlignment(Qt.AlignCenter)
        footer.setStyleSheet("color: #1e3050; font-size: 10px; margin-top: 2px;")
        main.addWidget(footer)

    # ── Format switch ──
    def set_format(self, fmt):
        self.selected_format = fmt
        self.card_mp3.set_selected(fmt == "mp3")
        self.card_mp4.set_selected(fmt == "mp4")
        self.combo_mp3.setVisible(fmt == "mp3")
        self.combo_mp4.setVisible(fmt == "mp4")

        if fmt == "mp3":
            self.lbl_badge.setText(" MP3 ")
            self.lbl_badge.setStyleSheet("""
                background-color: #e94560; color: white;
                border-radius: 5px; padding: 2px 10px;
            """)
        else:
            self.lbl_badge.setText(" MP4 ")
            self.lbl_badge.setStyleSheet("""
                background-color: #0ea5e9; color: white;
                border-radius: 5px; padding: 2px 10px;
            """)

    # ── Actions ──
    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Pilih Folder Output")
        if folder:
            self.txt_folder.setText(folder)

    def toggle_all(self, checked):
        for row in range(self.table.rowCount()):
            cb = self.table.cellWidget(row, 0)
            if cb:
                cb.setChecked(checked)

    def fetch_playlist(self):
        url = self.txt_url.text().strip()
        if not url:
            QMessageBox.warning(self, "Kosong", "Masukkan URL playlist/video dulu!")
            return

        self.btn_fetch.setEnabled(False)
        self.btn_fetch.setText("LOADING...")
        self.table.setRowCount(0)
        self.entries = []
        self.log_box.append("[...] Mengambil info playlist...")

        self.fetch_worker = FetchWorker(url)
        self.fetch_worker.finished.connect(self.on_fetch_done)
        self.fetch_worker.error.connect(self.on_fetch_error)
        self.fetch_worker.start()

    def on_fetch_done(self, entries):
        self.entries = entries
        self.table.setRowCount(len(entries))

        for i, entry in enumerate(entries):
            cb = QCheckBox()
            cb.setChecked(True)
            cb.setStyleSheet("margin-left: 6px;")
            self.table.setCellWidget(i, 0, cb)

            no_item = QTableWidgetItem(str(entry['index']))
            no_item.setTextAlignment(Qt.AlignCenter)
            no_item.setFlags(no_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 1, no_item)

            title_item = QTableWidgetItem(entry['title'])
            title_item.setFlags(title_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 2, title_item)

            status_item = QTableWidgetItem("Menunggu")
            status_item.setTextAlignment(Qt.AlignCenter)
            status_item.setFlags(status_item.flags() & ~Qt.ItemIsEditable)
            status_item.setForeground(QColor("#3e5070"))
            self.table.setItem(i, 3, status_item)

        self.lbl_count.setText(f"{len(entries)} video")
        self.btn_fetch.setEnabled(True)
        self.btn_fetch.setText("GENERATE")
        self.btn_download.setEnabled(True)
        self.log_box.append(f"[OK] {len(entries)} video ditemukan. Siap download!")

    def on_fetch_error(self, msg):
        self.btn_fetch.setEnabled(True)
        self.btn_fetch.setText("GENERATE")
        self.log_box.append(f"[FAIL] {msg}")
        QMessageBox.critical(self, "Error", f"Gagal mengambil info:\n{msg}")

    def start_download(self):
        if not self.entries:
            return

        selected = []
        for i, entry in enumerate(self.entries):
            cb = self.table.cellWidget(i, 0)
            if cb and cb.isChecked():
                selected.append(entry)

        if not selected:
            QMessageBox.warning(self, "Kosong", "Pilih minimal 1 video!")
            return

        output_dir = self.txt_folder.text().strip()
        os.makedirs(output_dir, exist_ok=True)

        fmt = self.selected_format
        if fmt == "mp3":
            quality = self.combo_mp3.currentText().split()[0]
        else:
            q_text = self.combo_mp4.currentText()
            qmap = {"360p":"360","480p":"480","720p":"720","1080p":"1080","4K (2160p)":"2160"}
            quality = qmap.get(q_text, "1080")

        self.progress.setMaximum(len(selected))
        self.progress.setValue(0)
        self.btn_download.setEnabled(False)
        self.btn_fetch.setEnabled(False)
        self.btn_cancel.setEnabled(True)

        label = f"MP3 {quality}kbps" if fmt == "mp3" else f"MP4 {quality}p"
        self.log_box.append(f"\n[START] Download {len(selected)} video -> {label} ...")

        self._selected_map = []
        for i, entry in enumerate(self.entries):
            cb = self.table.cellWidget(i, 0)
            if cb and cb.isChecked():
                self._selected_map.append(i)

        self.download_worker = DownloadWorker(selected, output_dir, fmt, quality)
        self.download_worker.progress.connect(self.on_dl_progress)
        self.download_worker.log.connect(lambda msg: self.log_box.append(msg))
        self.download_worker.error.connect(lambda idx, msg: None)
        self.download_worker.finished.connect(self.on_dl_finished)
        self.download_worker.start()

    def on_dl_progress(self, idx, status):
        row = self._selected_map[idx] if idx < len(self._selected_map) else idx
        item = self.table.item(row, 3)
        if item:
            if status == "downloading":
                item.setText("Downloading...")
                item.setForeground(QColor("#f0c040"))
            elif status == "done":
                item.setText("Selesai")
                item.setForeground(QColor("#50e8b4"))
                self.progress.setValue(self.progress.value() + 1)
            elif status == "error":
                item.setText("Gagal")
                item.setForeground(QColor("#ff5555"))
                self.progress.setValue(self.progress.value() + 1)

    def on_dl_finished(self):
        self.btn_download.setEnabled(True)
        self.btn_fetch.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.log_box.append("\n[DONE] Semua download selesai!")
        QMessageBox.information(self, "Selesai", "Download selesai!\nCek folder output.")

    def cancel_download(self):
        if self.download_worker:
            self.download_worker.cancel()
            self.btn_cancel.setEnabled(False)

    def open_output_folder(self):
        folder = self.txt_folder.text().strip()
        if os.path.exists(folder):
            if sys.platform == 'win32':
                os.startfile(folder)
            elif sys.platform == 'darwin':
                os.system(f'open "{folder}"')
            else:
                os.system(f'xdg-open "{folder}"')
        else:
            QMessageBox.warning(self, "Folder", "Folder belum ada.")


# ─── Run ───
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 11))
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
