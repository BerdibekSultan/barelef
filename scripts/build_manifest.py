#!/usr/bin/env python3
"""gallery/ папкасындағы файлдарды сканерлеп, gallery/manifest.json жасайды."""
import json, os, re, subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
G = os.path.join(ROOT, 'gallery')
IMG = {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.gif'}
VID = {'.mp4', '.webm', '.m4v'}
FOLDERS = {
    'barelief': ('barelief', IMG),
    'rospis': ('rospis', IMG),
    'barelief_video': ('barelief-video', VID),
    'rospis_video': ('rospis-video', VID),
}

def added_time(rel):
    """Файл git-ке қашан қосылғаны (ең алғашқы коммит). Болмаса — файл уақыты."""
    try:
        out = subprocess.run(
            ['git', 'log', '--diff-filter=A', '--format=%ct', '--', rel],
            cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        if out:
            return int(out[-1])
    except Exception:
        pass
    return int(os.path.getmtime(os.path.join(ROOT, rel)))

def name_caption(fn):
    s = os.path.splitext(fn)[0]
    s = re.sub(r'^\d+[-_. ]*', '', s)
    s = re.sub(r'[-_]+', ' ', s).strip()
    return s[:1].upper() + s[1:]

caps = {}
cp = os.path.join(G, 'captions.json')
if os.path.exists(cp):
    with open(cp, encoding='utf-8') as f:
        caps = json.load(f)

manifest = {}
for key, (folder, exts) in FOLDERS.items():
    items = []
    d = os.path.join(G, folder)
    if os.path.isdir(d):
        for fn in os.listdir(d):
            if os.path.splitext(fn)[1].lower() not in exts:
                continue
            rel = 'gallery/%s/%s' % (folder, fn)
            items.append((added_time(rel), fn, rel))
    items.sort()
    manifest[key] = [
        {'src': rel, 'caption': caps.get(fn, name_caption(fn))}
        for _, fn, rel in items
    ]

with open(os.path.join(G, 'manifest.json'), 'w', encoding='utf-8') as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)
    f.write('\n')
print({k: len(v) for k, v in manifest.items()})
