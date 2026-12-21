"""Products, category browsing, product details, and search routes."""

from flask import abort, render_template, request
from flask_login import current_user
from sqlalchemy import case, desc, or_

from app.blueprints.products import products_bp
from app.models import Category, Product


def _apply_product_filters(query, *, q: str, category_slug: str, sort_by: str):
    """Apply search query, category slug filter, and verified-price-aware sorting."""
    if category_slug:
        query = query.join(Category).filter(Category.slug == category_slug)

    if q:
        like_term = f"%{q}%"
        query = query.filter(
            or_(
                Product.name.ilike(like_term),
                Product.short_description.ilike(like_term),
                Product.description.ilike(like_term),
                Product.asin.ilike(like_term),
            )
        )

    verified_rank = case(
        (
            (Product.price_verification_status == "verified") & (Product.price.isnot(None)),
            0,
        ),
        else_=1,
    )

    if sort_by == "price_asc":
        query = query.order_by(verified_rank.asc(), Product.price.asc(), Product.id.desc())
    elif sort_by == "price_desc":
        query = query.order_by(verified_rank.asc(), Product.price.desc(), Product.id.desc())
    elif sort_by == "name":
        query = query.order_by(Product.name.asc())
    else:
        query = query.order_by(desc(Product.is_featured), desc(Product.created_at), desc(Product.id))

    return query


@products_bp.route("/products")
def list_products():
    """Public product discovery catalog with category filter, search, and verified-price sort."""
    q = request.args.get("q", "").strip()
    category_slug = request.args.get("category", "").strip()
    sort_by = request.args.get("sort", "latest").strip()

    query = Product.query.filter_by(publication_status="published")
    query = _apply_product_filters(query, q=q, category_slug=category_slug, sort_by=sort_by)

    products = query.all()
    categories = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()
    active_category = (
        Category.query.filter_by(slug=category_slug).first() if category_slug else None
    )
    has_verified_prices = any(p.has_verified_price for p in products)

    return render_template(
        "products/list.html",
        products=products,
        categories=categories,
        active_category=active_category,
        q=q,
        sort_by=sort_by,
        has_verified_prices=has_verified_prices,
    )


@products_bp.route("/products/<slug>")
def detail(slug: str):
    """Product detail page with specifications, price verification info, and affiliate CTA."""
    product = Product.query.filter_by(slug=slug).first_or_404()

    is_admin_preview = bool(current_user.is_authenticated and getattr(current_user, "is_admin", False))
    if not product.is_published and not is_admin_preview:
        abort(404)

    related_products = (
        Product.query.filter(
            Product.publication_status == "published",
            Product.category_id == product.category_id,
            Product.id != product.id,
        )
        .order_by(desc(Product.created_at))
        .limit(3)
        .all()
    )

    return render_template(
        "products/detail.html",
        product=product,
        related_products=related_products,
        is_admin_preview=is_admin_preview and not product.is_published,
    )


@products_bp.route("/categories")
def categories():
    """Browse all VYRO product categories."""
    category_list = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()
    return render_template("products/categories.html", categories=category_list)


@products_bp.route("/categories/<slug>")
def category_detail(slug: str):
    """Category-specific product listing page."""
    category = Category.query.filter_by(slug=slug).first_or_404()
    sort_by = request.args.get("sort", "latest").strip()
    query = Product.query.filter_by(publication_status="published", category_id=category.id)
    query = _apply_product_filters(query, q="", category_slug="", sort_by=sort_by)
    products = query.all()
    categories_all = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()

    return render_template(
        "products/list.html",
        products=products,
        categories=categories_all,
        active_category=category,
        q="",
        sort_by=sort_by,
        has_verified_prices=any(p.has_verified_price for p in products),
    )


@products_bp.route("/search")
def search():
    """Dedicated search results page with clean empty-state handling."""
    q = request.args.get("q", "").strip()
    category_slug = request.args.get("category", "").strip()
    sort_by = request.args.get("sort", "latest").strip()

    categories_all = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()
    products = []
    if q or category_slug:
        query = Product.query.filter_by(publication_status="published")
        query = _apply_product_filters(query, q=q, category_slug=category_slug, sort_by=sort_by)
        products = query.all()

    return render_template(
        "products/search.html",
        products=products,
        categories=categories_all,
        q=q,
        category_slug=category_slug,
        sort_by=sort_by,
    )
