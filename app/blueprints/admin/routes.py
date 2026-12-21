"""Admin authentication, dashboard overview, and full CRUD management routes."""

from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_wtf.csrf import CSRFError
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import desc, or_

from app.blueprints.admin import admin_bp
from app.extensions import db
from app.forms.admin import CategoryForm, ProductForm, VideoForm
from app.forms.contact import ReplyForm
from app.services.email import mail_ready, send_contact_reply
from app.forms.auth import AdminLoginForm, ChangePasswordForm
from app.models import Category, ContactMessage, Product, ProductImage, User, YouTubeVideo
from app.models.user import utcnow
from app.services.affiliate import (
    is_authorized_image_url,
    slugify,
    validate_and_build_affiliate_url,
)
from app.services.amazon_paapi import fetch_amazon_item_via_paapi, get_paapi_status
from app.services.uploads import save_authorized_image
from app.services.video_links import video_source


@admin_bp.errorhandler(CSRFError)
def expired_login(error):
    if request.endpoint != "admin.login":
        return error.get_response()
    # Never authenticate or replay the rejected POST. Issue a fresh form.
    flash("Your sign-in form expired. Please enter your credentials again.", "warning")
    return redirect(url_for("admin.login"), code=303)


def admin_required(view_func):
    """Ensure authenticated user is an active administrator."""

    @wraps(view_func)
    @login_required
    def wrapped(*args, **kwargs):
        if not getattr(current_user, "is_admin", False):
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def _is_safe_next_url(target: str | None) -> bool:
    """Prevent open redirect vulnerabilities on login redirects."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def _parse_specifications_text(raw: str | None) -> list[dict[str, str]]:
    """Parse 'Label: Value' lines into structured specification dictionaries."""
    if not raw:
        return []
    specs: list[dict[str, str]] = []
    for line in raw.splitlines():
        cleaned = line.strip()
        if not cleaned or ":" not in cleaned:
            continue
        label, value = cleaned.split(":", 1)
        label = label.strip()
        value = value.strip()
        if label and value:
            specs.append({"label": label, "value": value})
    return specs


def _format_specifications_text(specs: list[dict[str, str]]) -> str:
    return "\n".join(f"{item['label']}: {item['value']}" for item in specs)


def _unique_product_slug(base_slug: str, exclude_id: int | None = None) -> str:
    slug = base_slug
    counter = 2
    while True:
        query = Product.query.filter_by(slug=slug)
        if exclude_id is not None:
            query = query.filter(Product.id != exclude_id)
        if not query.first():
            return slug
        slug = f"{base_slug}-{counter}"
        counter += 1


def _unique_category_slug(base_slug: str, exclude_id: int | None = None) -> str:
    slug = base_slug
    counter = 2
    while True:
        query = Category.query.filter_by(slug=slug)
        if exclude_id is not None:
            query = query.filter(Category.id != exclude_id)
        if not query.first():
            return slug
        slug = f"{base_slug}-{counter}"
        counter += 1


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Independent administrator login endpoint."""
    if current_user.is_authenticated and getattr(current_user, "is_admin", False):
        return redirect(url_for("admin.dashboard"))

    form = AdminLoginForm()
    if request.method == "GET" and current_app.config["SESSION_COOKIE_NAME"] == "vyro_dev_session":
        form.username.data = request.args.get("username", "").strip()[:120]
    if form.validate_on_submit():
        identifier = form.username.data.strip().lower()
        user = User.query.filter(
            or_(User.username == identifier, User.email == identifier)
        ).first()

        if user and user.is_admin and user.check_password(form.password.data):
            user.last_login_at = utcnow()
            db.session.commit()
            login_user(user, remember=form.remember_me.data)
            flash(f"Welcome back, {user.display_name}.", "success")
            next_url = request.args.get("next")
            if _is_safe_next_url(next_url):
                return redirect(next_url)
            return redirect(url_for("admin.dashboard"))

        flash("Invalid credentials or unauthorized account. Check the username and password.", "error")

    return render_template("admin/login.html", form=form)


