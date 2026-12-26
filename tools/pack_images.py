# -*- coding: utf-8 -*-
"""Упаковывает картинки из src/img в src/images.js (data URL), чтобы единый HTML был автономным."""
import base64
import json
import os

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
IMG_DIR = os.path.join(BASE, "img")

out = {}
for name in sorted(os.listdir(IMG_DIR)):
    if name.lower().endswith(".jpg"):
        with open(os.path.join(IMG_DIR, name), "rb") as f:
            out[name] = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")

with open(os.path.join(BASE, "images.js"), "w", encoding="utf-8") as f:
    f.write("window.SUPPLY_IMG = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")

print("images packed:", len(out), "size KB:", os.path.getsize(os.path.join(BASE, "images.js")) // 1024)
