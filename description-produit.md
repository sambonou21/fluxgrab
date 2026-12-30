# FluxGrab — Téléchargeur vidéo & audio (Windows)

**FluxGrab** télécharge vos vidéos et musiques depuis YouTube, TikTok, Instagram, X, Facebook, Vimeo, SoundCloud, Twitch et des milliers d'autres sites — en MP4 ou MP3, sans licence, sans compte, sans abonnement, et 100 % local.

---

## Ce que fait FluxGrab

| Fonction | Détail |
|---|---|
| File d'attente multi-URL | Collez plusieurs liens d'un coup (ou une playlist entière) et lancez |
| Téléchargements en parallèle | Jusqu'à 4 téléchargements simultanés (3 par défaut, réglable) |
| Formats vidéo | Meilleure qualité (MP4, fusion vidéo + audio), 1080p max, 720p max, 480p max |
| Formats audio | MP3 320 kbps, M4A original, ou sans conversion |
| Playlists & chaînes | Option « Télécharger toute la playlist / chaîne » |
| Sous-titres | FR / EN téléchargés en `.vtt` à côté de la vidéo |
| Annulation & reprise | Annulez à tout moment ; le téléchargement reprend là où il s'était arrêté |
| Historique | Tous les téléchargements terminés, conservés localement |
| Dossier propre | Aucun fichier `.part` visible : les fichiers temporaires vivent dans un dossier caché `.fluxgrab-tmp`, supprimé à la fin |
| ffmpeg embarqué | Fusion vidéo+audio et conversion MP3 incluses, rien d'autre à installer |
| Thème clair rouge / sombre | Interface sombre ou rouge clair, au choix, mémorisée |
| 100 % local | Aucune donnée envoyée à l'éditeur, aucun composant publicitaire |

---

## Pourquoi FluxGrab

- **Gratuit, toutes les fonctions incluses** : aucune clé, aucune limite cachée, aucun compte à créer.
- **Un seul installateur** : l'application embarque yt-dlp et ffmpeg ; rien à configurer.
- **Propre sur le disque** : les vidéos finissent toujours en `.mp4` (ou `.mp3` / `.m4a` selon le format choisi), jamais en `.mp4.part`.
- **Rapide** : file d'attente parallèle, reprise après annulation, reprise automatique après coupure.
- **Léger et portable** : version installateur ou version portable ZIP.

---

## Nouveautés de la version 1.0.1

- Téléchargements toujours finalisés en MP4 / MP3 : plus de `.mp4.part` qui traîne dans le dossier de destination.
- Fichiers temporaires et fragments déplacés dans un dossier caché `.fluxgrab-tmp`, nettoyé automatiquement.
- Remux automatique en MP4 si le site ne fournit que du WebM / MKV (ffmpeg embarqué).
- Nettoyage automatique au démarrage des anciens `*.part` / `*.ytdl` restés dans le dossier de destination.
- Nouveau thème clair rouge clair (`#fdecec`, accents `#d6284a`), thème sombre conservé.

---

## Captures d'écran

Les images sont dans le dossier `marketing/` :

| Fichier | Description |
|---|---|
| `marketing/banniere-1600x900.png` | Bannière principale 1600×900 |
| `marketing/banniere-1200x630.png` | Carte sociale 1200×630 |
| `marketing/banniere-1080x1080.png` | Carte carrée 1080×1080 |
| `marketing/01-telecharger.png` | Page Télécharger — file d'attente en cours (thème clair rouge) |
| `marketing/02-historique.png` | Historique des téléchargements |
| `marketing/03-parametres.png` | Paramètres — apparence, dossier, ffmpeg détecté |
| `marketing/04-telecharger-sombre.png` | Page Télécharger — thème sombre |
| `marketing/05-parametres-sombre.png` | Paramètres — thème sombre |

---

## Fiche technique

| Caractéristique | Détail |
|---|---|
| Système | Windows 10 / 11 en 64 bits |
| Version | 1.0.1 |
| Éditeur | Olltaterfx |
| Créé par | Sam Web Business Services (SWBS) |
| Licence | Gratuit — toutes les fonctionnalités incluses, sans clé ni abonnement |
| Installation | Installateur Inno Setup (`FluxGrab-Setup-1.0.1.exe`, ~69 Mo) ou version portable |
| Moteur | yt-dlp 2026.12.12 + ffmpeg embarqué |
| Réseau | Uniquement vers les sites de téléchargement ; aucune donnée envoyée à l'éditeur |
| Dépôt | https://github.com/sambonou21/fluxgrab |
| Release | https://github.com/sambonou21/fluxgrab/releases/tag/v1.0.1 |

---

## Téléchargements

- Installateur Windows (Bureau) : `C:\Users\Admin\Desktop\FluxGrab-Setup-1.0.1.exe`
- Release GitHub : https://github.com/sambonou21/fluxgrab/releases/tag/v1.0.1
  - `Olltaterfx.FluxGrab-win-Setup.exe` — installateur Velopack (~108 Mo)
  - `Olltaterfx.FluxGrab-win-Portable.zip` — version portable (~101 Mo)

---

## Blocage ou échec courant

| Symptôme | Cause | Solution |
|---|---|---|
| « ffmpeg introuvable » | Installation incomplète | Réinstaller avec le Setup ; ffmpeg est embarqué (`_internal\ffmpeg\ffmpeg.exe`) |
| Téléchargement bloqué sur un site | URL privée / géobloquée | Vérifier que la vidéo est accessible sans connexion |
| Un `.part` visible | Ancienne version 1.0.0 | Utiliser la 1.0.1 : les temporaires sont dans `.fluxgrab-tmp` et nettoyés au démarrage |

---

*Créé par Sam Web Business Services (SWBS) — Olltaterfx*
