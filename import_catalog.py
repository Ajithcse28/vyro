"""Add the supplied Amazon India catalog once, preserving existing edits."""
import re
from app.extensions import db
from app.models import Category, Product
from app.services.affiliate import validate_and_build_affiliate_url
from wsgi import app

items = [
    ("B0DZVQY398", "Personal Care", "Deconstruct Lightweight Sunscreen", "Compare the pack size and sunscreen formulation before choosing a variant."),
    ("B000OCFFMW", "Tools", "Fluke 115 True RMS Multimeter", "Check the measurement ranges and included test leads."),
    ("B097FZTGXZ", "Other Picks", "Amazon India item B097FZTGXZ", "Open the Amazon listing to check the product name and options."),
    ("B0FMDL81GS", "Audio", "OnePlus Nord Buds 3r", "Wireless earbuds in Ash Black. Check the included ear tip sizes."),
    ("B07MD4YBR4", "Photography", "Digitek Adjustable Ring Light", "Adjust brightness and colour temperature for photos and video."),
    ("B088GXTJM3", "Photography", "DLS-9FEET Aluminium Light Stand", "A portable photography stand. Check mounting compatibility with your light."),
    ("B0CKW71QPF", "Computer Accessories", "USB-C Hub with Ethernet", "Check the port selection and compatibility with your laptop."),
    ("B0DBGP48NW", "Audio", "realme Buds T310", "Wireless in-ear earbuds in Vibrant Black with active noise cancellation."),
    ("B00XJC7HUW", "Tools", "Stanley STST512114 Tool Bag", "A 12-inch open-mouth bag for carrying hand tools."),
    ("B01MZGYYCF", "Tools", "Stanley 69-257 Imperial Allen Key Set", "A 12-piece set for imperial hex fasteners."),
    ("B082WHFCDQ", "Tools", "Stanley STMT60807-8 Phillips Screwdriver", "PH1 tip with a 200 mm shaft and cushion grip."),
    ("B07TVJ3RQH", "Tools", "Stanley STMT60833-8 Screwdriver", "Compare the tip profile and shaft length with your fasteners."),
    ("B00QRYKY72", "Tools", "Taparia 974 Stubby Screwdriver", "A short two-in-one driver for tight spaces."),
    ("B00LGE4DOS", "Tools", "Taparia 904 Two-in-One Screwdriver", "A steel driver with two tip options."),
    ("B003AY3Q9A", "Tools", "2462 Socket and Repair Kit", "A 46-piece combination set. Check the socket sizes before ordering."),
    ("B07TDX29F6", "Tools", "Torx Key Set", "L-shaped star keys in a yellow holder. Check the sizes against your fasteners."),
    ("B0DL61V1LH", "Tools", "Bistilite Diagonal Cutters", "Stainless steel cutters for jewellery and fine wire work."),
    ("B00LGE1SRS", "Tools", "Taparia 1420-8 Long Nose Pliers", "Long jaws for gripping small parts in narrow spaces."),
    ("B0BFRJ51BQ", "Footwear", "Liberty Lightweight Safety Shoes", "Check the size chart and model specifications on Amazon India."),
]

PRODUCT_PHOTOS = {
    "B07TDX29F6": "/static/img/61Q6mzjZsXL.avif",
    "B0DL61V1LH": "/static/img/613qHDJIejL.avif",
}


def slug(text):
    return re.sub("[^a-z0-9]+", "-", text.lower()).strip("-")

with app.app_context():
    for asin, group, name, summary in items:
        existing = Product.query.filter_by(asin=asin).first()
        photo = PRODUCT_PHOTOS.get(asin)
        if existing:
            if photo and not existing.primary_image_src:
                existing.image_url = photo
            if asin == "B07TDX29F6" and existing.name == "Amazon India item B07TDX29F6":
                existing.name = name
                existing.short_description = existing.description = summary
                existing.category_id = Category.query.filter_by(slug="tools").one().id
            continue
        cat = Category.query.filter_by(slug=slug(group)).first()
        if not cat:
            cat = Category(name=group, slug=slug(group), sort_order=99 if group=="Other Picks" else 2)
            db.session.add(cat)
            db.session.flush()
        ok, url, affiliate, error = validate_and_build_affiliate_url(
            f"https://www.amazon.in/dp/{asin}", asin, app.config["AMAZON_AFFILIATE_TAG"])
        if not ok:
            raise ValueError(error)
        db.session.add(Product(name=name, slug=slug(name), image_url=photo, asin=asin, category_id=cat.id,
            amazon_url=url, affiliate_url=affiliate, short_description=summary,
            description=summary, publication_status="published"))
    db.session.commit()
    print(Product.query.filter_by(publication_status="published").count(), "published")
