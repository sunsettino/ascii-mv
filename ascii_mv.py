import os, sys, time, shutil, json, subprocess, tempfile, threading
from pathlib import Path

def _bootstrap():
    import importlib.util
    pkgs = {"spotipy":"spotipy>=2.23.0","cv2":"opencv-python","numpy":"numpy",
            "colorama":"colorama","yt_dlp":"yt-dlp"}
    missing = [p for m,p in pkgs.items() if not importlib.util.find_spec(m)]
    if missing:
        print(f"Installing: {', '.join(missing)}")
        subprocess.check_call([sys.executable,"-m","pip","install","--quiet"]+missing)

_bootstrap()

import spotipy
from spotipy.oauth2 import SpotifyOAuth
import cv2, numpy as np, colorama, yt_dlp
from colorama import Fore, Style

colorama.init()

BASE_DIR    = Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"
CACHE_PATH  = BASE_DIR / ".spotify_cache"

ASCII_NORMAL = " .,:;+*?%S#@"
ASCII_DENSE  = " .'`^,:;Il!i~+_-?][}{1)(|tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@"

DEFAULTS = {
    "spotify_client_id":     "",
    "spotify_client_secret": "",
    "spotify_redirect_uri":  "http://127.0.0.1:8888/callback",
    "fps_limit":             12,
    "color":                 True,
    "density":               "normal",
    "max_height":            480,
}

ADV_ART = [
    "   ██████╗    ██████╗   ██╗   ██╗",
    "   ██╔══██╗   ██╔══██╗  ██║   ██║",
    "   ██████╔╝   ██║  ██║  ╚██╗ ██╔╝",
    "   ██╔══██╗   ██║  ██║   ╚████╔╝ ",
    "   ██║  ██║   ██████╔╝    ╚██╔╝  ",
    "   ╚═╝  ╚═╝   ╚═════╝      ╚═╝   ",
]

def load_config():
    cfg = DEFAULTS.copy()
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg

def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def setup_credentials(cfg):
    if cfg["spotify_client_id"] and cfg["spotify_client_secret"]:
        return cfg
    print(f"\n{Fore.CYAN}  Spotify API Setup{Style.RESET_ALL}")
    print(f"  1. Go to  {Fore.YELLOW}https://developer.spotify.com/dashboard{Style.RESET_ALL}")
    print(f"  2. Create a new app")
    print(f"  3. Add Redirect URI:  {Fore.GREEN}http://127.0.0.1:8888/callback{Style.RESET_ALL}")
    print(f"  4. Paste credentials below:\n")
    cfg["spotify_client_id"]     = input("  Client ID:     ").strip()
    cfg["spotify_client_secret"] = input("  Client Secret: ").strip()
    save_config(cfg)
    print(f"\n{Fore.GREEN}  Credentials saved.{Style.RESET_ALL}\n")
    return cfg

def connect_spotify(cfg):
    return spotipy.Spotify(auth_manager=SpotifyOAuth(
        client_id=cfg["spotify_client_id"],
        client_secret=cfg["spotify_client_secret"],
        redirect_uri=cfg["spotify_redirect_uri"],
        scope="user-read-currently-playing user-read-playback-state",
        cache_path=str(CACHE_PATH),
        open_browser=True,
    ))

def get_spotify_state(sp):
    try:
        pb = sp.current_playback()
        if not pb:
            return None
        kind = pb.get("currently_playing_type","")
        if kind == "ad":
            return {"type":"ad"}
        if not pb.get("is_playing"):
            return {"type":"paused"}
        item = pb.get("item")
        if not item:
            return {"type":"ad"}
        return {
            "type":        "track",
            "id":          item["id"],
            "title":       item["name"],
            "artist":      item["artists"][0]["name"],
            "progress_ms": pb.get("progress_ms", 0),
        }
    except Exception:
        return None

