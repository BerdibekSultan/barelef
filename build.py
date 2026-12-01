#!/usr/bin/env python3
"""
Сайтты құрастыру скрипті.

content/ папкасын сканерлейді, суреттерді оңтайландырады, пікірлерді оқиды
және _site/ папкасына дайын сайтты (content.js арқылы) жазады.

Қолдану:
    python build.py            # _site/ жасайды
    python build.py --serve    # жасап, http://localhost:8000 ашады
GitHub Actions бұл скриптті әр push сайын өзі іске қосады.
"""
import argparse
import functools
import http.server
import json
import re
import shutil
import socketserver
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Pillow керек: pip install pillow")

try:  # iPhone HEIC суреттері үшін (міндетті емес)
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
CONTENT = ROOT / "content"

SECTIONS = ("barelief", "rospis")
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
VID_EXT = {".mp4", ".webm", ".m4v", ".mov"}

MAX_FULL = 2000          # үлкейтілген суреттің ең ұзын жағы (px)
MAX_FULL_BYTES = 1_500_000
THUMB_PX = 1000          # торға арналған кіші нұсқа
THUMB_IF_BYTES = 350_000

# Көшіргенде сайтқа кірмейтіндер
SKIP_TOP = {"content", "_site", "build.py", "README.md", "__pycache__", "node_modules"}

JUNK_WORDS = {
    "img", "dsc", "dscn", "pxl", "mvimg", "vid", "image", "photo", "video",
    "whatsapp", "screenshot", "at", "wa", "copy", "jpeg", "jpg", "png", "heic",
}


def warn(msg, file=None):
    if file:
        print(f"::warning file={file}::{msg}")
    else:
        print(f"::warning::{msg}")


