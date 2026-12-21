"""Run from the project root after initializing and seeding the database."""
from base64 import b64encode
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from flask import render_template
from app.models import Product, YouTubeVideo
from wsgi import app

portrait = Path("app/static/img/creator.png")
# Package local AVIF assets for offline product previews.
photos = sorted(Path("app/static/img").glob("*.avif"))
out = Path("output")
out.mkdir(exist_ok=True)
with app.test_request_context("/"):
    product = Product.query.filter_by(asin="B0DCZ3WDTB", publication_status="published").one()
    videos = YouTubeVideo.query.filter_by(is_published=True).order_by(
        YouTubeVideo.created_at.desc(), YouTubeVideo.id.desc()).all()
    html = render_template("main/landing.html", videos=videos, standalone=True, portrait=b64encode(portrait.read_bytes()).decode("ascii"), products=Product.query.filter_by(publication_status="published").order_by(Product.name).all(), product=product,
                           css=Path("app/static/css/pick.css").read_text(encoding="utf-8-sig"))
    for photo in photos:
        src = "/static/img/" + photo.name
        if src in html:
            data = b64encode(photo.read_bytes()).decode("ascii")
            html = html.replace(f'src="{src}"', f'src="data:image/avif;base64,{data}"')
    (out / "index.html").write_text(html, encoding="utf-8")
    Path("storefront").mkdir(exist_ok=True)
    Path("storefront/index.html").write_text(html, encoding="utf-8")
with ZipFile(out / "vyro-static.zip", "w", ZIP_DEFLATED) as bundle:
    bundle.write(out / "index.html", "index.html")
with ZipFile(out / "vyro-vps.zip", "w", ZIP_DEFLATED) as bundle:
    bundle.write(portrait)
    for photo in photos:
        bundle.write(photo)
    for root in ("app", "migrations"):
        for path in Path(root).rglob("*"):
            if path.is_file() and not {"__pycache__", "uploads"}.intersection(path.parts) and path.suffix in {".html",".js",".css",".svg",".xml",".py",".ini",".mako"}:
                bundle.write(path)
    for name in ("wsgi.py","requirements.txt","export_site.py","HOSTINGER.md","import_catalog.py"):
        bundle.write(name)


