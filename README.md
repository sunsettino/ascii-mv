# ascii-mv

Play any song's official music video as **colored ASCII art** directly in your terminal — synced live with Spotify. Auto-detects song changes, handles ads, zero interruptions.

```
    ░█████╗░░██████╗░█████╗░██╗██╗
    ██╔══██╗██╔════╝██╔══██╗██║██║
    ███████║╚█████╗░██║░░╚═╝██║██║
    ██╔══██║░╚═══██╗██║░░██╗██║██║
    ██║░░██║██████╔╝╚█████╔╝██║█████╗

       M U S I C  V I D E O  P L A Y E R
      Spotify → YouTube → ASCII in terminal

  by @authverify on Discord
```

---

## Features

- Detects current Spotify track automatically
- Finds and downloads the official music video from YouTube
- Renders every frame as 24-bit color ASCII art in your terminal
- Syncs video position to Spotify playback in real time (no local audio output)
- **Auto-detects song skips / changes** — downloads and plays the new video immediately, no prompts
- **Ad detection** — displays a full-terminal ASCII "ADV DETECTED" screen while Spotify plays ads
- Credentials saved on first launch — never asked again
- Single `.exe` — no Python needed on the end machine

---

## Requirements

| Tool | Notes |
|------|-------|
| Python 3.10–3.14 | [python.org](https://python.org/downloads) |
| Spotify Developer App | Free — [dashboard](https://developer.spotify.com/dashboard) |
| Windows Terminal | Strongly recommended for 24-bit color |

---

## Setup

### 1 — Spotify credentials

1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard)
2. Create a new app (any name)
3. Open the app settings → add this Redirect URI:
   ```
   http://127.0.0.1:8888/callback
   ```
4. Copy **Client ID** and **Client Secret**

> ⚠️ Spotify enforced stricter URI validation in April 2025. Use `http://127.0.0.1:8888/callback` exactly — `localhost` is rejected.

### 2 — Build the exe

```bat
build.bat
```

Installs all dependencies and produces `dist\ascii_mv.exe`.

### 3 — First run

```bat
dist\ascii_mv.exe
```

Enter Client ID and Client Secret once. Saved to `config.json` — never asked again.

---

## Usage

1. Run `ascii_mv.exe`
2. Start a song on Spotify
3. Type `1` + ENTER
4. Video downloads automatically and starts playing
5. Skip a track on Spotify → new video loads automatically
6. Ad plays on Spotify → "ADV DETECTED" screen appears, resumes on next song
7. `Ctrl+C` to quit

> **Tip:** Use Windows Terminal, set font size to 6–8, and go fullscreen for maximum detail.

---

## Configuration

`config.json` is created next to the exe on first launch:

```json
{
  "spotify_client_id": "...",
  "spotify_client_secret": "...",
  "spotify_redirect_uri": "http://127.0.0.1:8888/callback",
  "fps_limit": 12,
  "color": true,
  "density": "normal",
  "max_height": 480
}
```

| Key | Values | Description |
|-----|--------|-------------|
| `fps_limit` | 6–24 | Frames per second rendered |
| `color` | `true` / `false` | 24-bit ANSI color or plain ASCII |
| `density` | `"normal"` / `"dense"` | Character set detail level |
| `max_height` | 240 / 360 / 480 / 720 | Max video resolution to download |

---

## Troubleshooting

**Redirect URI rejected by Spotify**
Use exactly `http://127.0.0.1:8888/callback` — not `localhost`.

**Build fails on Python 3.14 (`pygame` wheel error)**
The build script uses `pygame-ce` (Community Edition), which has prebuilt wheels for Python 3.13/3.14.

**PyInstaller error: "do not run from system32"**
`build.bat` uses `cd /d "%~dp0"` to fix this. If it still happens, open a terminal in the project folder manually and run PyInstaller from there.

**Colors not showing**
Use **Windows Terminal** from the Microsoft Store. Classic `cmd.exe` does not support 24-bit ANSI.

**Video is choppy**
Lower `fps_limit` to `8` in `config.json`. Reduce terminal font size so fewer characters are rendered per frame.

**Song not detected after typing 1**
Make sure Spotify is actively playing (not paused). The app polls `currently_playing` — paused tracks return no state.

**Ad screen stuck**
The app polls every 3 seconds. It will auto-resume as soon as Spotify returns a normal track.

---

## How it works

```
Spotify API  →  current track ID + progress_ms (polled every 2s)
     ↓
Track change detected  →  background thread signals stop to player
     ↓
yt-dlp  →  YouTube search + download (best mp4 ≤ 480p)
     ↓
OpenCV  →  frame extraction at target fps
     ↓
numpy   →  brightness map → ASCII character index
     ↓
ANSI escape codes  →  24-bit RGB color per character
     ↓
stdout  →  cursor-homed frame written each tick
     ↓
Spotify poll  →  every 2s re-align video frame to playback_ms
```

---

## Credits

Made by **@authverify** on Discord
⭐ If you like it, star the repo — [github.com/sunsettino/ascii-mv](https://github.com/sunsettino/ascii-mv)
