"""Copy audio/analysis.json into the embedded AUDIO_ANALYSIS table in index.html.

Run after editing analysis.json (or after re-running analyze_tracks.py).
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    data = json.loads((ROOT / "audio" / "analysis.json").read_text(encoding="utf-8"))
    compact = {}
    for key, value in data.items():
        compact[key] = {
            "bpm": value["bpm"],
            "key": value["key"],
            "sectionEnds": value["sectionEnds"],
            "beats": value["beats"],
        }
    js = "const AUDIO_ANALYSIS = " + json.dumps(compact, ensure_ascii=False, separators=(",", ":")) + ";"
    html_path = ROOT / "index.html"
    html = html_path.read_text(encoding="utf-8")
    pattern = re.compile(r"const AUDIO_ANALYSIS = .*?\nlet theme = THEMES\.wind;", re.S)
    if pattern.search(html):
        html = pattern.sub(js + "\nlet theme = THEMES.wind;", html, count=1)
    else:
        marker = "const AUDIO_ANALYSIS = "
        if marker not in html:
            raise SystemExit("AUDIO_ANALYSIS marker not found in index.html")
        start = html.index(marker)
        end = html.index("\nlet theme = THEMES.wind;", start)
        html = html[:start] + js + html[end:]
    html_path.write_text(html, encoding="utf-8")
    print("embedded", len(js), "chars into", html_path)


if __name__ == "__main__":
    main()