@admin_bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    """CSRF-protected POST logout."""
    logout_user()
    flash("You have been signed out securely.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@admin_required
def dashboard():
    """Admin overview dashboard with real-time database metrics."""
    total_products = Product.query.count()
    published_products = Product.query.filter_by(publication_status="published").count()
    draft_products = Product.query.filter_by(publication_status="draft").count()
    total_categories = Category.query.count()
    total_messages = ContactMessage.query.count()
    unread_messages = ContactMessage.query.filter_by(is_read=False).count()
    total_videos = YouTubeVideo.query.count()

    recent_products = (
        Product.query.order_by(desc(Product.updated_at), desc(Product.id)).limit(5).all()
    )
    recent_messages = (
        ContactMessage.query.order_by(desc(ContactMessage.created_at), desc(ContactMessage.id))
        .limit(5)
        .all()
    )
    paapi_status = get_paapi_status()

    return render_template(
        "admin/dashboard.html",
        metrics={
            "total_products": total_products,
            "published_products": published_products,
            "draft_products": draft_products,
            "total_categories": total_categories,
            "total_messages": total_messages,
            "unread_messages": unread_messages,
            "total_videos": total_videos,
        },
        recent_products=recent_products,
        recent_messages=recent_messages,
        paapi_status=paapi_status,
    )


@admin_bp.route("/products")
@admin_required
def products():
    """Admin product catalog table."""
    status_filter = request.args.get("status", "all").strip()
    query = Product.query
    if status_filter in {"published", "draft"}:
        query = query.filter_by(publication_status=status_filter)
    product_list = query.order_by(desc(Product.updated_at), desc(Product.id)).all()
    paapi_status = get_paapi_status()
    return render_template(
        "admin/products.html",
        products=product_list,
        status_filter=status_filter,
        paapi_status=paapi_status,
    )


def _populate_category_choices(form: ProductForm) -> None:
    cats = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()
    form.category_id.choices = [(c.id, c.name) for c in cats]


@admin_bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def create_product():
    """Create a new Amazon affiliate product with strict validation."""
    form = ProductForm()
    _populate_category_choices(form)

    if not form.category_id.choices:
        flash("Please create at least one category before adding products.", "warning")
        return redirect(url_for("admin.categories"))

    if form.validate_on_submit():
        asin = form.asin.data.strip().upper()
        if Product.query.filter_by(asin=asin).first():
            form.asin.errors.append(f"A product with ASIN {asin} already exists.")
            return render_template(
                "admin/product_form.html",
                form=form,
                mode="create",
                paapi_status=get_paapi_status(),
            )

        affiliate_tag = current_app.config["AMAZON_AFFILIATE_TAG"]
        ok, clean_amazon_url, affiliate_url, url_err = validate_and_build_affiliate_url(
            form.amazon_url.data, asin, affiliate_tag
        )
        if not ok:
            form.amazon_url.errors.append(url_err or "Invalid Amazon URL.")
            return render_template(
                "admin/product_form.html",
                form=form,
                mode="create",
                paapi_status=get_paapi_status(),
            )

        # Price verification integrity
        price_status = form.price_verification_status.data
        price_val = form.price.data
        verified_at = None
        if price_status == "verified":
            if price_val is None or price_val <= 0:
                form.price.errors.append(
                    "Enter a valid positive INR price when marking price status as Verified."
                )
                return render_template(
                    "admin/product_form.html",
                    form=form,
                    mode="create",
                    paapi_status=get_paapi_status(),
                )
            verified_at = utcnow()
        else:
            price_val = None

        # Image handling: uploaded file takes precedence, else authorized Amazon HTTPS URL
        final_image_url = None
        image_source = "authorized_url"
        uploaded_url, upload_err = save_authorized_image(form.image_file.data)
        if upload_err:
            form.image_file.errors.append(upload_err)
            return render_template(
                "admin/product_form.html",
                form=form,
                mode="create",
                paapi_status=get_paapi_status(),
            )
        if uploaded_url:
            final_image_url = uploaded_url
            image_source = "admin_upload"
        elif form.image_url.data and form.image_url.data.strip():
            candidate_img = form.image_url.data.strip()
            if not is_authorized_image_url(candidate_img):
                form.image_url.errors.append(
                    "Image URL must be HTTPS from an official Amazon image CDN (*.media-amazon.com / *.ssl-images-amazon.com) or uploaded directly."
                )
                return render_template(
                    "admin/product_form.html",
                    form=form,
                    mode="create",
                    paapi_status=get_paapi_status(),
                )
            final_image_url = candidate_img

        raw_slug = form.slug.data.strip() if form.slug.data else slugify(form.name.data)
        unique_slug = _unique_product_slug(raw_slug)

        product = Product(
            name=form.name.data.strip(),
            slug=unique_slug,
            asin=asin,
            amazon_url=clean_amazon_url,
            affiliate_url=affiliate_url,
            category_id=form.category_id.data,
            short_description=form.short_description.data.strip(),
            description=form.description.data.strip(),
            price=price_val,
            currency="INR",
            image_url=final_image_url,
            publication_status=form.publication_status.data,
            is_featured=bool(form.is_featured.data),
            price_verification_status=price_status,
            price_verification_note=(form.price_verification_note.data or "").strip() or None,
            last_price_verified_at=verified_at,
        )
        product.set_specifications(_parse_specifications_text(form.specifications_raw.data))
        db.session.add(product)
        db.session.flush()

        if final_image_url:
            db.session.add(
                ProductImage(
                    product_id=product.id,
                    image_url=final_image_url,
                    alt_text=product.name[:200],
                    source_type=image_source,
                    is_primary=True,
                    sort_order=0,
                )
            )

        db.session.commit()
        flash(f"Product '{product.name}' saved successfully.", "success")
        return redirect(url_for("admin.products"))

    return render_template(
        "admin/product_form.html",
        form=form,
        mode="create",
        paapi_status=get_paapi_status(),
    )


@admin_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_product(product_id: int):
    """Edit an existing product."""
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)

    form = ProductForm(obj=product)
    _populate_category_choices(form)

    if request.method == "GET":
        form.specifications_raw.data = _format_specifications_text(product.specifications)

    if form.validate_on_submit():
        asin = form.asin.data.strip().upper()
        existing_asin = Product.query.filter(
            Product.asin == asin, Product.id != product.id
        ).first()
        if existing_asin:
            form.asin.errors.append(f"Another product already uses ASIN {asin}.")
            return render_template(
                "admin/product_form.html",
                form=form,
                mode="edit",
                product=product,
                paapi_status=get_paapi_status(),
            )

        affiliate_tag = current_app.config["AMAZON_AFFILIATE_TAG"]
        ok, clean_amazon_url, affiliate_url, url_err = validate_and_build_affiliate_url(
            form.amazon_url.data, asin, affiliate_tag
        )
        if not ok:
            form.amazon_url.errors.append(url_err or "Invalid Amazon URL.")
            return render_template(
                "admin/product_form.html",
                form=form,
                mode="edit",
                product=product,
                paapi_status=get_paapi_status(),
            )

        price_status = form.price_verification_status.data
        price_val = form.price.data
        verified_at = product.last_price_verified_at
        if price_status == "verified":
            if price_val is None or price_val <= 0:
                form.price.errors.append(
                    "Enter a valid positive INR price when marking price status as Verified."
                )
                return render_template(
                    "admin/product_form.html",
                    form=form,
                    mode="edit",
                    product=product,
                    paapi_status=get_paapi_status(),
                )
            verified_at = utcnow()
        else:
            price_val = None
            verified_at = None

        final_image_url = product.image_url
        image_source = "authorized_url"
        uploaded_url, upload_err = save_authorized_image(form.image_file.data)
        if upload_err:
            form.image_file.errors.append(upload_err)
            return render_template(
                "admin/product_form.html",
                form=form,
                mode="edit",
                product=product,
                paapi_status=get_paapi_status(),
            )
        if uploaded_url:
            final_image_url = uploaded_url
            image_source = "admin_upload"
        elif form.image_url.data is not None:
            candidate_img = form.image_url.data.strip()
            if not candidate_img:
                final_image_url = None
            elif not is_authorized_image_url(candidate_img):
                form.image_url.errors.append(
                    "Image URL must be HTTPS from an official Amazon image CDN or a valid VYRO upload."
                )
                return render_template(
                    "admin/product_form.html",
                    form=form,
                    mode="edit",
                    product=product,
                    paapi_status=get_paapi_status(),
                )
            else:
                final_image_url = candidate_img

        raw_slug = form.slug.data.strip() if form.slug.data else slugify(form.name.data)
        product.name = form.name.data.strip()
        product.slug = _unique_product_slug(raw_slug, exclude_id=product.id)
        product.asin = asin
        product.amazon_url = clean_amazon_url
        product.affiliate_url = affiliate_url
        product.category_id = form.category_id.data
        product.short_description = form.short_description.data.strip()
        product.description = form.description.data.strip()
        product.price = price_val
        product.image_url = final_image_url
        product.publication_status = form.publication_status.data
        product.is_featured = bool(form.is_featured.data)
        product.price_verification_status = price_status
        product.price_verification_note = (form.price_verification_note.data or "").strip() or None
        product.last_price_verified_at = verified_at
        product.set_specifications(_parse_specifications_text(form.specifications_raw.data))

        if final_image_url and not any(
            img.image_url == final_image_url for img in product.images
        ):
            for img in product.images:
                img.is_primary = False
            db.session.add(
                ProductImage(
                    product_id=product.id,
                    image_url=final_image_url,
                    alt_text=product.name[:200],
                    source_type=image_source,
                    is_primary=True,
                    sort_order=0,
                )
            )

        db.session.commit()
        flash(f"Product '{product.name}' updated.", "success")
        return redirect(url_for("admin.products"))

    return render_template(
        "admin/product_form.html",
        form=form,
        mode="edit",
        product=product,
        paapi_status=get_paapi_status(),
    )