def term_size():
    try:
        s = shutil.get_terminal_size()
        return s.columns, max(5, s.lines - 2)
    except Exception:
        return 80, 40

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def show_adv_screen():
    clear()
    cols, rows = term_size()
    pad_top = max(0, (rows - len(ADV_ART) - 6) // 2)
    lines = ["\n"] * pad_top
    for line in ADV_ART:
        lines.append(f"\x1b[38;2;255;80;80m{line.center(cols)}\x1b[0m")
    lines.append("")
    lines.append(f"\x1b[38;2;255;140;0m{'DETECTED  ·  WAITING FOR NEXT SONG...'.center(cols)}\x1b[0m")
    lines.append("")
    lines.append(f"\x1b[38;2;80;80;80m{'@authverify  ·  github.com/sunsettino/ascii-mv'.center(cols)}\x1b[0m")
    print("\n".join(lines))

def show_searching(title, artist):
    clear()
    cols, rows = term_size()
    pad = max(0, (rows - 6) // 2)
    print("\n" * pad)
    print(f"\x1b[38;2;0;200;255m{'Searching video...'.center(cols)}\x1b[0m")
    print(f"\x1b[38;2;255;255;255m{(artist + '  —  ' + title).center(cols)}\x1b[0m")
    print()

def show_idle():
    clear()
    cols, rows = term_size()
    pad = max(0, (rows - 4) // 2)
    print("\n" * pad)
    print(f"\x1b[38;2;80;80;80m{'Waiting for Spotify playback...'.center(cols)}\x1b[0m")
    print(f"\x1b[38;2;50;50;50m{'@authverify  ·  github.com/sunsettino/ascii-mv'.center(cols)}\x1b[0m")

def download_video(title, artist, out_dir, max_h):
    query   = f"{artist} {title} official music video"
    out_tpl = str(out_dir / "video.%(ext)s")
    last_pct = [-1]
    cols = term_size()[0]

    def progress(d):
        if d.get("status") == "downloading":
            try:
                pct = int(d.get("downloaded_bytes",0) / max(d.get("total_bytes",1),1) * 100)
                if pct > last_pct[0] + 4:
                    last_pct[0] = pct
                    bar  = "█"*(pct//5) + "░"*(20-pct//5)
                    line = f"  [{bar}] {pct:3d}%  {d.get('_speed_str','').strip():>10}"
                    print(f"\r{line.center(cols)}", end="", flush=True)
            except Exception:
                pass

    opts = {
        "format":         f"best[height<={max_h}][ext=mp4]/best[height<={max_h}]/best",
        "outtmpl":        out_tpl,
        "quiet":          True,
        "no_warnings":    True,
        "noplaylist":     True,
        "progress_hooks": [progress],
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(f"ytsearch1:{query}", download=True)
        print()
    except Exception as e:
        print(f"\n  Download failed: {e}")
        return None

    for f in out_dir.iterdir():
        if f.stem == "video" and f.is_file():
            return f
    return None

def frame_to_ascii(frame, cols, rows, color, chars):
    n     = len(chars)
    small = cv2.resize(frame, (cols, rows), interpolation=cv2.INTER_AREA)
    b_ch, g_ch, r_ch = small[:,:,0], small[:,:,1], small[:,:,2]
    lum   = (0.299*r_ch.astype(np.float32) +
             0.587*g_ch.astype(np.float32) +
             0.114*b_ch.astype(np.float32))
    idx   = (lum * ((n-1)/255.0)).astype(np.int32).clip(0, n-1)
    ca    = np.array(list(chars), dtype="<U1")[idx]

    if not color:
        return "\n".join("".join(row) for row in ca)

    r_f, g_f, b_f = r_ch.reshape(-1), g_ch.reshape(-1), b_ch.reshape(-1)
    c_f   = ca.reshape(-1)
    total = cols * rows
    parts = []
    for i in range(total):
        parts.append(f"\x1b[38;2;{r_f[i]};{g_f[i]};{b_f[i]}m{c_f[i]}")
        if (i+1) % cols == 0 and i < total-1:
            parts.append("\n")
    return "".join(parts) + "\x1b[0m"

def play_ascii_video(video_path, cfg, title, artist, sp, start_progress_ms, playing_track_id, stop_evt):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return

    video_fps    = cap.get(cv2.CAP_PROP_FPS) or 24.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_s   = total_frames / video_fps
    fps_limit    = float(min(cfg["fps_limit"], video_fps))
    frame_delay  = 1.0 / fps_limit
    frame_step   = max(1, int(round(video_fps / fps_limit)))
    color        = cfg["color"]
    chars        = ASCII_DENSE if cfg["density"] == "dense" else ASCII_NORMAL

    progress_ms  = start_progress_ms
    poll_time    = time.perf_counter()
    is_playing   = True
    frame_index  = 0

    poll_lock = threading.Lock()

    def poll_loop():
        nonlocal progress_ms, poll_time, is_playing
        while not stop_evt.is_set():
            time.sleep(2)
            try:
                state = get_spotify_state(sp)
                if state is None or state["type"] in ("ad","paused"):
                    stop_evt.set()
                    return
                if state["type"] == "track" and state["id"] != playing_track_id:
                    stop_evt.set()
                    return
                with poll_lock:
                    progress_ms = state["progress_ms"]
                    poll_time   = time.perf_counter()
                    is_playing  = True
            except Exception:
                pass

    threading.Thread(target=poll_loop, daemon=True).start()

    sys.stdout.write("\x1b[?25l\x1b[2J")
    sys.stdout.flush()

    try:
        while not stop_evt.is_set():
            t0 = time.perf_counter()

            with poll_lock:
                elapsed_since_poll = (time.perf_counter() - poll_time) * 1000
                pos_ms = progress_ms + elapsed_since_poll

            target_frame = int((pos_ms / 1000.0) * video_fps)
            if abs(target_frame - frame_index) > int(video_fps * 0.5):
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, target_frame))
                frame_index = target_frame

            ret, frame = cap.read()
            if not ret:
                break
            frame_index += 1

            for _ in range(frame_step - 1):
                cap.grab()
                frame_index += 1

            cols, rows = term_size()
            ascii_str  = frame_to_ascii(frame, cols, rows, color, chars)

            pos_s  = pos_ms / 1000.0
            mm, ss = divmod(int(pos_s), 60)
            dm, ds = divmod(int(duration_s), 60)
            bar_w  = max(0, cols - 32)
            fill   = int(min(pos_s / duration_s, 1.0) * bar_w) if duration_s > 0 else 0
            pbar   = "█"*fill + "░"*(bar_w-fill)

            header = (f"\x1b[0m\x1b[38;2;0;255;160m"
                      f" ♪ {artist[:20]} - {title[:24]}"
                      f"  {mm:02d}:{ss:02d}/{dm:02d}:{ds:02d}"
                      f"  {pbar}\x1b[0m\n")

            sys.stdout.write(f"\x1b[H{header}{ascii_str}")
            sys.stdout.flush()

            elapsed = time.perf_counter() - t0
            wait    = frame_delay - elapsed
            if wait > 0:
                time.sleep(wait)

    except KeyboardInterrupt:
        stop_evt.set()
    finally:
        cap.release()
        sys.stdout.write("\x1b[?25h\x1b[0m\n")
        sys.stdout.flush()

BANNER = f"""
{Fore.CYAN}
    ░█████╗░░██████╗░█████╗░██╗██╗
    ██╔══██╗██╔════╝██╔══██╗██║██║
    ███████║╚█████╗░██║░░╚═╝██║██║
    ██╔══██║░╚═══██╗██║░░██╗██║██║
    ██║░░██║██████╔╝╚█████╔╝██║█████╗

       M U S I C   V I D E O   P L A Y E R
      Spotify  →  YouTube  →  ASCII in terminal

{Fore.WHITE}  by {Fore.YELLOW}@authverify{Fore.WHITE} on Discord
  ⭐ star the repo at {Fore.CYAN}github.com/sunsettino/ascii-mv{Style.RESET_ALL}
"""

def main():
    clear()
    print(BANNER)

    cfg = load_config()
    cfg = setup_credentials(cfg)

    print(f"{Fore.YELLOW}  Connecting to Spotify...{Style.RESET_ALL}")
    try:
        sp = connect_spotify(cfg)
    except Exception as e:
        print(f"{Fore.RED}  Connection failed: {e}{Style.RESET_ALL}")
        input("\n  Press ENTER to exit...")
        return

    print(f"\n  Start your song on Spotify, then type {Fore.WHITE}1{Style.RESET_ALL} and press ENTER:")
    while input("  > ").strip() != "1":
        print(f"  Type 1 and press ENTER when the song is playing.")

    last_track_id = None

    while True:
        state = get_spotify_state(sp)

        if state is None or state["type"] == "paused":
            show_idle()
            time.sleep(3)
            continue

        if state["type"] == "ad":
            show_adv_screen()
            time.sleep(3)
            last_track_id = None
            continue

        tid         = state["id"]
        title       = state["title"]
        artist      = state["artist"]
        progress_ms = state["progress_ms"]

        if tid == last_track_id:
            time.sleep(2)
            continue

        last_track_id = tid
        show_searching(title, artist)

        tmp_dir = Path(tempfile.mkdtemp(prefix="ascii_mv_"))
        try:
            video_path = download_video(title, artist, tmp_dir, cfg["max_height"])
            if not video_path or not video_path.exists():
                show_idle()
                time.sleep(5)
                continue

            state = get_spotify_state(sp)
            if state and state.get("id") == tid:
                progress_ms = state["progress_ms"]

            stop_evt = threading.Event()
            play_ascii_video(video_path, cfg, title, artist, sp, progress_ms, tid, stop_evt)

            if not stop_evt.is_set():
                break

        except KeyboardInterrupt:
            break
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    clear()
    print(f"\n{Fore.CYAN}  Thanks for watching!  ·  @authverify{Style.RESET_ALL}\n")

if __name__ == "__main__":
    main()