# ───────────────────────── git күндері (жаңалары жоғарыда болу үшін) ─────────────────────────
def git_added_dates():
    try:
        out = subprocess.run(
            ["git", "-c", "core.quotepath=false", "log", "--diff-filter=A",
             "--no-renames", "--relative", "--name-only", "--format=%ct"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout
    except Exception:
        return {}
    dates, ts = {}, None
    for line in out.splitlines():
        line = line.rstrip("\r\n")
        if not line.strip():
            continue
        if line.isdigit():
            ts = int(line)
        elif ts is not None and line not in dates:
            dates[line] = ts          # log жаңадан ескіге қарай: бірінші кездескені — соңғы қосылған
    return dates


GIT_DATES = {}


def added_ts(path: Path) -> int:
    rel = path.relative_to(ROOT).as_posix()
    return GIT_DATES.get(rel) or int(path.stat().st_mtime)


NUM_PREFIX = re.compile(r"^(\d{1,3})[\s._\-]+")


def sort_key(path: Path):
    """Нөмірсіз файлдар (жаңалары) — жоғарыда, соңғы қосылғаны бірінші.
    Нөмірмен басталатындар (01-, 02-...) — олардан кейін, нөмір ретімен."""
    m = NUM_PREFIX.match(path.name)
    if m:
        return (1, int(m.group(1)), path.name.lower())
    return (0, -added_ts(path), path.name.lower())


# ───────────────────────── тақырыптар ─────────────────────────
def cap_first(s):
    return s[:1].upper() + s[1:] if s else s


def derive_caption(stem):
    """Файл атынан тақырып: '03-Ескі базар__Старый базар.jpg' -> (kk, ru)."""
    s = re.sub(r"^\d+[\s._\-]+", "", stem)
    tokens = re.findall(r"[^\W\d_]+", s.lower())
    if not tokens or all(t in JUNK_WORDS for t in tokens):
        return "", ""
    parts = s.split("__", 1)
    clean = lambda x: cap_first(re.sub(r"[\s_\-]+", " ", x).strip())
    kk = clean(parts[0])
    ru = clean(parts[1]) if len(parts) > 1 else kk
    return kk, ru


def load_captions(folder: Path):
    p = folder / "captions.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("JSON объект болуы керек { ... }")
        return data
    except Exception as e:
        warn(f"captions.json оқылмады ({e}). Тақырыптар файл атынан алынады.", p.relative_to(ROOT).as_posix())
        return {}


def caption_for(caps, path: Path):
    meta = caps.get(path.name) or caps.get(path.stem) or {}
    kk, ru = derive_caption(path.stem)
    kk = meta.get("kk", kk)
    ru = meta.get("ru", ru)
    kk, ru = kk or ru, ru or kk
    return meta, kk or "", ru or ""


# ───────────────────────── суреттер ─────────────────────────
def to_rgb(im):
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.getchannel("A"))
        return bg
    return im.convert("RGB")


def url(rel: str) -> str:
    return quote(rel, safe="/")


def process_image(src: Path, dst_dir: Path, rel_dir: str):
    """Суретті _site-қа көшіреді (қажет болса кішірейтеді). dict қайтарады немесе None."""
    size = src.stat().st_size
    try:
        with Image.open(src) as im:
            w, h = im.size
            if im.getexif().get(0x0112, 1) in (5, 6, 7, 8):
                w, h = h, w
            ext = src.suffix.lower()
            need_resize = max(w, h) > MAX_FULL or size > MAX_FULL_BYTES or ext in (".heic", ".heif")
            need_thumb = max(w, h) > THUMB_PX or size > THUMB_IF_BYTES
            dst_dir.mkdir(parents=True, exist_ok=True)

            out_name = src.name
            base = None
            if need_resize or need_thumb:
                base = ImageOps.exif_transpose(im)

            if need_resize:
                out_name = src.stem + ".jpg"
                full = to_rgb(base)
                full.thumbnail((MAX_FULL, MAX_FULL), Image.LANCZOS)
                full.save(dst_dir / out_name, "JPEG", quality=85, optimize=True, progressive=True)
                w, h = full.size
                base = full
            else:
                shutil.copy2(src, dst_dir / out_name)

            thumb_rel = f"{rel_dir}/{out_name}"
            if need_thumb:
                t = to_rgb(base)
                t.thumbnail((THUMB_PX, THUMB_PX), Image.LANCZOS)
                (dst_dir / "thumbs").mkdir(exist_ok=True)
                t_name = Path(out_name).stem + ".jpg"
                t.save(dst_dir / "thumbs" / t_name, "JPEG", quality=80, optimize=True, progressive=True)
                thumb_rel = f"{rel_dir}/thumbs/{t_name}"
    except Exception as e:
        warn(f"Сурет оқылмады, өткізіп жіберілді: {e}", src.relative_to(ROOT).as_posix())
        return None
    return {"src": url(f"{rel_dir}/{out_name}"), "thumb": url(thumb_rel), "w": w, "h": h}


def bento_class(w, h, state):
    r = w / h
    if r >= 1.9:
        return "w"
    if r < 0.85:
        return "t"
    if r >= 1.15:
        return "big"
    state["sq"] += 1
    return "big" if state["sq"] % 2 == 1 else ""


def build_photos(folder: Path, grid=True):
    items = []
    if not folder.is_dir():
        return items
    caps = load_captions(folder)
    rel_dir = folder.relative_to(ROOT).as_posix()
    files = [p for p in folder.iterdir()
             if p.is_file() and p.suffix.lower() in IMG_EXT and not p.name.startswith(("_", "."))]
    state = {"sq": 0}
    for p in sorted(files, key=sort_key):
        info = process_image(p, OUT / rel_dir, rel_dir)
        if not info:
            continue
        meta, kk, ru = caption_for(caps, p)
        item = dict(info)
        if kk or ru:
            item["kk"], item["ru"] = kk, ru
        item["alt"] = meta.get("alt") or ru or kk or ""
        if meta.get("pos"):
            item["pos"] = meta["pos"]
        if grid:
            item["cls"] = meta["cls"] if "cls" in meta else bento_class(info["w"], info["h"], state)
        items.append(item)
    return items


# ───────────────────────── видеолар ─────────────────────────
def build_videos(folder: Path):
    items = []
    if not folder.is_dir():
        return items
    caps = load_captions(folder)
    rel_dir = folder.relative_to(ROOT).as_posix()
    files = [p for p in folder.iterdir()
             if p.is_file() and p.suffix.lower() in VID_EXT and not p.name.startswith(("_", "."))]
    (OUT / rel_dir).mkdir(parents=True, exist_ok=True)
    for p in sorted(files, key=sort_key):
        mb = p.stat().st_size / 1_000_000
        rel = p.relative_to(ROOT).as_posix()
        if mb > 50:
            warn(f"Видео {mb:.0f} МБ — ауыр. 50 МБ-тан кіші болғаны жақсы (сайт баяу ашылады).", rel)
        if p.suffix.lower() == ".mov":
            warn(".mov кейбір браузерде ойнамайды. .mp4 (H.264) форматын қолданыңыз.", rel)
        shutil.copy2(p, OUT / rel_dir / p.name)
        meta, kk, ru = caption_for(caps, p)
        item = {"src": url(f"{rel_dir}/{p.name}")}
        if kk or ru:
            item["kk"], item["ru"] = kk, ru
        if meta.get("start"):
            item["start"] = meta["start"]
        items.append(item)
    return items


# ───────────────────────── пікірлер ─────────────────────────
HEAD_KEYS = {
    "name": "name", "аты": "name", "имя": "name", "ат": "name",
    "stars": "stars", "баға": "stars", "оценка": "stars", "рейтинг": "stars",
    "type": "kind", "түрі": "kind", "тип": "kind", "kind": "kind", "жұмыс": "kind", "работа": "kind",
    "date": "date", "күні": "date", "дата": "date",
}
HEAD_RE = re.compile(r"^\s*([^\W\d_]+)\s*[:=]\s*(.*)$", re.UNICODE)


def parse_stars(v):
    v = str(v)
    if "★" in v:
        return max(1, min(5, v.count("★")))
    m = re.search(r"\d+(?:[.,]\d+)?", v)
    return max(1, min(5, round(float(m.group().replace(",", "."))))) if m else 5


def parse_kind(v):
    v = str(v).strip().lower()
    if v.startswith(("bar", "бар")):
        return "bar"
    if v.startswith(("ros", "рос")):
        return "ros"
    return ""


def parse_date(v):
    v = str(v).strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", v)
    if m:
        return f"{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}"
    m = re.match(r"^(\d{1,2})[./](\d{1,2})[./](\d{4})", v)
    if m:
        return f"{int(m[3]):04d}-{int(m[2]):02d}-{int(m[1]):02d}"
    return ""


def iso_from_ts(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def review_from_dict(d, path: Path):
    d = {HEAD_KEYS.get(str(k).lower(), str(k).lower()): v for k, v in d.items()}
    text = str(d.get("text", "")).strip()
    if not text:
        warn("Пікір мәтіні бос, өткізіп жіберілді.", path.relative_to(ROOT).as_posix())
        return None
    name = str(d.get("name", "")).strip() or cap_first(re.sub(r"[\s_\-]+", " ", path.stem).strip())
    return {
        "name": name[:60],
        "stars": parse_stars(d.get("stars", 5)),
        "kind": parse_kind(d.get("kind", "")),
        "date": parse_date(d.get("date", "")) or iso_from_ts(added_ts(path)),
        "text": text[:1500],
    }


def read_review(path: Path):
    raw = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        rows = data if isinstance(data, list) else [data]
        return [r for r in (review_from_dict(d, path) for d in rows if isinstance(d, dict)) if r]
    head, lines, i = {}, raw.split("\n"), 0
    while i < len(lines):
        if not lines[i].strip() and not head:
            i += 1
            continue
        m = HEAD_RE.match(lines[i])
        key = HEAD_KEYS.get(m.group(1).lower()) if m else None
        if not key:
            break
        head[key] = m.group(2).strip()
        i += 1
    head["text"] = "\n".join(lines[i:]).strip()
    r = review_from_dict(head, path)
    return [r] if r else []


def build_reviews():
    folder = CONTENT / "reviews"
    reviews, shots = [], []
    if not folder.is_dir():
        return reviews, shots
    for p in folder.iterdir():
        if not p.is_file() or p.name.startswith(("_", ".")) or p.suffix.lower() not in {".txt", ".md", ".json"}:
            continue
        if p.name.lower().startswith("readme"):
            continue
        try:
            reviews += read_review(p)
        except Exception as e:
            warn(f"Пікір оқылмады ({e}).", p.relative_to(ROOT).as_posix())
    reviews.sort(key=lambda r: r["date"], reverse=True)
    shots = build_photos(folder / "screenshots", grid=False)
    return reviews, shots


# ───────────────────────── сайтты жинау ─────────────────────────
def copy_static():
    def ignore(dirpath, names):
        if Path(dirpath) == ROOT:
            return [n for n in names if n in SKIP_TOP or n.startswith(".")]
        return [n for n in names if n.startswith(".") or n == "__pycache__"]
    shutil.copytree(ROOT, OUT, ignore=ignore)


def main():
    global GIT_DATES
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="", help="сайттың толық адресі (og:image үшін), мыс. https://user.github.io/repo/")
    ap.add_argument("--serve", action="store_true", help="жасаған соң localhost:8000-де ашу")
    args = ap.parse_args()

    GIT_DATES = git_added_dates()
    if OUT.exists():
        shutil.rmtree(OUT)
    copy_static()

    data = {"sections": {}, "reviews": [], "reviewShots": []}
    for sec in SECTIONS:
        data["sections"][sec] = {
            "photos": build_photos(CONTENT / sec / "photos"),
            "videos": build_videos(CONTENT / sec / "videos"),
        }
    data["reviews"], data["reviewShots"] = build_reviews()

    stamp = str(int(time.time()))
    (OUT / "content.js").write_text(
        "window.SITE_CONTENT=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";",
        encoding="utf-8",
    )

    html_path = OUT / "index.html"
    html = html_path.read_text(encoding="utf-8")
    html = html.replace('src="content.js"', f'src="content.js?v={stamp}"')
    og = ""
    if args.base_url:
        base = args.base_url if args.base_url.endswith("/") else args.base_url + "/"
        og = (
            '<meta property="og:type" content="website">\n'
            '<meta property="og:title" content="Sultan Barelef — барельеф и роспись, Алматы">\n'
            '<meta property="og:description" content="Қолмен жасалған барельеф пен қабырға суреті. Ручной барельеф и роспись стен.">\n'
            f'<meta property="og:image" content="{base}thumb.jpg">\n'
            f'<meta property="og:url" content="{base}">'
        )
    html = html.replace("<!--OG-->", og)
    html_path.write_text(html, encoding="utf-8")

    # қорытынды
    for sec in SECTIONS:
        s = data["sections"][sec]
        print(f"{sec:9} фото: {len(s['photos']):3}   видео: {len(s['videos']):3}")
    print(f"reviews   пікір: {len(data['reviews']):3}   скриншот: {len(data['reviewShots']):3}")
    print(f"Дайын: {OUT}")

    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
        socketserver.TCPServer.allow_reuse_address = True
        with socketserver.TCPServer(("", 8000), handler) as httpd:
            print("Ашыңыз: http://localhost:8000   (тоқтату: Ctrl+C)")
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
