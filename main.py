#!/usr/bin/env python3
"""FluxGrab — Téléchargeur vidéo & audio pour Windows (PySide6 + yt-dlp).

Pages: Télécharger, Historique, Paramètres.
Téléchargements en arrière-plan (QThread), file d'attente parallèle, reprise,
playlists, sous-titres, extraction audio (ffmpeg détecté ou embarqué).
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from string import Template

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton,
    QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

import config
import downloader
from downloader import DownloadCancelled, DownloadEngine, QueueItem

APP_VERSION = "1.0.1"


def resource_path(*parts: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def human_size(num: float) -> str:
    n = float(num or 0)
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if n < 1024 or unit == "To":
            return f"{int(n)} o" if unit == "o" else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} To"


def human_speed(num: float) -> str:
    if not num or num <= 0:
        return ""
    return human_size(num) + "/s"


def human_eta(seconds) -> str:
    if seconds is None:
        return ""
    try:
        sec = int(seconds)
    except (TypeError, ValueError):
        return ""
    if sec < 0:
        return ""
    if sec < 60:
        return f"{sec} s"
    if sec < 3600:
        return f"{sec // 60} min {sec % 60:02d} s"
    return f"{sec // 3600} h {(sec % 3600) // 60:02d} min"


def human_duration(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return ""
    sec = int(seconds)
    return f"{sec // 60}:{sec % 60:02d}" if sec < 3600 else f"{sec // 3600}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


# --------------------------------------------------------------------------
# Workers
# --------------------------------------------------------------------------

class DownloadWorker(QThread):
    progress = Signal(int, float, int, int, float, float, str)
    finishedItem = Signal(int, str, str, str, str)  # id, state, title, filepath, error

    def __init__(self, item: QueueItem, cancel_event: threading.Event, parent=None):
        super().__init__(parent)
        self.item = item
        self.cancel_event = cancel_event
        self.engine = DownloadEngine()

    def run(self) -> None:
        def cb(pct, done, total, speed, eta, phase):
            self.progress.emit(self.item.id, pct, done, total, speed, float(eta or -1), phase)

        self.engine.download(self.item, self.cancel_event, on_progress=cb)
        self.finishedItem.emit(
            self.item.id, self.item.state, self.item.title, self.item.filepath, self.item.error
        )


class ProbeWorker(QThread):
    probed = Signal(int, str, str, float, int)

    def __init__(self, item_id: int, url: str, playlist: bool, parent=None):
        super().__init__(parent)
        self.item_id = item_id
        self.url = url
        self.playlist = playlist

    def run(self) -> None:
        try:
            info = DownloadEngine().probe(self.url, self.playlist)
            self.probed.emit(
                self.item_id, info.get("title", ""), info.get("uploader", ""),
                float(info.get("duration", 0.0)), int(info.get("count", 1)),
            )
        except Exception:
            pass


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FluxGrab — Téléchargeur vidéo & audio")
        self.resize(1320, 860)
        self.setMinimumSize(1080, 700)
        icon = resource_path("assets", "icon.ico")
        if os.path.isfile(icon):
            self.setWindowIcon(QIcon(icon))

        self.settings = config.load()
        self.items: dict[int, QueueItem] = {}
        self.item_order: list[int] = []
        self.workers: dict[int, DownloadWorker] = {}
        self.cancels: dict[int, threading.Event] = {}
        self.probes: dict[int, ProbeWorker] = {}
        self.row_by_id: dict[int, int] = {}
        self.next_id = 1
        self.ffmpeg = downloader.ffmpeg_path()
        self.current_theme = self.settings.get("theme", "light")

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        content = QWidget()
        content.setObjectName("content")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(26, 22, 26, 18)
        content_layout.setSpacing(14)
        self.stack = QStackedWidget()
        self.page_download = self._build_download_page()
        self.page_history = self._build_history_page()
        self.page_settings = self._build_settings_page()
        self.stack.addWidget(self.page_download)
        self.stack.addWidget(self.page_history)
        self.stack.addWidget(self.page_settings)
        content_layout.addWidget(self.stack, 1)
        content_layout.addWidget(self._build_footer())
        root.addWidget(content, 1)
        self.setCentralWidget(central)

        self.nav_buttons[0].setChecked(True)
        self.apply_theme(self.current_theme)
        self._refresh_history_table()
        self._update_stats()
        self._update_global_status()
        # Heal leftovers from older versions (*.part / *.ytdl sitting beside the videos).
        out_dir = self.dir_edit.text().strip() or config.default_download_dir()
        self.cleaned_partials = downloader.cleanup_legacy_partials(out_dir)
        if self.cleaned_partials:
            self.global_status.setText(
                f"{self.cleaned_partials} fichier(s) temporaire(s) .part nettoyé(s) dans le dossier."
            )

    # ---- sidebar ----
    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(232)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 18)
        side.setSpacing(6)

        logo = QLabel("FLUX\nGRAB")
        logo.setObjectName("logo")
        side.addWidget(logo)
        tag = QLabel("Téléchargeur vidéo & audio")
        tag.setObjectName("tagline")
        side.addWidget(tag)
        side.addSpacing(16)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for index, label in enumerate(("Télécharger", "Historique", "Paramètres")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setObjectName("navBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=index: self.switch_page(i))
            self.nav_group.addButton(btn, index)
            self.nav_buttons.append(btn)
            side.addWidget(btn)
        side.addStretch(1)

        stats_box = QFrame()
        stats_box.setObjectName("statsBox")
        stats_layout = QVBoxLayout(stats_box)
        stats_layout.setContentsMargins(12, 10, 12, 10)
        stats_layout.setSpacing(4)
        cap = QLabel("FILE D'ATTENTE")
        cap.setObjectName("statsCaption")
        stats_layout.addWidget(cap)
        self.stats_label = QLabel("0 en attente · 0 terminé")
        self.stats_label.setObjectName("statsValue")
        self.stats_label.setWordWrap(True)
        stats_layout.addWidget(self.stats_label)
        side.addWidget(stats_box)

        self.theme_btn = QPushButton("")
        self.theme_btn.setObjectName("ghost")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self._toggle_theme)
        side.addWidget(self.theme_btn)

        open_dir = QPushButton("Ouvrir le dossier")
        open_dir.setObjectName("ghost")
        open_dir.setCursor(Qt.PointingHandCursor)
        open_dir.clicked.connect(self._open_output_dir)
        side.addWidget(open_dir)
        return sidebar

    # ---- download page ----
    def _build_download_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("Télécharger")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Collez une ou plusieurs URL (YouTube, TikTok, Instagram, X, Vimeo, SoundCloud, Twitch…)")
        subtitle.setObjectName("pageSub")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        head.addLayout(titles)
        head.addStretch(1)
        layout.addLayout(head)

        url_card = QFrame()
        url_card.setObjectName("card")
        url_box = QVBoxLayout(url_card)
        url_box.setContentsMargins(16, 12, 16, 12)
        url_box.setSpacing(8)
        self.url_edit = QPlainTextEdit()
        self.url_edit.setObjectName("urlEdit")
        self.url_edit.setPlaceholderText("https://www.youtube.com/watch?v=…\nhttps://www.tiktok.com/@compte/video/…")
        self.url_edit.setFixedHeight(82)
        url_box.addWidget(self.url_edit)
        url_actions = QHBoxLayout()
        url_actions.setSpacing(8)
        paste_btn = QPushButton("Coller")
        paste_btn.setObjectName("ghost")
        paste_btn.clicked.connect(self._paste_urls)
        url_actions.addWidget(paste_btn)
        clear_btn = QPushButton("Effacer")
        clear_btn.setObjectName("ghost")
        clear_btn.clicked.connect(self.url_edit.clear)
        url_actions.addWidget(clear_btn)
        url_actions.addStretch(1)
        self.add_btn = QPushButton("Ajouter à la file")
        self.add_btn.setObjectName("primary")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_from_input)
        url_actions.addWidget(self.add_btn)
        url_box.addLayout(url_actions)
        layout.addWidget(url_card)

        opt_card = QFrame()
        opt_card.setObjectName("card")
        opt_box = QVBoxLayout(opt_card)
        opt_box.setContentsMargins(16, 12, 16, 12)
        opt_box.setSpacing(10)
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.addWidget(QLabel("Format :"))
        self.format_combo = QComboBox()
        for key, spec in downloader.FORMATS.items():
            label = spec[0]
            if key == "mp3" and not self.ffmpeg:
                label += " (ffmpeg requis)"
            self.format_combo.addItem(label, key)
        idx = self.format_combo.findData(self.settings.get("format", config.DEFAULT_FORMAT))
        self.format_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.format_combo.currentIndexChanged.connect(self._save_options)
        row1.addWidget(self.format_combo, 1)
        row1.addSpacing(10)
        row1.addWidget(QLabel("Destination :"))
        self.dir_edit = QLineEdit(self.settings.get("output_dir", config.default_download_dir()))
        self.dir_edit.setObjectName("pathEdit")
        self.dir_edit.editingFinished.connect(self._save_options)
        row1.addWidget(self.dir_edit, 2)
        browse = QPushButton("Parcourir…")
        browse.setObjectName("ghost")
        browse.clicked.connect(self._browse_dir)
        row1.addWidget(browse)
        opt_box.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(16)
        self.playlist_chk = QCheckBox("Télécharger toute la playlist / chaîne")
        self.playlist_chk.setChecked(bool(self.settings.get("playlist", False)))
        self.playlist_chk.toggled.connect(self._save_options)
        row2.addWidget(self.playlist_chk)
        self.subs_chk = QCheckBox("Sous-titres FR / EN (.vtt)")
        self.subs_chk.setChecked(bool(self.settings.get("subtitles", False)))
        self.subs_chk.toggled.connect(self._save_options)
        row2.addWidget(self.subs_chk)
        row2.addStretch(1)
        self.ffmpeg_badge = QLabel("✓ ffmpeg prêt" if self.ffmpeg else "⚠ ffmpeg absent — MP3 et fusion indisponibles")
        self.ffmpeg_badge.setObjectName("tag" if self.ffmpeg else "warnTag")
        row2.addWidget(self.ffmpeg_badge)
        opt_box.addLayout(row2)
        layout.addWidget(opt_card)

        queue_card = QFrame()
        queue_card.setObjectName("card")
        queue_box = QVBoxLayout(queue_card)
        queue_box.setContentsMargins(16, 12, 16, 12)
        queue_box.setSpacing(8)
        qhead = QHBoxLayout()
        qtitle = QLabel("File d'attente")
        qtitle.setObjectName("cardTitle")
        qhead.addWidget(qtitle)
        qhead.addStretch(1)
        self.queue_count = QLabel("0 élément")
        self.queue_count.setObjectName("tag")
        qhead.addWidget(self.queue_count)
        queue_box.addLayout(qhead)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["#", "Titre", "Source", "Format", "Progression", "Vitesse / ETA", "Taille", "État"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        self.table.doubleClicked.connect(lambda _i: self._open_selected())
        queue_box.addWidget(self.table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.start_btn = QPushButton("▶  Démarrer")
        self.start_btn.setObjectName("primary")
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self.start_queue)
        actions.addWidget(self.start_btn)
        self.cancel_btn = QPushButton("Annuler la sélection")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.clicked.connect(self._cancel_selected)
        actions.addWidget(self.cancel_btn)
        remove_btn = QPushButton("Retirer")
        remove_btn.setObjectName("ghost")
        remove_btn.clicked.connect(self._remove_selected)
        actions.addWidget(remove_btn)
        clear_done = QPushButton("Vider les terminés")
        clear_done.setObjectName("ghost")
        clear_done.clicked.connect(self._clear_finished)
        actions.addWidget(clear_done)
        actions.addStretch(1)
        open_file_btn = QPushButton("Ouvrir le fichier")
        open_file_btn.setObjectName("ghost")
        open_file_btn.clicked.connect(self._open_selected)
        actions.addWidget(open_file_btn)
        queue_box.addLayout(actions)

        global_row = QHBoxLayout()
        global_row.setSpacing(10)
        self.global_bar = QProgressBar()
        self.global_bar.setRange(0, 100)
        self.global_bar.setValue(0)
        self.global_bar.setTextVisible(False)
        self.global_bar.setFixedHeight(8)
        global_row.addWidget(self.global_bar, 1)
        self.global_status = QLabel("Prêt.")
        self.global_status.setObjectName("statusLine")
        self.global_status.setMinimumWidth(280)
        global_row.addWidget(self.global_status)
        queue_box.addLayout(global_row)
        layout.addWidget(queue_card, 1)
        return page

    # ---- history page ----
    def _build_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        title = QLabel("Historique")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        subtitle = QLabel("Vos téléchargements terminés, conservés localement.")
        subtitle.setObjectName("pageSub")
        layout.addWidget(subtitle)

        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(8)
        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["Date", "Titre", "Source", "Format", "Dossier"])
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setShowGrid(False)
        header = self.history_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        self.history_table.doubleClicked.connect(lambda _i: self._open_history_item())
        box.addWidget(self.history_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        open_item = QPushButton("Ouvrir le fichier")
        open_item.setObjectName("primary")
        open_item.clicked.connect(self._open_history_item)
        actions.addWidget(open_item)
        open_folder = QPushButton("Ouvrir le dossier")
        open_folder.setObjectName("ghost")
        open_folder.clicked.connect(self._open_history_folder)
        actions.addWidget(open_folder)
        retry = QPushButton("Remettre dans la file")
        retry.setObjectName("ghost")
        retry.clicked.connect(self._requeue_history_item)
        actions.addWidget(retry)
        actions.addStretch(1)
        clear = QPushButton("Effacer l'historique")
        clear.setObjectName("danger")
        clear.clicked.connect(self._clear_history)
        actions.addWidget(clear)
        box.addLayout(actions)
        layout.addWidget(card, 1)
        return page

    # ---- settings page ----
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        title = QLabel("Paramètres")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        subtitle = QLabel("Apparence, dossier par défaut et téléchargements simultanés.")
        subtitle.setObjectName("pageSub")
        layout.addWidget(subtitle)

        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(12)

        theme_row = QHBoxLayout()
        theme_cap = QLabel("Apparence :")
        theme_cap.setObjectName("cardTitle")
        theme_row.addWidget(theme_cap)
        self.radio_light = QRadioButton("Clair")
        self.radio_dark = QRadioButton("Sombre")
        self.theme_group = QButtonGroup(self)
        self.theme_group.addButton(self.radio_light)
        self.theme_group.addButton(self.radio_dark)
        if self.current_theme == "dark":
            self.radio_dark.setChecked(True)
        else:
            self.radio_light.setChecked(True)
        theme_row.addWidget(self.radio_light)
        theme_row.addWidget(self.radio_dark)
        theme_row.addStretch(1)
        box.addLayout(theme_row)

        dir_row = QHBoxLayout()
        dir_row.addWidget(QLabel("Dossier de destination :"))
        self.settings_dir_edit = QLineEdit(self.dir_edit.text())
        self.settings_dir_edit.setObjectName("pathEdit")
        dir_row.addWidget(self.settings_dir_edit, 1)
        s_browse = QPushButton("Parcourir…")
        s_browse.setObjectName("ghost")
        s_browse.clicked.connect(self._browse_settings_dir)
        dir_row.addWidget(s_browse)
        box.addLayout(dir_row)

        conc_row = QHBoxLayout()
        conc_row.addWidget(QLabel("Téléchargements simultanés :"))
        self.conc_spin = QSpinBox()
        self.conc_spin.setRange(1, 4)
        self.conc_spin.setValue(int(self.settings.get("concurrency", 2)))
        conc_row.addWidget(self.conc_spin)
        conc_note = QLabel("(1 à 4 — 2 recommandé)")
        conc_note.setObjectName("cardDetail")
        conc_row.addWidget(conc_note)
        conc_row.addStretch(1)
        box.addLayout(conc_row)

        ff_box = QFrame()
        ff_box.setObjectName("statTile")
        ff_layout = QVBoxLayout(ff_box)
        ff_layout.setContentsMargins(12, 10, 12, 10)
        ff_layout.setSpacing(4)
        ff_cap = QLabel("MOTEUR FFMPEG (FUSION VIDÉO + AUDIO, MP3)")
        ff_cap.setObjectName("statCaption")
        ff_layout.addWidget(ff_cap)
        if self.ffmpeg:
            ff_val = QLabel(f"✓ Détecté : {self.ffmpeg}")
            ff_val.setObjectName("okLine")
        else:
            ff_val = QLabel("⚠ Non détecté — les téléchargements utilisent le meilleur format combiné disponible. "
                            "Installez ffmpeg ou placez ffmpeg.exe à côté de l'application pour activer MP3 et la fusion.")
            ff_val.setObjectName("warnLine")
        ff_val.setWordWrap(True)
        ff_layout.addWidget(ff_val)
        box.addWidget(ff_box)

        save_row = QHBoxLayout()
        save_row.addStretch(1)
        self.save_btn = QPushButton("Enregistrer les paramètres")
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self._save_settings_page)
        save_row.addWidget(self.save_btn)
        box.addLayout(save_row)
        box.addStretch(1)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    # ---- footer ----
    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("footerBar")
        row = QHBoxLayout(footer)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(10)
        shield = QLabel("✓  SANS VIRUS")
        shield.setObjectName("shieldBadge")
        row.addWidget(shield)
        note = QLabel("Téléchargement 100 % local — aucune donnée envoyée à l'éditeur, aucun composant publicitaire.")
        note.setObjectName("footerNote")
        row.addWidget(note)
        row.addStretch(1)
        credit = QLabel("Créé par Sam Web Business Services (SWBS)")
        credit.setObjectName("creditLabel")
        row.addWidget(credit)
        return footer

    # ---- theme ----
    def apply_theme(self, theme: str) -> None:
        self.current_theme = theme
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(theme == "dark"))
        self.theme_btn.setText("Passer en clair" if theme == "dark" else "Passer en sombre")
        self._recolor_states()

    def _toggle_theme(self) -> None:
        new_theme = "light" if self.current_theme == "dark" else "dark"
        self.settings["theme"] = new_theme
        self.apply_theme(new_theme)
        self._save()
        if new_theme == "dark":
            self.radio_dark.setChecked(True)
        else:
            self.radio_light.setChecked(True)

    def _recolor_states(self) -> None:
        dark = self.current_theme == "dark"
        colors = {
            "done": "#2f8f00" if not dark else "#b8ff3c",
            "error": "#c62839" if not dark else "#ff9caa",
            "running": "#b3173a" if not dark else "#4cd8ff",
            "processing": "#b06d00" if not dark else "#ffb84d",
            "canceled": "#8a6a6e" if not dark else "#8194ab",
            "queued": "#8a6a6e" if not dark else "#93a6bc",
        }
        for item_id, row in self.row_by_id.items():
            item = self.items.get(item_id)
            if not item:
                continue
            state_item = self.table.item(row, 7)
            if state_item is not None:
                key = item.state if item.state in colors else "queued"
                state_item.setForeground(QColor(colors[key]))

    # ---- config ----
    def _save(self) -> None:
        self.settings["output_dir"] = self.dir_edit.text().strip() or config.default_download_dir()
        self.settings["format"] = self.format_combo.currentData() or config.DEFAULT_FORMAT
        self.settings["playlist"] = self.playlist_chk.isChecked()
        self.settings["subtitles"] = self.subs_chk.isChecked()
        config.save(self.settings)

    def _save_options(self, *_args) -> None:
        self._save()

    def _save_settings_page(self) -> None:
        self.settings["theme"] = "dark" if self.radio_dark.isChecked() else "light"
        out = self.settings_dir_edit.text().strip() or config.default_download_dir()
        self.settings["output_dir"] = out
        self.dir_edit.setText(out)
        self.settings["concurrency"] = int(self.conc_spin.value())
        self.apply_theme(self.settings["theme"])
        config.save(self.settings)
        self.statusBar().showMessage("Paramètres enregistrés.", 4000)

    # ---- navigation ----
    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        if index == 1:
            self._refresh_history_table()

    # ---- URL input ----
    def _paste_urls(self) -> None:
        clipboard = QGuiApplication.clipboard()
        text = clipboard.text() if clipboard else ""
        if text.strip():
            current = self.url_edit.toPlainText().strip()
            self.url_edit.setPlainText((current + "\n" if current else "") + text.strip())

    def _add_from_input(self) -> None:
        text = self.url_edit.toPlainText().strip()
        if not text:
            return
        added = self._enqueue_text(text)
        if added:
            self.url_edit.clear()
            self.global_status.setText(f"{added} lien(s) ajouté(s) à la file.")
            self._update_global_status()
        else:
            self.global_status.setText("Aucune URL valide trouvée.")

    def _extract_urls(self, text: str) -> list[str]:
        urls: list[str] = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("http://") or line.startswith("https://"):
                urls.append(line)
        return urls

    def _enqueue_text(self, text: str) -> int:
        urls = self._extract_urls(text)
        for url in urls:
            self._enqueue_url(url)
        return len(urls)

    def _enqueue_url(self, url: str) -> QueueItem:
        item = QueueItem(
            id=self.next_id,
            url=url,
            fmt_key=self.format_combo.currentData() or config.DEFAULT_FORMAT,
            out_dir=self.dir_edit.text().strip() or config.default_download_dir(),
            playlist=self.playlist_chk.isChecked(),
            subtitles=self.subs_chk.isChecked(),
            title=url,
            site=downloader.site_label(url),
        )
        self.next_id += 1
        self.items[item.id] = item
        self.item_order.append(item.id)
        self._insert_row(item)
        self._update_stats()
        self._update_global_status()
        if getattr(self, "probe_enabled", True):
            self._start_probe(item)
        return item

    def _start_probe(self, item: QueueItem) -> None:
        worker = ProbeWorker(item.id, item.url, item.playlist, self)
        worker.probed.connect(self._on_probed)
        worker.finished.connect(lambda _id=item.id: self._cleanup_probe(_id))
        self.probes[item.id] = worker
        worker.start()

    def _cleanup_probe(self, item_id: int) -> None:
        worker = self.probes.pop(item_id, None)
        if worker is not None:
            worker.wait(100)
            worker.deleteLater()

    def _on_probed(self, item_id: int, title: str, uploader: str, duration: float, count: int) -> None:
        item = self.items.get(item_id)
        if not item or not title:
            return
        item.title = title
        item.uploader = uploader
        item.duration = duration
        if count > 1 and not item.playlist:
            item.title = f"{title} ({count} éléments)"
        row = self.row_by_id.get(item_id)
        if row is not None:
            title_item = self.table.item(row, 1)
            if title_item is not None:
                title_item.setText(item.title)
                tip = item.title
                if uploader:
                    tip += f"\nPar : {uploader}"
                if duration:
                    tip += f"\nDurée : {human_duration(duration)}"
                title_item.setToolTip(tip)

    # ---- table rows ----
    def _insert_row(self, item: QueueItem) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.row_by_id[item.id] = row
        values = [
            str(len(self.item_order)),
            item.title,
            item.site,
            downloader.FORMATS.get(item.fmt_key, downloader.FORMATS["best"])[0],
            "0 %",
            "",
            "",
            "En attente",
        ]
        for col, value in enumerate(values):
            cell = QTableWidgetItem(value)
            if col == 0:
                cell.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, col, cell)
        self.table.item(row, 1).setToolTip(item.url)
        self._recolor_row(item)

    def _recolor_row(self, item: QueueItem) -> None:
        self._recolor_states()

    def _refresh_numbers(self) -> None:
        for index, item_id in enumerate(self.item_order, start=1):
            row = self.row_by_id.get(item_id)
            if row is not None:
                cell = self.table.item(row, 0)
                if cell is not None:
                    cell.setText(str(index))

    def _rebuild_rows(self) -> None:
        self.table.setRowCount(0)
        self.row_by_id.clear()
        for item_id in self.item_order:
            item = self.items.get(item_id)
            if item is None:
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.row_by_id[item_id] = row
            fmt_label = downloader.FORMATS.get(item.fmt_key, downloader.FORMATS["best"])[0]
            state_label = {
                "queued": "En attente", "probing": "Analyse…", "running": "Téléchargement",
                "processing": "Traitement", "done": "Terminé", "error": "Erreur", "canceled": "Annulé",
            }.get(item.state, item.state)
            values = [
                str(self.item_order.index(item_id) + 1),
                item.title,
                item.site,
                fmt_label,
                f"{item.percent:.1f} %",
                self._speed_text(item),
                human_size(item.total) if item.total else "",
                state_label,
            ]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if col == 0:
                    cell.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, col, cell)
            self.table.item(row, 1).setToolTip(item.url if not item.error else f"{item.url}\n{item.error}")
        self._recolor_states()

    def _speed_text(self, item: QueueItem) -> str:
        if item.state == "running":
            parts = []
            if item.speed:
                parts.append(human_speed(item.speed))
            if item.eta is not None and item.eta >= 0:
                parts.append(human_eta(item.eta))
            return " · ".join(parts)
        return ""

    def _selected_ids(self) -> list[int]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        result: list[int] = []
        for item_id, row in self.row_by_id.items():
            if row in rows:
                result.append(item_id)
        return result

    def _update_stats(self) -> None:
        queued = sum(1 for i in self.items.values() if i.state == "queued")
        running = sum(1 for i in self.items.values() if i.state in ("running", "processing"))
        done = sum(1 for i in self.items.values() if i.state == "done")
        self.stats_label.setText(f"{queued} en attente · {running} en cours · {done} terminé(s)")
        total = len(self.item_order)
        self.queue_count.setText(f"{total} élément" + ("s" if total != 1 else ""))
        self.start_btn.setEnabled(any(i.state == "queued" for i in self.items.values()))

    def _update_global_status(self) -> None:
        active = [i for i in self.items.values() if i.state in ("running", "processing")]
        if active:
            pct = sum(i.percent for i in active) / len(active)
            self.global_bar.setValue(int(pct))
            speeds = sum(i.speed for i in active)
            parts = [f"{len(active)} téléchargement(s) en cours"]
            if speeds:
                parts.append(human_speed(speeds))
            self.global_status.setText(" · ".join(parts))
        else:
            queued = sum(1 for i in self.items.values() if i.state == "queued")
            done = sum(1 for i in self.items.values() if i.state == "done")
            errors = sum(1 for i in self.items.values() if i.state == "error")
            if queued:
                self.global_status.setText(f"{queued} en attente — cliquez sur Démarrer.")
                self.global_bar.setValue(0)
            elif done or errors:
                self.global_status.setText(f"Terminé : {done} réussi(s)" + (f", {errors} erreur(s)" if errors else "") + ".")
                self.global_bar.setValue(100 if not errors else 0)
            else:
                self.global_status.setText("Prêt.")
                self.global_bar.setValue(0)

    # ---- queue control ----
    def start_queue(self) -> None:
        self._launch_more()

    def _launch_more(self) -> None:
        limit = int(self.settings.get("concurrency", 2))
        while len(self.workers) < limit:
            next_item = None
            for item_id in self.item_order:
                item = self.items[item_id]
                if item.state == "queued" and item_id not in self.workers:
                    next_item = item
                    break
            if next_item is None:
                break
            self._start_worker(next_item)
        self._update_stats()
        self._update_global_status()

    def _start_worker(self, item: QueueItem) -> None:
        item.state = "running"
        item.error = ""
        item.percent = 0.0
        item.phase = "Démarrage…"
        cancel = threading.Event()
        worker = DownloadWorker(item, cancel, self)
        worker.progress.connect(self._on_progress)
        worker.finishedItem.connect(self._on_finished)
        worker.finished.connect(lambda _id=item.id: self._cleanup_worker(_id))
        self.cancels[item.id] = cancel
        self.workers[item.id] = worker
        row = self.row_by_id.get(item.id)
        if row is not None:
            state_cell = self.table.item(row, 7)
            if state_cell is not None:
                state_cell.setText("Téléchargement")
            self.table.item(row, 4).setText("0 %")
        self._recolor_states()
        worker.start()

    def _cleanup_worker(self, item_id: int) -> None:
        worker = self.workers.pop(item_id, None)
        self.cancels.pop(item_id, None)
        if worker is not None:
            worker.wait(200)
            worker.deleteLater()
        QTimer.singleShot(0, self._after_worker)

    def _after_worker(self) -> None:
        self._update_stats()
        self._update_global_status()
        if any(i.state == "queued" for i in self.items.values()):
            self._launch_more()

    def _on_progress(self, item_id: int, pct: float, done: int, total: int, speed: float, eta: float, phase: str) -> None:
        item = self.items.get(item_id)
        row = self.row_by_id.get(item_id)
        if not item or row is None:
            return
        item.percent = pct
        item.downloaded = done
        item.total = total
        item.speed = speed
        item.eta = None if eta < 0 else eta
        if phase:
            item.phase = phase
        if item.state == "running" and phase.startswith("Traitement"):
            item.state = "processing"
        pct_cell = self.table.item(row, 4)
        if pct_cell is not None:
            pct_cell.setText(f"{pct:.1f} %")
        speed_cell = self.table.item(row, 5)
        if speed_cell is not None:
            speed_cell.setText(self._speed_text(item))
        size_cell = self.table.item(row, 6)
        if size_cell is not None and total:
            size_cell.setText(human_size(total))
        state_cell = self.table.item(row, 7)
        if state_cell is not None:
            state_cell.setText("Traitement" if item.state == "processing" else (phase or "Téléchargement"))
        self._update_global_status()

    def _on_finished(self, item_id: int, state: str, title: str, filepath: str, error: str) -> None:
        item = self.items.get(item_id)
        row = self.row_by_id.get(item_id)
        if not item or row is None:
            return
        item.state = state
        item.title = title or item.title
        item.filepath = filepath
        item.error = error
        labels = {"done": "Terminé", "error": "Erreur", "canceled": "Annulé"}
        if row is not None:
            self.table.item(row, 1).setText(item.title)
            if state == "done":
                self.table.item(row, 4).setText("100 %")
            self.table.item(row, 5).setText("")
            state_cell = self.table.item(row, 7)
            state_cell.setText(labels.get(state, state))
            if state == "error":
                self.table.item(row, 1).setToolTip(f"{item.url}\n{item.error}")
                state_cell.setToolTip(item.error)
            elif state == "canceled":
                state_cell.setToolTip("Téléchargement annulé")
        if state == "done":
            self._add_history(item)
        self._recolor_states()
        self._update_stats()
        self._update_global_status()

    def _cancel_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        for item_id in ids:
            item = self.items.get(item_id)
            if item is None:
                continue
            if item_id in self.workers:
                cancel = self.cancels.get(item_id)
                if cancel:
                    cancel.set()
                row = self.row_by_id.get(item_id)
                if row is not None:
                    self.table.item(row, 7).setText("Annulation…")
            elif item.state == "queued":
                item.state = "canceled"
                row = self.row_by_id.get(item_id)
                if row is not None:
                    self.table.item(row, 7).setText("Annulé")
        self._recolor_states()
        self._update_stats()
        self._update_global_status()

    def _remove_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        running = [i for i in ids if i in self.workers]
        if running:
            QMessageBox.information(self, "FluxGrab", "Annulez d'abord les téléchargements en cours avant de les retirer.")
        for item_id in ids:
            if item_id in self.workers:
                continue
            probe = self.probes.pop(item_id, None)
            if probe is not None:
                probe.wait(100)
            self.items.pop(item_id, None)
            if item_id in self.item_order:
                self.item_order.remove(item_id)
        self._rebuild_rows()
        self._update_stats()
        self._update_global_status()

    def _clear_finished(self) -> None:
        removable = [i for i, it in self.items.items() if it.state in ("done", "error", "canceled") and i not in self.workers]
        for item_id in removable:
            self.items.pop(item_id, None)
            if item_id in self.item_order:
                self.item_order.remove(item_id)
        self._rebuild_rows()
        self._update_stats()
        self._update_global_status()

    # ---- open helpers ----
    def _open_path(self, path: str) -> None:
        if not path:
            return
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except OSError:
            try:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            except OSError:
                pass

    def _open_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        item = self.items.get(ids[-1])
        if item is None:
            return
        if item.state == "done":
            self._open_path(item.filepath)
        else:
            self._open_path(item.out_dir)

    def _open_output_dir(self) -> None:
        out = self.dir_edit.text().strip() or config.default_download_dir()
        os.makedirs(out, exist_ok=True)
        self._open_path(out)

    def _browse_dir(self) -> None:
        start = self.dir_edit.text().strip() or config.default_download_dir()
        path = QFileDialog.getExistingDirectory(self, "Dossier de destination", start)
        if path:
            self.dir_edit.setText(path)
            self._save()

    def _browse_settings_dir(self) -> None:
        start = self.settings_dir_edit.text().strip() or config.default_download_dir()
        path = QFileDialog.getExistingDirectory(self, "Dossier par défaut", start)
        if path:
            self.settings_dir_edit.setText(path)

    # ---- history ----
    def _add_history(self, item: QueueItem) -> None:
        entry = {
            "finished_at": time.time(),
            "title": item.title,
            "url": item.url,
            "site": item.site,
            "format": downloader.FORMATS.get(item.fmt_key, downloader.FORMATS["best"])[0],
            "filepath": item.filepath,
            "out_dir": item.out_dir,
        }
        history = self.settings.setdefault("history", [])
        history.append(entry)
        config.save(self.settings)
        if self.stack.currentIndex() == 1:
            self._refresh_history_table()

    def _history_entry(self) -> dict | None:
        rows = sorted({index.row() for index in self.history_table.selectionModel().selectedRows()})
        history = self.settings.get("history", [])
        if not rows:
            return None
        index = len(history) - 1 - rows[-1]
        if 0 <= index < len(history):
            return history[index]
        return None

    def _refresh_history_table(self) -> None:
        history = list(self.settings.get("history", []))
        self.history_table.setRowCount(0)
        for entry in reversed(history):
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            try:
                stamp = datetime.fromtimestamp(float(entry.get("finished_at", 0))).strftime("%d/%m/%Y %H:%M")
            except (TypeError, ValueError, OSError):
                stamp = "—"
            values = [
                stamp,
                str(entry.get("title", "")),
                str(entry.get("site", "")),
                str(entry.get("format", "")),
                str(entry.get("out_dir", "")),
            ]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if col == 1:
                    cell.setToolTip(str(entry.get("filepath", "")) or str(entry.get("url", "")))
                self.history_table.setItem(row, col, cell)

    def _open_history_item(self) -> None:
        entry = self._history_entry()
        if entry:
            self._open_path(str(entry.get("filepath", "")))

    def _open_history_folder(self) -> None:
        entry = self._history_entry()
        if entry:
            self._open_path(str(entry.get("out_dir", "")))

    def _requeue_history_item(self) -> None:
        entry = self._history_entry()
        if not entry:
            return
        url = str(entry.get("url", ""))
        if not url:
            return
        item = self._enqueue_url(url)
        row = self.row_by_id.get(item.id)
        if row is not None:
            self.table.scrollToItem(self.table.item(row, 0))
        self.switch_page(0)
        self._save()

    def _clear_history(self) -> None:
        if not self.settings.get("history"):
            return
        answer = QMessageBox.question(
            self, "FluxGrab", "Effacer tout l'historique des téléchargements ?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.settings["history"] = []
            config.save(self.settings)
            self._refresh_history_table()

    # ---- report / history export ----
    def closeEvent(self, event) -> None:
        self._save()
        for cancel in list(self.cancels.values()):
            cancel.set()
        for worker in list(self.workers.values()):
            worker.wait(3000)
        for probe in list(self.probes.values()):
            probe.wait(800)
        super().closeEvent(event)


# --------------------------------------------------------------------------
# Stylesheet
# --------------------------------------------------------------------------

_CSS_TEMPLATE = """
* { font-family: "Segoe UI", system-ui, sans-serif; }
QMainWindow, QWidget { background: $bg; color: $text; font-size: 13px; }
QLabel { background: transparent; }
#sidebar { background: $sidebar; border-right: 1px solid $border; }
#content { background: $bg; }
#logo { font-size: 21px; font-weight: 900; letter-spacing: 3px; color: $text; }
#tagline { font-size: 11px; color: $muted; letter-spacing: 0.4px; }
#navBtn {
  text-align: left; padding: 11px 12px; border: none; border-radius: 9px;
  background: transparent; color: $nav_text; font-weight: 600; font-size: 13px;
}
#navBtn:hover { background: $hover_bg; color: $text; }
#navBtn:checked { background: $accent_bg; color: $accent; border-left: 3px solid $accent; padding-left: 9px; }
#statsBox { background: $accent_bg_soft; border: 1px solid $accent_border; border-radius: 12px; }
#statsCaption { font-size: 9px; letter-spacing: 1.2px; color: $muted; font-weight: 700; }
#statsValue { font-size: 12px; font-weight: 700; color: $accent; }
#pageTitle { font-size: 24px; font-weight: 800; letter-spacing: 0.3px; }
#pageSub { font-size: 12.5px; color: $muted; }
#card { background: $card; border: 1px solid $border; border-radius: 14px; }
#cardTitle { font-size: 15px; font-weight: 700; }
#cardDetail { color: $muted; font-size: 12px; }
#tag {
  font-family: Consolas, monospace; font-size: 10.5px; color: $muted;
  border: 1px solid $border_strong; border-radius: 999px; padding: 4px 9px;
}
#warnTag {
  font-family: Consolas, monospace; font-size: 10.5px; color: $warn_text;
  border: 1px solid $warn_border; border-radius: 999px; padding: 4px 9px;
  background: $warn_bg;
}
QPushButton {
  background: $btn_bg; color: $text; border: 1px solid $border_strong;
  border-radius: 9px; padding: 8px 13px; font-weight: 600;
}
QPushButton:hover { background: $btn_hover; border-color: $border_hover; }
QPushButton:disabled { color: $disabled; background: $btn_disabled; border-color: $border; }
#primary { background: $accent; color: $accent_text; border: none; font-weight: 800; }
#primary:hover { background: $accent_hover; }
#primary:disabled { background: $accent_disabled; color: $disabled; }
#danger { color: $danger_text; border-color: $danger_border; background: $danger_bg; }
#danger:hover { background: $danger_bg_hover; }
#ghost { background: transparent; color: $ghost_text; }
#ghost:hover { background: $hover_bg; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {
  background: $input; border: 1px solid $border_strong; border-radius: 9px;
  padding: 8px 10px; color: $text; selection-background-color: $accent; selection-color: $accent_text;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: $accent_border; }