@admin_bp.route("/products/<int:product_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_product_publish(product_id: int):
    """Toggle product between published and draft."""
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    product.publication_status = (
        "draft" if product.publication_status == "published" else "published"
    )
    db.session.commit()
    flash(
        f"'{product.name}' is now {product.publication_status}.",
        "success",
    )
    return redirect(url_for("admin.products"))


@admin_bp.route("/products/<int:product_id>/sync-paapi", methods=["POST"])
@admin_required
def sync_product_paapi(product_id: int):
    """Sync verified price and image via Amazon PA-API 5.0 when configured."""
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)

    snapshot, message = fetch_amazon_item_via_paapi(product.asin)
    if not snapshot:
        flash(message, "warning")
        return redirect(url_for("admin.edit_product", product_id=product.id))

    if snapshot.price_inr is not None:
        product.price = snapshot.price_inr
        product.price_verification_status = "verified"
        product.last_price_verified_at = snapshot.verified_at
        product.price_verification_note = "Verified via Amazon PA-API 5.0"
    else:
        product.price = None
        product.price_verification_status = "unavailable"
        product.price_verification_note = "No active INR listing returned by PA-API 5.0"

    if snapshot.image_url and is_authorized_image_url(snapshot.image_url):
        product.image_url = snapshot.image_url

    db.session.commit()
    flash(message, "success")
    return redirect(url_for("admin.edit_product", product_id=product.id))


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def delete_product(product_id: int):
    """Delete a product from the catalog."""
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    name = product.name
    db.session.delete(product)
    db.session.commit()
    flash(f"Product '{name}' deleted.", "success")
    return redirect(url_for("admin.products"))


