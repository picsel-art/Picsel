"""Assemble ecran-prix.html : injecte les polices en base64 dans le gabarit."""
import base64, pathlib
here = pathlib.Path(__file__).resolve().parent
fonts = {
    "__ANTON__": "anton-latin-400-normal.woff2",
    "__BARLOW600__": "barlow-condensed-latin-600-normal.woff2",
    "__BARLOW700__": "barlow-condensed-latin-700-normal.woff2",
    "__KAUSHAN__": "kaushan-script-latin-400-normal.woff2",
    "__CAIRO__": "cairo-arabic-800-normal.woff2",
}
html = (here / "ecran-prix.src.html").read_text(encoding="utf-8")
for key, name in fonts.items():
    b64 = base64.b64encode((here / "fonts" / name).read_bytes()).decode()
    html = html.replace(key, "data:font/woff2;base64," + b64)
out = here.parent / "ecran-prix.html"
out.write_text(html, encoding="utf-8")
print(out, len(html) // 1024, "Ko")
