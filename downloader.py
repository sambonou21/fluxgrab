"""FluxGrab download engine — yt-dlp wrapper with progress, cancel, queue items.

Kept UI-free so the engine can be reused from CLI or tests.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

import yt_dlp

ProgressCb = Callable[[float, int, int, float, float | None, str], None]
# (percent, downloaded_bytes, total_bytes, speed_bps, eta_sec, phase)

SITE_LABELS = {
    "youtube.com": "YouTube", "youtu.be": "YouTube", "vimeo.com": "Vimeo",
    "dailymotion.com": "Dailymotion", "dai.ly": "Dailymotion",
    "tiktok.com": "TikTok", "instagram.com": "Instagram", "x.com": "X",
    "twitter.com": "X", "soundcloud.com": "SoundCloud", "twitch.tv": "Twitch",
    "facebook.com": "Facebook", "fb.watch": "Facebook", "reddit.com": "Reddit",
    "pinterest.com": "Pinterest", "linkedin.com": "LinkedIn", "bilibili.com": "Bilibili",
    "vimeo.com": "Vimeo", "bandcamp.com": "Bandcamp", "archive.org": "Archive.org",
}

# key -> (label, yt-dlp format selector, needs_ffmpeg, audio_only)
FORMATS = {
    "best": (
        "Meilleure qualité (MP4, merge)",
        "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best[ext=mp4]/best",
        True, False,
    ),
    "best_any": (
        "Meilleure disponible (sans conversion)",
        "best[ext=mp4]/best",
        False, False,
    ),
    "1080p": (
        "MP4 — 1080p max",
        "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[height<=1080]/best",
        True, False,
    ),
    "720p": (
        "MP4 — 720p max",
        "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]/best",
        True, False,
    ),
    "480p": (
        "MP4 — 480p max",
        "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best[height<=480]/best",
        True, False,
    ),
    "mp3": (
        "Audio — MP3 320 kbps",
        "bestaudio/best",
        True, True,
    ),
    "m4a": (
        "Audio — M4A original",
        "bestaudio[ext=m4a]/bestaudio/best",
        False, True,
    ),
}

OUT_TEMPLATE = "%(title).180B [%(id)s].%(ext)s"
OUT_TEMPLATE_PLAYLIST = "%(playlist_title).120B/%(playlist_index)03d - %(title).160B [%(id)s].%(ext)s"


def resource_path(*parts: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def ffmpeg_path() -> str | None:
    """Locate ffmpeg: env override, bundled copy, PATH, then imageio-ffmpeg wheel."""
    override = os.environ.get("FLUXGRAB_FFMPEG", "").strip().strip('"')
    if override and os.path.isfile(override):
        return override
    for candidate in (
        resource_path("ffmpeg", "ffmpeg.exe"),
        resource_path("assets", "ffmpeg.exe"),
        os.path.join(os.path.dirname(sys.executable), "ffmpeg.exe"),
    ):
        if os.path.isfile(candidate):
            return candidate
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass
    return None


def site_label(url: str) -> str:
    match = re.search(r"https?://([^/]+)", url)
    if not match:
        return "Lien"
    host = match.group(1).lower().removeprefix("www.").removeprefix("m.").removeprefix("music.")
    for domain, label in SITE_LABELS.items():
        if host == domain or host.endswith("." + domain):
            return label
    return host.split(":")[0][:24]


class DownloadCancelled(Exception):
    pass


@dataclass
class QueueItem:
    id: int
    url: str
    fmt_key: str
    out_dir: str
    playlist: bool = False
    subtitles: bool = False
    title: str = ""
    uploader: str = ""
    duration: float = 0.0
    state: str = "queued"       # queued | probing | running | processing | done | error | canceled
    percent: float = 0.0
    downloaded: int = 0
    total: int = 0
    speed: float = 0.0
    eta: float | None = None
    phase: str = ""
    filepath: str = ""
    error: str = ""
    site: str = ""
    added_at: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        if not self.site:
            self.site = site_label(self.url)
        if not self.title:
            self.title = self.url


class DownloadEngine:
    """Runs one queue item at a time; safe to call from a worker thread."""

    def __init__(self, on_progress: ProgressCb | None = None):
        self.on_progress = on_progress

    def _base_opts(self, item: QueueItem, ffmpeg: str | None) -> dict:
        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "noplaylist": not item.playlist,
            "ignoreerrors": False,
            "retries": 10,
            "fragment_retries": 10,
            "socket_timeout": 30,
            "concurrent_fragment_downloads": 4,
            "windowsfilenames": True,
            "restrictfilenames": False,
            "overwrites": False,
            "continuedl": True,
            "outtmpl": os.path.join(
                item.out_dir,
                OUT_TEMPLATE_PLAYLIST if item.playlist else OUT_TEMPLATE,
            ),
            "no_color": True,
        }
        if item.playlist:
            opts["lazy_playlist"] = False
        if item.subtitles:
            opts["writesubtitles"] = True
            opts["writeautomaticsub"] = True
            opts["subtitleslangs"] = ["fr", "en"]
            opts["subtitlesformat"] = "vtt/best"
        if ffmpeg:
            opts["ffmpeg_location"] = os.path.dirname(ffmpeg)
        return opts

    def resolve_format(self, fmt_key: str, ffmpeg: str | None) -> tuple[str, dict | None, str]:
        """Return (format_selector, postprocessor_opts_or_None, effective_label)."""
        label, selector, needs_ffmpeg, audio_only = FORMATS.get(fmt_key, FORMATS["best"])
        if not ffmpeg:
            if fmt_key == "mp3":
                # No ffmpeg: fall back to original m4a audio instead of converting.
                return FORMATS["m4a"][1], None, "Audio — M4A original (MP3 indisponible : ffmpeg absent)"
            if needs_ffmpeg:
                return FORMATS["best_any"][1], None, label + " — sans fusion (ffmpeg absent)"
            return selector, None, label
        if audio_only and fmt_key == "mp3":
            return selector, {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"}, label
        return selector, None, label

    def probe(self, url: str, playlist: bool = False) -> dict:
        """Fetch metadata only. Returns title/uploader/duration/count."""
        opts = {
            "quiet": True, "no_warnings": True, "noplaylist": not playlist,
            "skip_download": True, "socket_timeout": 20, "no_color": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if info is None:
            raise RuntimeError("Métadonnées introuvables")
        if info.get("_type") == "playlist":
            entries = list(info.get("entries") or [])
            return {
                "title": info.get("title") or "Playlist",
                "uploader": info.get("uploader") or info.get("channel") or "",
                "duration": 0.0,
                "count": len(entries),
                "playlist": True,
            }
        return {
            "title": info.get("title") or url,
            "uploader": info.get("uploader") or info.get("channel") or "",
            "duration": float(info.get("duration") or 0.0),
            "count": 1,
            "playlist": False,
        }

    def download(self, item: QueueItem, cancel_event: threading.Event,
                 on_progress: ProgressCb | None = None) -> QueueItem:
        cb = on_progress or self.on_progress
        ffmpeg = ffmpeg_path()
        selector, pp, effective_label = self.resolve_format(item.fmt_key, ffmpeg)
        item.phase = effective_label
        os.makedirs(item.out_dir, exist_ok=True)

        def emit(percent: float, done: int, total: int, speed: float, eta: float | None, phase: str) -> None:
            item.percent = max(0.0, min(100.0, percent))
            item.downloaded = done
            item.total = total
            item.speed = speed
            item.eta = eta
            item.phase = phase
            if cb:
                cb(item.percent, done, total, speed, eta, phase)

        def hook(d: dict) -> None:
            if cancel_event.is_set():
                raise DownloadCancelled("Téléchargement annulé")
            status = d.get("status")
            if status == "downloading":
                total = int(d.get("total_bytes") or d.get("total_bytes_estimate") or 0)
                done = int(d.get("downloaded_bytes") or 0)
                pct = (done / total * 100.0) if total > 0 else 0.0
                frag_index = d.get("fragment_index")
                frag_count = d.get("fragment_count")
                if total <= 0 and frag_index and frag_count:
                    pct = frag_index / frag_count * 100.0
                emit(pct, done, total, float(d.get("speed") or 0.0), d.get("eta"), "Téléchargement")
            elif status == "finished":
                emit(100.0, item.downloaded or item.total, item.total, 0.0, 0, "Finalisation")

        def pp_hook(d: dict) -> None:
            if cancel_event.is_set():
                raise DownloadCancelled("Traitement annulé")
            if d.get("status") == "started":
                emit(item.percent, item.downloaded, item.total, 0.0, 0, f"Traitement ({d.get('postprocessor', '')})")

        opts = self._base_opts(item, ffmpeg)
        opts["format"] = selector
        opts["progress_hooks"] = [hook]
        opts["postprocessor_hooks"] = [pp_hook]
        if pp:
            opts["postprocessors"] = [pp]
        if not ffmpeg and not (FORMATS.get(item.fmt_key, FORMATS["best"])[3]):
            # No merge available: single-file formats only.
            opts.pop("merge_output_format", None)

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(item.url, download=True)
            if info is None:
                raise RuntimeError("Aucune information retournée par le site")
            if info.get("_type") == "playlist":
                entries = [e for e in (info.get("entries") or []) if e]
                item.title = info.get("title") or item.title
                item.uploader = info.get("uploader") or item.uploader
                item.filepath = item.out_dir
                if not entries:
                    raise RuntimeError("Playlist vide ou inaccessible")
            else:
                item.title = info.get("title") or item.title
                item.uploader = info.get("uploader") or info.get("channel") or item.uploader
                item.duration = float(info.get("duration") or item.duration)
                final = ydl.prepare_filename(info)
                if pp and pp.get("preferredcodec") == "mp3":
                    final = os.path.splitext(final)[0] + ".mp3"
                item.filepath = final
            item.state = "done"
            emit(100.0, item.total or item.downloaded, item.total, 0.0, 0, "Terminé")
        except DownloadCancelled:
            item.state = "canceled"
            item.phase = "Annulé"
        except yt_dlp.utils.DownloadError as exc:
            if cancel_event.is_set():
                item.state = "canceled"
                item.phase = "Annulé"
            else:
                item.state = "error"
                item.error = clean_error(str(exc))
                item.phase = "Erreur"
        except Exception as exc:  # network, disk, extraction errors
            item.state = "error"
            item.error = clean_error(f"{type(exc).__name__}: {exc}")
            item.phase = "Erreur"
        return item


def clean_error(message: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*m", "", message or "")
    text = re.sub(r"^ERROR:\s*", "", text.strip())
    text = " ".join(text.split())
    if len(text) > 300:
        text = text[:297] + "…"
    return text or "Erreur inconnue"
