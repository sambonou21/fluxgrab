# FluxGrab

Téléchargeur vidéo & audio pour Windows 10/11 (x64) — PySide6 + yt-dlp + ffmpeg embarqué.
Toutes les fonctionnalités sont incluses, sans licence, sans compte, sans abonnement.

## Fonctionnalités

- Téléchargement depuis YouTube, Vimeo, Dailymotion, TikTok, Instagram, X, SoundCloud,
  Twitch, Facebook, Reddit, Pinterest, LinkedIn et tous les sites gérés par yt-dlp.
- File d'attente multi-URL (collez plusieurs liens, un par ligne) avec 1 à 4 téléchargements simultanés.
- Formats : Meilleure qualité MP4 (merge vidéo + audio), 1080p, 720p, 480p, MP3 320 kbps, M4A original,
  ou « meilleure disponible sans conversion ». Les vidéos sont finalisées en `.mp4` (remux de secours si
  le site ne fournit que du WebM/MKV) et l'audio en `.mp3`.
- Fichiers temporaires (`.part`, fragments) isolés dans un dossier caché `.fluxgrab-tmp` : le dossier de
  destination ne contient que des fichiers finis. Les anciens `.part` / `.ytdl` y sont nettoyés au démarrage.
- Playlists et chaînes complètes (option), sous-titres FR/EN `.vtt` (option).
- Progression en temps réel : pourcentage, vitesse, ETA, taille ; annulation propre (reprise au prochain essai).
- Reprise des téléchargements interrompus, 10 tentatives réseau par fichier.
- Historique local des téléchargements (500 entrées), remise en file en un clic.
- Thème clair rouge pâle par défaut, thème sombre, choix mémorisé.
- 100 % local : aucune donnée envoyée à l'éditeur, aucun composant publicitaire.
- ffmpeg embarqué dans l'installateur (fusion vidéo+audio et extraction MP3 sans installation séparée).

## Développement

```powershell
# venv
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# icônes
.\.venv\Scripts\python make_icon.py

# test hors écran
.\.venv\Scripts\python smoke_test.py

# lancement
.\.venv\Scripts\python main.py
```

## Build

```powershell
.\build.ps1              # PyInstaller + installateur Inno -> installer\FluxGrab-Setup-1.0.1.exe
.\build.ps1 -SkipInstaller
```

## Auto-test du build gelé

```powershell
FluxGrab.exe --self-test %TEMP%\fluxgrab-selftest.txt
```

Vérifie les imports `config`, `downloader`, `yt_dlp`, la version yt-dlp, la présence de ffmpeg,
les paramètres et la version de l'application.

## Publication

- Release GitHub : tag `v*` déclenche `.github/workflows/release.yml` (Velopack).
- `release.ps1 -NoUpload` construit le pack local dans `Releases\`.
- Identifiant Velopack : `Olltaterfx.FluxGrab`, canal `win`.

## Avertissement d'usage

L'utilisateur reste responsable du respect des conditions d'utilisation des sites et des droits
d'auteur des contenus téléchargés.