@admin_bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    """List, create, and update product categories."""
    edit_id = request.args.get("edit", type=int)
    editing_category = db.session.get(Category, edit_id) if edit_id else None
    form = CategoryForm(obj=editing_category)

    if form.validate_on_submit():
        target_id = request.form.get("category_id", type=int)
        category = db.session.get(Category, target_id) if target_id else None
        raw_slug = form.slug.data.strip() if form.slug.data else slugify(form.name.data)

        existing_name = Category.query.filter(
            Category.name == form.name.data.strip(),
            Category.id != (category.id if category else 0),
        ).first()
        if existing_name:
            form.name.errors.append("A category with this name already exists.")
        else:
            if category is None:
                category = Category(
                    name=form.name.data.strip(),
                    slug=_unique_category_slug(raw_slug),
                    description=(form.description.data or "").strip() or None,
                    icon_name=form.icon_name.data,
                    sort_order=form.sort_order.data or 0,
                )
                db.session.add(category)
                flash(f"Category '{category.name}' created.", "success")
            else:
                category.name = form.name.data.strip()
                category.slug = _unique_category_slug(raw_slug, exclude_id=category.id)
                category.description = (form.description.data or "").strip() or None
                category.icon_name = form.icon_name.data
                category.sort_order = form.sort_order.data or 0
                flash(f"Category '{category.name}' updated.", "success")

            db.session.commit()
            return redirect(url_for("admin.categories"))

    category_list = Category.query.order_by(Category.sort_order.asc(), Category.name.asc()).all()
    return render_template(
        "admin/categories.html",
        categories=category_list,
        form=form,
        editing_category=editing_category,
    )