#pathEdit { font-family: Consolas, monospace; font-size: 12px; }
#urlEdit { font-family: Consolas, monospace; font-size: 12px; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
  background: $card; color: $text; border: 1px solid $border_strong;
  selection-background-color: $accent_bg; selection-color: $accent;
}
QCheckBox { spacing: 8px; color: $text; }
QRadioButton { spacing: 8px; padding: 3px 0; }
QProgressBar { background: $card; border: none; border-radius: 4px; }
QProgressBar::chunk { background: $progress; border-radius: 4px; }
#statusLine { color: $muted; font-size: 12px; }
QTableWidget {
  background: $input; alternate-background-color: $alt_row; border: 1px solid $border;
  border-radius: 11px; gridline-color: $gridline; color: $text;
  selection-background-color: $selection_bg; selection-color: $selection_text;
}
QHeaderView::section {
  background: $card; color: $muted; border: none; border-bottom: 1px solid $border_strong;
  padding: 8px 10px; font-family: Consolas, monospace; font-size: 10.5px; font-weight: 700;
  letter-spacing: 0.8px;
}
QTableWidget::item { padding: 6px 8px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $scroll; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $scroll_hover; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $scroll; border-radius: 4px; min-width: 30px; }
QToolTip { background: $card; color: $text; border: 1px solid $border_strong; padding: 5px 7px; }
QMessageBox { background: $card; }
QStatusBar { background: $sidebar; color: $muted; }
#statTile { background: $input; border: 1px solid $border; border-radius: 10px; }
#statCaption { font-family: Consolas, monospace; font-size: 9.5px; font-weight: 700; letter-spacing: 0.8px; color: $muted; }
#okLine { color: $accent; font-size: 12px; font-weight: 600; }
#warnLine { color: $warn_text; font-size: 12px; }
#footerBar { background: $card; border: 1px solid $border; border-radius: 10px; }
#shieldBadge {
  background: $protect_bg; color: $protect_text; border: 1px solid $protect_border;
  border-radius: 999px; padding: 3px 10px; font-size: 10.5px; font-weight: 800; letter-spacing: 0.6px;
}
#footerNote { color: $muted; font-size: 11.5px; }
#creditLabel { color: $text; font-size: 11.5px; font-weight: 700; }
"""

_PALETTES = {
    "light": {
        # Light red background identity for the light theme.
        "bg": "#fdecec", "sidebar": "#fff7f7", "card": "#ffffff", "text": "#2b1416",
        "muted": "#7d5a5e", "disabled": "#b59a9d", "border": "rgba(170,40,60,0.14)",
        "border_strong": "rgba(170,40,60,0.26)", "border_hover": "rgba(170,40,60,0.45)",
        "nav_text": "#5b3a3e", "hover_bg": "rgba(200,40,70,0.08)",
        "accent": "#d6284a", "accent_bg": "rgba(214,40,74,0.10)",
        "accent_bg_soft": "rgba(214,40,74,0.07)", "accent_border": "rgba(214,40,74,0.38)",
        "accent_text": "#ffffff", "accent_hover": "#e53a5b", "accent_disabled": "#e8b4bf",
        "btn_bg": "#ffffff", "btn_hover": "#fdeff0", "btn_disabled": "#f7ecec",
        "danger_text": "#b3182f", "danger_border": "rgba(179,24,47,0.35)",
        "danger_bg": "rgba(179,24,47,0.06)", "danger_bg_hover": "rgba(179,24,47,0.14)",
        "ghost_text": "#5a363b", "input": "#ffffff", "alt_row": "#fff7f7",
        "selection_bg": "rgba(214,40,74,0.14)", "selection_text": "#2b1416",
        "gridline": "rgba(170,40,60,0.08)", "progress": "#d6284a",
        "scroll": "rgba(170,40,60,0.24)", "scroll_hover": "rgba(170,40,60,0.45)",
        "protect_bg": "rgba(47,143,0,0.08)", "protect_border": "rgba(47,143,0,0.30)",
        "protect_text": "#245c12",
        "warn_text": "#9a5b00", "warn_border": "rgba(180,110,0,0.35)", "warn_bg": "rgba(180,110,0,0.08)",
    },
    "dark": {
        "bg": "#070b11", "sidebar": "#0a1018", "card": "#0d151f", "text": "#e9f2fc",
        "muted": "#8194ab", "disabled": "#5a6b80", "border": "rgba(140,180,230,0.14)",
        "border_strong": "rgba(140,180,230,0.28)", "border_hover": "rgba(140,180,230,0.5)",
        "nav_text": "#93a6bc", "hover_bg": "rgba(140,180,230,0.08)",
        "accent": "#b8ff3c", "accent_bg": "rgba(184,255,60,0.12)",
        "accent_bg_soft": "rgba(184,255,60,0.06)", "accent_border": "rgba(184,255,60,0.25)",
        "accent_text": "#05130a", "accent_hover": "#c9ff63", "accent_disabled": "#3a4a22",
        "btn_bg": "#101b28", "btn_hover": "#182739", "btn_disabled": "#0c141d",
        "danger_text": "#ff9caa", "danger_border": "rgba(255,98,119,0.42)",
        "danger_bg": "rgba(255,98,119,0.09)", "danger_bg_hover": "rgba(255,98,119,0.2)",
        "ghost_text": "#a8bdd4", "input": "#060b11", "alt_row": "#090f17",
        "selection_bg": "rgba(184,255,60,0.16)", "selection_text": "#eaffc9",
        "gridline": "rgba(140,180,230,0.08)", "progress": "#4cd8ff",
        "scroll": "rgba(140,180,230,0.24)", "scroll_hover": "rgba(140,180,230,0.42)",
        "protect_bg": "rgba(184,255,60,0.06)", "protect_border": "rgba(184,255,60,0.22)",
        "protect_text": "#c9e7a0",
        "warn_text": "#ffb84d", "warn_border": "rgba(255,184,77,0.4)", "warn_bg": "rgba(255,184,77,0.08)",
    },
}


def build_stylesheet(dark: bool) -> str:
    return Template(_CSS_TEMPLATE).substitute(_PALETTES["dark" if dark else "light"])


# --------------------------------------------------------------------------
# Self-test + main
# --------------------------------------------------------------------------

def run_self_test(report_path: str) -> int:
    lines: list[str] = []
    ok = True
    for name in ("config", "downloader", "yt_dlp"):
        try:
            module = __import__(name)
            lines.append(f"import {name}: OK ({getattr(module, '__file__', 'frozen')})")
        except Exception as exc:
            ok = False
            lines.append(f"import {name}: FAIL {type(exc).__name__}: {exc}")
    try:
        import yt_dlp
        lines.append(f"yt-dlp version: {yt_dlp.version.__version__}")
    except Exception as exc:
        ok = False
        lines.append(f"yt-dlp version: FAIL {exc}")
    ff = downloader.ffmpeg_path()
    lines.append(f"ffmpeg: {ff or 'absent (fallback formats)'}")
    settings = config.load()
    lines.append(f"settings: theme={settings.get('theme')} format={settings.get('format')} concurrency={settings.get('concurrency')}")
    lines.append(f"version: {APP_VERSION}")
    try:
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        return 2
    return 0 if ok else 1


def main() -> int:
    if "--self-test" in sys.argv:
        idx = sys.argv.index("--self-test")
        target = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else os.path.join(config.config_dir(), "self-test.txt")
        return run_self_test(target)
    app = QApplication(sys.argv)
    app.setApplicationName("FluxGrab")
    app.setApplicationVersion(APP_VERSION)
    icon = resource_path("assets", "icon.ico")
    if os.path.isfile(icon):
        app.setWindowIcon(QIcon(icon))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
