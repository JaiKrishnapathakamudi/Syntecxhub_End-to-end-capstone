"""
build_dashboard.py
-------------------
Inlines styles.css, vendor/chart.umd.min.js, data.js, and app.js directly
into index.html, producing a single, fully self-contained file with zero
external file dependencies.

Why: index.html previously loaded its CSS/JS via relative <script src="...">
/ <link href="..."> tags. That's fine when the whole dashboard/ folder is
served together (a local web server, GitHub Pages, etc.) or opened via
file:// — both were tested and work. But some preview/sandbox contexts only
render the single HTML file they're given and never fetch its sibling
files, silently leaving the page in its empty "Loading…" state. Inlining
everything removes that failure mode entirely: the file works no matter
how it's opened, previewed, or hosted.

Source of truth for hand-editing: index.template.html, styles.css,
app.js, data.js, vendor/chart.umd.min.js.
Generated output (do not hand-edit): index.html.

Run after changing any dashboard source file:
    python src/build_dashboard.py
"""

import re

ROOT = "/".join(__file__.replace("\\", "/").split("/")[:-2]) or "."
DASH = f"{ROOT}/dashboard"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def build():
    template = read(f"{DASH}/index.template.html")
    styles = read(f"{DASH}/styles.css")
    chartjs = read(f"{DASH}/vendor/chart.umd.min.js")
    data = read(f"{DASH}/data.js")
    app = read(f"{DASH}/app.js")

    # Guard against accidentally breaking out of the <script>/<style> tags
    for name, src in [("chartjs", chartjs), ("data", data), ("app", app)]:
        if "</script" in src.lower():
            raise ValueError(f"{name}.js contains a literal '</script' — cannot safely inline")

    out = template
    out = out.replace("/*__INLINE_STYLES__*/", styles)
    out = out.replace("/*__INLINE_CHARTJS__*/", chartjs)
    out = out.replace("/*__INLINE_DATA__*/", data)
    out = out.replace("/*__INLINE_APP__*/", app)

    remaining = re.findall(r"__INLINE_\w+__", out)
    if remaining:
        raise ValueError(f"Unreplaced placeholders remain: {remaining}")

    with open(f"{DASH}/index.html", "w", encoding="utf-8") as f:
        f.write(out)

    import os
    size_kb = os.path.getsize(f"{DASH}/index.html") / 1024
    print(f"Wrote {DASH}/index.html ({size_kb:,.0f} KB, fully self-contained)")


if __name__ == "__main__":
    build()
