r"""Generate marketing screenshots + banners for FluxGrab.

Run: C:\Users\Admin\Documents\Open work\disk-cleaner\.venv\Scripts\python.exe make_marketing.py
Outputs PNG files into .\marketing\
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QFontMetrics, QImage, QLinearGradient, QPainter,
    QPainterPath, QPen, QPixmap, QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QLabel

import downloader
import main
from downloader import QueueItem

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "marketing")
os.makedirs(OUT, exist_ok=True)

WINDOW_W, WINDOW_H = 1440, 900
MO = 1024 ** 2
OUT_DIR = r"C:\Users\olivia\Téléchargements\FluxGrab"
VERSION = "v1.0.1"

FAKE_QUEUE = [
    {
        "url": "https://www.youtube.com/watch?v=ndEYZmxzbww", "fmt_key": "1080p",
        "title": "CULTUR FM Atlanta (2026 Live Afrobeats Mix by Olooo)", "site": "YouTube",
        "state": "done", "percent": 100.0, "total": 128 * MO + 420_000, "downloaded": 128 * MO + 420_000,
        "filepath": os.path.join(OUT_DIR, "CULTUR FM Atlanta (2026 Live Afrobeats Mix by Olooo) [ndEYZmxzbww].mp4"),
        "duration": 3725.0,
    },
    {
        "url": "https://www.facebook.com/reel/1721146843019991", "fmt_key": "best",
        "title": "Yamkela Jim on Reels — 777K views", "site": "Facebook",
        "state": "done", "percent": 100.0, "total": 28 * MO + 600_000, "downloaded": 28 * MO + 600_000,
        "filepath": os.path.join(OUT_DIR, "Yamkela Jim on Reels [1721146843019991].mp4"),
        "duration": 41.0,
    },
    {
        "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw", "fmt_key": "best",
        "title": "Me at the zoo", "site": "YouTube",
        "state": "running", "percent": 67.4, "total": 5 * MO + 240_000, "downloaded": 3 * MO + 530_000,
        "speed": 2.4 * MO, "eta": 4, "phase": "Téléchargement", "duration": 19.0,
    },
    {
        "url": "https://www.tiktok.com/@afrobeats/video/7461122334455", "fmt_key": "mp3",
        "title": "Afrobeats 2026 — Best Mix", "site": "TikTok",
        "state": "queued", "phase": "En attente", "duration": 212.0,
    },
    {
        "url": "https://soundcloud.com/olooo/live-set", "fmt_key": "m4a",
        "title": "Olooo — Live Set", "site": "SoundCloud",
        "state": "queued", "phase": "En attente", "duration": 1804.0,
    },
]

FAKE_HISTORY = [
    {"finished_at": time.mktime((2026, 12, 30, 7, 42, 0, 0, 0, -1)), "title": "CULTUR FM Atlanta (2026 Live Afrobeats Mix by Olooo)", "url": "https://www.youtube.com/watch?v=ndEYZmxzbww", "site": "YouTube", "format": "MP4 — 1080p max", "filepath": os.path.join(OUT_DIR, "CULTUR FM Atlanta (2026 Live Afrobeats Mix by Olooo) [ndEYZmxzbww].mp4"), "out_dir": OUT_DIR},
    {"finished_at": time.mktime((2026, 12, 30, 7, 39, 0, 0, 0, -1)), "title": "Yamkela Jim on Reels", "url": "https://www.facebook.com/reel/1721146843019991", "site": "Facebook", "format": "Meilleure qualité (MP4, merge)", "filepath": os.path.join(OUT_DIR, "Yamkela Jim on Reels [1721146843019991].mp4"), "out_dir": OUT_DIR},
    {"finished_at": time.mktime((2026, 12, 29, 22, 15, 0, 0, 0, -1)), "title": "Afrobeats 2026 — Best Mix", "url": "https://www.tiktok.com/@afrobeats/video/7461122334455", "site": "TikTok", "format": "Audio — MP3 320 kbps", "filepath": os.path.join(OUT_DIR, "Afrobeats 2026 — Best Mix [7461122334455].mp3"), "out_dir": OUT_DIR},
    {"finished_at": time.mktime((2026, 12, 29, 20, 3, 0, 0, 0, -1)), "title": "Me at the zoo", "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw", "site": "YouTube", "format": "MP4 — 480p max", "filepath": os.path.join(OUT_DIR, "Me at the zoo [jNQXAC9IVRw].mp4"), "out_dir": OUT_DIR},
    {"finished_at": time.mktime((2026, 12, 29, 18, 27, 0, 0, 0, -1)), "title": "Olooo — Live Set", "url": "https://soundcloud.com/olooo/live-set", "site": "SoundCloud", "format": "Audio — MP3 320 kbps", "filepath": os.path.join(OUT_DIR, "Olooo — Live Set [live-set].mp3"), "out_dir": OUT_DIR},
    {"finished_at": time.mktime((2026, 12, 28, 11, 9, 0, 0, 0, -1)), "title": "Clip officiel — Danse jusqu'au matin", "url": "https://vimeo.com/987654321", "site": "Vimeo", "format": "MP4 — 720p max", "filepath": os.path.join(OUT_DIR, "Clip officiel — Danse jusqu'au matin [987654321].mp4"), "out_dir": OUT_DIR},
]


def seed_queue(window: main.MainWindow) -> None:
    window.probe_enabled = False
    window.dir_edit.setText(OUT_DIR)
    window.format_combo.setCurrentIndex(window.format_combo.findData("best"))
    window.subs_chk.setChecked(True)
    window.items.clear()
    window.item_order.clear()
    window.workers.clear()
    window.cancels.clear()
    window.table.setRowCount(0)
    window.row_by_id.clear()
    next_id = 1
    for spec in FAKE_QUEUE:
        item = QueueItem(
            id=next_id, url=spec["url"], fmt_key=spec["fmt_key"], out_dir=OUT_DIR,
            playlist=False, subtitles=True, title=spec["title"], site=spec["site"],
            state=spec.get("state", "queued"), percent=spec.get("percent", 0.0),
            downloaded=spec.get("downloaded", 0), total=spec.get("total", 0),
            speed=spec.get("speed", 0.0), eta=spec.get("eta"), phase=spec.get("phase", ""),
            filepath=spec.get("filepath", ""), duration=spec.get("duration", 0.0),
        )
        window.items[item.id] = item
        window.item_order.append(item.id)
        next_id += 1
    window.next_id = next_id
    window._rebuild_rows()
    window._update_stats()
    window._update_global_status()
    row = window.row_by_id.get(3)
    if row is not None:
        tip = "Me at the zoo\nPar : jawed\nDurée : 0:19"
        window.table.item(row, 1).setToolTip(tip)


def seed_history(window: main.MainWindow) -> None:
    window.settings["history"] = [dict(entry) for entry in FAKE_HISTORY]
    window._refresh_history_table()


def seed_settings(window: main.MainWindow) -> None:
    window.settings["concurrency"] = 3
    window.conc_spin.setValue(3)
    window.settings_dir_edit.setText(OUT_DIR)
    for label in window.page_settings.findChildren(QLabel):
        if label.objectName() == "okLine":
            label.setText(r"✓ Détecté : C:\Program Files\FluxGrab\_internal\ffmpeg\ffmpeg.exe")


def grab_page(window: main.MainWindow, index: int, filename: str, theme: str = "light",
              current_theme: str = "light") -> str:
    window.resize(WINDOW_W, WINDOW_H)
    if theme != current_theme:
        window.apply_theme(theme)
        window.radio_dark.setChecked(theme == "dark")
        window.radio_light.setChecked(theme == "light")
        window.show()
        for _ in range(14):
            QApplication.processEvents()
    window.switch_page(index)
    for _ in range(10):
        QApplication.processEvents()
    window.repaint()
    pixmap = window.grab()
    path = os.path.join(OUT, filename)
    pixmap.save(path, "PNG")
    window.resize(WINDOW_W, WINDOW_H)
    return path


def rounded_pix(painter: QPainter, rect: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def load_fonts() -> None:
    """Offscreen platform ships no system font scan; register the Windows faces explicitly."""
    fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for name in (
        "segoeui.ttf", "segoeuib.ttf", "segoeuisl.ttf", "segoeuibl.ttf",
        "segoeuii.ttf", "segoeuiz.ttf", "seguisb.ttf", "seguiemj.ttf",
        "consola.ttf", "consolab.ttf",
    ):
        path = os.path.join(fonts_dir, name)
        if os.path.isfile(path):
            QFontDatabase.addApplicationFont(path)


def draw_banner() -> str:
    W, H = 1600, 900
    image = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("#fdecec"))
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)

    # Background gradient: warm white to light red.
    bg = QLinearGradient(0, 0, W, H)
    bg.setColorAt(0.0, QColor("#fff9f9"))
    bg.setColorAt(0.55, QColor("#fdecec"))
    bg.setColorAt(1.0, QColor("#f8d7db"))
    p.fillRect(0, 0, W, H, bg)

    # Soft red glows.
    for cx, cy, radius, color in (
        (1280, 780, 640, QColor(214, 40, 74, 58)),
        (1420, 180, 460, QColor(255, 120, 140, 70)),
        (120, 860, 420, QColor(255, 160, 170, 60)),
    ):
        glow = QRadialGradient(QPointF(cx, cy), radius)
        glow.setColorAt(0.0, color)
        glow.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
        p.fillRect(0, 0, W, H, glow)

    # Subtle grid.
    p.setPen(QPen(QColor(170, 40, 60, 14), 1))
    for x in range(0, W, 48):
        p.drawLine(x, 0, x, H)
    for y in range(0, H, 48):
        p.drawLine(0, y, W, y)

    # Right: window screenshot card.
    shot_path = os.path.join(OUT, "01-telecharger.png")
    shot = QPixmap(shot_path)
    card_w = 920.0
    card_h = card_w * shot.height() / max(1, shot.width())
    card = QRectF(W - card_w - 42, (H - card_h) / 2 + 14, card_w, card_h)
    for i in range(18, 0, -2):
        alpha = int(80 * (1 - i / 18) ** 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 20, 40, alpha))
        p.drawPath(rounded_pix(p, card.adjusted(-i * 0.6, -i * 0.3 + i, i * 0.6, i * 1.3), 18 + i * 0.4))
    p.save()
    p.setClipPath(rounded_pix(p, card, 16))
    scaled = shot.scaled(int(card.width()), int(card.height()), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    p.drawPixmap(int(card.left()), int(card.top()), scaled)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(214, 40, 74, 130), 2))
    p.drawPath(rounded_pix(p, card, 16))
    dots_y = card.top() - 22
    for i, col in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(card.left() + 14 + i * 20, dots_y), 6, 6)
    p.setPen(QColor("#7d5a5e"))
    p.setFont(QFont("Consolas", 12))
    p.drawText(QRectF(card.left() + 76, dots_y - 14, 460, 28), Qt.AlignVCenter | Qt.AlignLeft,
               "FluxGrab — Télécharger")

    # Left: icon.
    icon = QPixmap(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png"))
    icon_rect = QRectF(84, 72, 96, 96)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(214, 40, 74, 26))
    p.drawPath(rounded_pix(p, icon_rect.adjusted(-10, -10, 10, 10), 28))
    p.save()
    p.setClipPath(rounded_pix(p, icon_rect, 20))
    p.drawPixmap(icon_rect.toRect(), icon.scaled(icon_rect.size().toSize(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(214, 40, 74, 150), 2))
    p.drawPath(rounded_pix(p, icon_rect, 20))

    # Eyebrow pill.
    pill_font = QFont("Segoe UI", 10, QFont.Bold)
    pill_font.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
    pill_text = "GRATUIT  ·  TOUTES LES FONCTIONS  ·  WINDOWS 10 / 11"
    pill_w = QFontMetrics(pill_font).horizontalAdvance(pill_text) + 44
    pill = QRectF(84, 212, pill_w, 40)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(214, 40, 74, 24))
    p.drawPath(rounded_pix(p, pill, 20))
    p.setPen(QColor("#c21f40"))
    p.setFont(pill_font)
    p.drawText(pill, Qt.AlignCenter, pill_text)

    # Title.
    p.setPen(QColor("#2b1416"))
    p.setFont(QFont("Segoe UI", 54, QFont.Black))
    p.drawText(QRectF(78, 272, 580, 84), Qt.AlignLeft | Qt.AlignVCenter, "FluxGrab")
    p.setPen(QColor("#b3173a"))
    p.setFont(QFont("Segoe UI", 21, QFont.DemiBold))
    p.drawText(QRectF(82, 356, 560, 40), Qt.AlignLeft | Qt.AlignVCenter, "Téléchargeur vidéo & audio")

    # Subtitle.
    p.setPen(QColor("#5a363b"))
    p.setFont(QFont("Segoe UI", 14, QFont.Normal))
    p.drawText(QRectF(84, 412, 540, 62), Qt.AlignLeft | Qt.AlignTop,
               "YouTube, TikTok, Instagram, X, Facebook, Vimeo…\n"
               "Vos vidéos et musiques en MP4 ou MP3, sans licence ni compte.")

    # Feature bullets.
    features = [
        "File d'attente multi-URL, jusqu'à 4 en parallèle",
        "MP4 1080p / 720p / 480p, MP3 320 kbps, M4A",
        "Playlists complètes et sous-titres FR / EN",
        "ffmpeg embarqué — rien d'autre à installer",
        "100 % local, aucune donnée envoyée",
    ]
    y = 512
    for feat in features:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#d6284a"))
        p.drawEllipse(QPointF(94, y + 13), 6, 6)
        p.setPen(QColor("#3a1c20"))
        p.setFont(QFont("Segoe UI", 12.5, QFont.DemiBold))
        p.drawText(QRectF(114, y, 560, 28), Qt.AlignVCenter | Qt.AlignLeft, feat)
        y += 36

    # Footer.
    p.setPen(QColor("#7d5a5e"))
    p.setFont(QFont("Consolas", 11, QFont.Bold))
    p.drawText(QRectF(84, H - 76, 700, 28), Qt.AlignVCenter | Qt.AlignLeft,
               f"OLLTATERFX  ·  FLUXGRAB  ·  {VERSION}")
    p.setPen(QColor("#9a7378"))
    p.setFont(QFont("Segoe UI", 10, QFont.Normal))
    p.drawText(QRectF(84, H - 48, 700, 24), Qt.AlignVCenter | Qt.AlignLeft,
               "Créé par Sam Web Business Services (SWBS)  ·  ✓ SANS VIRUS")

    # Bottom accent bar.
    acc = QLinearGradient(0, 0, W, 0)
    acc.setColorAt(0.0, QColor("#f06a82"))
    acc.setColorAt(0.5, QColor("#d6284a"))
    acc.setColorAt(1.0, QColor("#9c1634"))
    p.fillRect(0, H - 8, W, 8, acc)

    p.end()
    out = os.path.join(OUT, "banniere-1600x900.png")
    image.save(out, "PNG")

    # 1200x630 social card.
    social = image.scaled(1200, 675, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    crop = social.copy(0, (675 - 630) // 2, 1200, 630)
    crop.save(os.path.join(OUT, "banniere-1200x630.png"), "PNG")

    # 1080x1080 square card.
    sq = QImage(1080, 1080, QImage.Format_ARGB32_Premultiplied)
    sq.fill(QColor("#fdecec"))
    sp = QPainter(sq)
    sp.setRenderHint(QPainter.Antialiasing, True)
    sp.setRenderHint(QPainter.SmoothPixmapTransform, True)
    sp.setRenderHint(QPainter.TextAntialiasing, True)
    sq_bg = QLinearGradient(0, 0, 1080, 1080)
    sq_bg.setColorAt(0.0, QColor("#fff9f9"))
    sq_bg.setColorAt(0.6, QColor("#fdecec"))
    sq_bg.setColorAt(1.0, QColor("#f8d7db"))
    sp.fillRect(0, 0, 1080, 1080, sq_bg)
    glow = QRadialGradient(QPointF(920, 980), 600)
    glow.setColorAt(0.0, QColor(214, 40, 74, 64))
    glow.setColorAt(1.0, QColor(214, 40, 74, 0))
    sp.fillRect(0, 0, 1080, 1080, glow)
    sp.drawPixmap(56, 56, 92, 92, icon.scaled(92, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    sp.setPen(QColor("#2b1416"))
    sp.setFont(QFont("Segoe UI", 54, QFont.Black))
    sp.drawText(QRectF(168, 54, 880, 96), Qt.AlignLeft | Qt.AlignVCenter, "FluxGrab")
    sp.setPen(QColor("#b3173a"))
    sp.setFont(QFont("Segoe UI", 17, QFont.Bold))
    sp.drawText(QRectF(58, 170, 960, 40), Qt.AlignLeft | Qt.AlignVCenter,
                "Téléchargeur vidéo & audio  ·  GRATUIT  ·  WINDOWS 10 / 11")
    sq_shot = shot.scaled(960, 600, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    sq_card = QRectF(60, 236, 960, 600)
    sp.save()
    sp.setClipPath(rounded_pix(sp, sq_card, 18))
    sp.drawPixmap(int(sq_card.left()), int(sq_card.top()), sq_shot)
    sp.restore()
    sp.setBrush(Qt.NoBrush)
    sp.setPen(QPen(QColor(214, 40, 74, 130), 2))
    sp.drawPath(rounded_pix(sp, sq_card, 18))
    feats = "MP4 1080p  ·  MP3 320 kbps  ·  Playlists  ·  Sous-titres  ·  File d'attente 4x"
    sp.setPen(QColor("#5a363b"))
    sp.setFont(QFont("Segoe UI", 14, QFont.DemiBold))
    sp.drawText(QRectF(58, 866, 960, 34), Qt.AlignCenter, feats)
    sp.setPen(QColor("#7d5a5e"))
    sp.setFont(QFont("Consolas", 12, QFont.Bold))
    sp.drawText(QRectF(58, 1002, 960, 28), Qt.AlignCenter,
                f"OLLTATERFX  ·  FLUXGRAB  ·  {VERSION}  ·  SWBS")
    sp.fillRect(0, 1072, 1080, 8, QColor("#d6284a"))
    sp.end()
    sq.save(os.path.join(OUT, "banniere-1080x1080.png"), "PNG")
    return out


def main_run() -> int:
    app = QApplication(sys.argv)
    load_fonts()
    window = main.MainWindow()
    window.probe_enabled = False
    window.resize(WINDOW_W, WINDOW_H)
    window.show()
    for _ in range(6):
        QApplication.processEvents()

    seed_queue(window)
    seed_history(window)
    seed_settings(window)

    shots = [
        (0, "01-telecharger.png", "light"),
        (1, "02-historique.png", "light"),
        (2, "03-parametres.png", "light"),
        (0, "04-telecharger-sombre.png", "dark"),
        (2, "05-parametres-sombre.png", "dark"),
    ]
    current_theme = "light"
    for index, name, theme in shots:
        path = grab_page(window, index, name, theme, current_theme)
        current_theme = theme
        print("saved", os.path.relpath(path))
    window.apply_theme("light")
    window.radio_light.setChecked(True)
    window.close()
    print("saved", os.path.relpath(draw_banner()))
    print("saved", os.path.join("marketing", "banniere-1200x630.png"))
    print("saved", os.path.join("marketing", "banniere-1080x1080.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main_run())
