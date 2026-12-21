"""Main public routes: Home, About, Videos, Contact, Legal pages, Sitemap, Robots."""

from flask import Response, current_app, flash, redirect, render_template, url_for
from sqlalchemy import desc

from app.blueprints.main import main_bp
from app.extensions import db
from app.forms.contact import ContactForm
from app.models import Category, ContactMessage, Product, YouTubeVideo
from app.services.email import send_contact_notification


@main_bp.route("/")
def index():
    """VYRO homepage with featured/latest verified products, categories, creator intro, and videos."""
    featured_products = (
        Product.query.filter_by(publication_status="published", is_featured=True)
        .order_by(desc(Product.updated_at), desc(Product.id))
        .limit(6)
        .all()
    )
    products = (
        Product.query.filter_by(publication_status="published")
        .order_by(desc(Product.created_at), desc(Product.id))
        .all()
    )
    categories = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()
    latest_videos = (
        YouTubeVideo.query.filter_by(is_published=True)
        .order_by(desc(YouTubeVideo.created_at), desc(YouTubeVideo.id))
        .limit(3)
        .all()
    )
    return render_template(
        "main/index.html",
        featured_products=featured_products,
        products=products,
        latest_products=products[:8],
        categories=categories,
        latest_videos=latest_videos,
    )


@main_bp.route("/about")
def about():
    """About VYRO and creator profile page."""
    return render_template("main/about.html")


@main_bp.route("/videos")
def videos():
    """YouTube product reviews and creator channel showcase."""
    video_list = (
        YouTubeVideo.query.filter_by(is_published=True)
        .order_by(desc(YouTubeVideo.created_at), desc(YouTubeVideo.id))
        .all()
    )
    return render_template("main/videos.html", videos=video_list)


@main_bp.route("/contact", methods=["GET", "POST"])
def contact():
    """Validated contact form saving messages into MySQL and emailing the VYRO owner."""
    form = ContactForm()
    if form.validate_on_submit():
        msg = ContactMessage(
            name=form.name.data.strip(),
            email=form.email.data.strip().lower(),
            subject=form.subject.data.strip(),
            message=form.message.data.strip(),
        )
        db.session.add(msg)
        db.session.commit()

        email_sent, _ = send_contact_notification(msg)
        if email_sent:
            flash("Your message has been sent successfully to VYRO.", "success")
        else:
            flash(
                "Your message has been saved, but email notification could not be sent.",
                "warning",
            )
        return redirect(url_for("main.contact"))

    return render_template("main/contact.html", form=form)


@main_bp.route("/privacy-policy")
def privacy():
    """Privacy Policy page."""
    return render_template("main/privacy.html")


@main_bp.route("/terms")
def terms():
    """Terms and Conditions page."""
    return render_template("main/terms.html")


@main_bp.route("/affiliate-disclosure")
def affiliate_disclosure():
    """Amazon Associates affiliate disclosure page."""
    return render_template("main/affiliate_disclosure.html")


@main_bp.route("/sitemap.xml")
def sitemap():
    """Dynamic XML sitemap for search engines."""
    site_url = current_app.config["SITE_URL"]
    static_endpoints = [
        "main.index",
        "products.list_products",
        "products.categories",
        "main.videos",
        "main.about",
        "main.contact",
        "main.privacy",
        "main.terms",
        "main.affiliate_disclosure",
    ]
    static_urls = [f"{site_url}{url_for(ep)}" for ep in static_endpoints]
    published_products = Product.query.filter_by(publication_status="published").all()
    categories = Category.query.all()

    xml_content = render_template(
        "main/sitemap.xml",
        site_url=site_url,
        static_urls=static_urls,
        products=published_products,
        categories=categories,
    )
    return Response(xml_content, mimetype="application/xml")


@main_bp.route("/robots.txt")
def robots():
    """Robots directives protecting admin endpoints and advertising sitemap."""
    site_url = current_app.config["SITE_URL"]
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        f"Sitemap: {site_url}/sitemap.xml",
    ]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")