@admin_bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def delete_category(category_id: int):
    """Delete an unused category (blocks deletion if products depend on it)."""
    category = db.session.get(Category, category_id)
    if not category:
        abort(404)
    if category.products:
        flash(
            f"Cannot delete '{category.name}' because {len(category.products)} product(s) are assigned to it.",
            "error",
        )
        return redirect(url_for("admin.categories"))

    name = category.name
    db.session.delete(category)
    db.session.commit()
    flash(f"Category '{name}' deleted.", "success")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/videos", methods=["GET", "POST"])
@admin_required
def videos():
    """Manage product videos and Instagram posts."""
    edit_id = (request.form.get("video_id_db", type=int) if request.method == "POST"
               else request.args.get("edit", type=int))
    editing_video = db.get_or_404(YouTubeVideo, edit_id) if edit_id else None
    form = VideoForm(obj=editing_video)

    all_products = Product.query.order_by(Product.name.asc()).all()
    form.product_id.choices = [(0, "— None (General VYRO Video) —")] + [
        (p.id, f"{p.name} ({p.asin})") for p in all_products
    ]
    if request.method == "GET" and editing_video:
        form.product_id.data = editing_video.product_id or 0

    if form.validate_on_submit():
        source = video_source(form.youtube_url.data)
        if not source:
            form.youtube_url.errors.append(
                "Paste a direct link to a YouTube video, Instagram Reel or Instagram post."
            )
        else:
            video_id, canonical_url = source
            video = editing_video
            linked_pid = form.product_id.data if form.product_id.data and form.product_id.data > 0 else None

            if video is None:
                video = YouTubeVideo(
                    title=form.title.data.strip(),
                    youtube_url=canonical_url,
                    video_id=video_id,
                    description=(form.description.data or "").strip() or None,
                    product_id=linked_pid,
                    is_published=bool(form.is_published.data),
                )
                db.session.add(video)
                flash(f"Video '{video.title}' added.", "success")
            else:
                video.title = form.title.data.strip()
                video.youtube_url = canonical_url
                video.video_id = video_id
                video.description = (form.description.data or "").strip() or None
                video.product_id = linked_pid
                video.is_published = bool(form.is_published.data)
                flash(f"Video '{video.title}' updated.", "success")

            db.session.commit()
            return redirect(url_for("admin.videos"))

    video_list = YouTubeVideo.query.order_by(desc(YouTubeVideo.created_at), desc(YouTubeVideo.id)).all()
    return render_template(
        "admin/videos.html",
        videos=video_list,
        products=all_products,
        form=form,
        editing_video=editing_video,
    )


@admin_bp.route("/videos/<int:video_id>/delete", methods=["POST"])
@admin_required
def delete_video(video_id: int):
    """Remove a video entry."""
    video = db.session.get(YouTubeVideo, video_id)
    if not video:
        abort(404)
    title = video.title
    db.session.delete(video)
    db.session.commit()
    flash(f"Video '{title}' removed.", "success")
    return redirect(url_for("admin.videos"))


@admin_bp.route("/messages")
@admin_required
def messages():
    """View visitor contact submissions."""
    filter_state = request.args.get("state", "all").strip()
    query = ContactMessage.query
    if filter_state == "unread":
        query = query.filter_by(is_read=False)
    elif filter_state == "read":
        query = query.filter_by(is_read=True)

    message_list = query.order_by(desc(ContactMessage.created_at), desc(ContactMessage.id)).all()
    return render_template(
        "admin/messages.html",
        messages=message_list,
        filter_state=filter_state,
    )


@admin_bp.route("/messages/<int:message_id>/reply", methods=["GET", "POST"])
@admin_required
def reply_message(message_id: int):
    msg = db.get_or_404(ContactMessage, message_id)
    form = ReplyForm()
    ready = mail_ready()
    if request.method == "GET":
        first_name = msg.name.strip().split()[0]
        form.body.data = (
            f"Hi {first_name},\n\nThanks for reaching out to VYRO! "
            "What would you like to discuss?\n\nBest,\nThe VYRO team"
        )
    elif form.validate_on_submit():
        if ready:
            ok, status = send_contact_reply(msg, form.body.data)
            if ok:
                if not msg.is_read:
                    msg.is_read = True
                    msg.read_at = utcnow()
                    db.session.commit()
                flash("Your mail server accepted the reply.", "success")
                return redirect(url_for("admin.messages"))
            flash(status, "error")
        else:
            flash("Email is not configured. Open your draft in your email app.", "warning")
    return render_template("admin/reply.html", msg=msg, form=form, ready=ready)


@admin_bp.route("/messages/<int:message_id>/toggle-read", methods=["POST"])
@admin_required
def toggle_message_read(message_id: int):
    """Toggle read/unread state on a contact message."""
    msg = db.session.get(ContactMessage, message_id)
    if not msg:
        abort(404)
    msg.is_read = not msg.is_read
    msg.read_at = utcnow() if msg.is_read else None
    db.session.commit()
    flash(
        f"Message from {msg.name} marked as {'read' if msg.is_read else 'unread'}.",
        "success",
    )
    return redirect(url_for("admin.messages"))


@admin_bp.route("/messages/<int:message_id>/delete", methods=["POST"])
@admin_required
def delete_message(message_id: int):
    """Delete a contact message."""
    msg = db.session.get(ContactMessage, message_id)
    if not msg:
        abort(404)
    db.session.delete(msg)
    db.session.commit()
    flash("Contact message deleted.", "success")
    return redirect(url_for("admin.messages"))


@admin_bp.route("/account", methods=["GET", "POST"])
@admin_required
def account():
    """Admin profile and secure password update."""
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            form.current_password.errors.append("Current password is incorrect.")
        elif current_user.check_password(form.new_password.data):
            form.new_password.errors.append(
                "New password must be different from your current password."
            )
        else:
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash("Your administrator password has been updated securely.", "success")
            return redirect(url_for("admin.account"))

    admins = User.query.order_by(User.id.asc()).all()
    return render_template("admin/account.html", form=form, admins=admins)
