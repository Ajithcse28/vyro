"""Flask CLI commands for database initialization, admin provisioning, and initial owner product seeding."""

import getpass
import os

import click
from flask import current_app
from flask.cli import with_appcontext

from app.extensions import db
from app.models import Category, Product, User
from app.services.affiliate import validate_and_build_affiliate_url


def _prompt_strong_password(label: str, env_var: str) -> str:
    """Obtain an admin password from an environment variable or secure interactive prompt."""
    env_pw = os.environ.get(env_var, "").strip()
    if env_pw:
        if len(env_pw) < 10:
            raise click.ClickException(f"{env_var} must be at least 10 characters long.")
        return env_pw

    while True:
        pw = getpass.getpass(f"Enter password for {label} (min 10 chars): ")
        if len(pw) < 10:
            click.echo("Password must be at least 10 characters.")
            continue
        confirm = getpass.getpass(f"Confirm password for {label}: ")
        if pw != confirm:
            click.echo("Passwords did not match. Try again.")
            continue
        return pw


def seed_initial_catalog() -> tuple[Category, Product]:
    """
    Seed ONLY the initial category and the owner-supplied Xiaomi 20,000mAh Power Bank.
    Never invents prices, scrapes Amazon, or fabricates images.
    """
    category = Category.query.filter_by(slug="power-charging").first()
    if not category:
        category = Category(
            name="Power & Charging",
            slug="power-charging",
            description="High-capacity power banks, fast chargers, and reliable daily charging gear.",
            icon_name="battery-charging",
            sort_order=1,
        )
        db.session.add(category)
        db.session.flush()

    asin = "B0DCZ3WDTB"
    product = Product.query.filter_by(asin=asin).first()
    if not product:
        affiliate_tag = current_app.config["AMAZON_AFFILIATE_TAG"]
        raw_url = f"https://www.amazon.in/dp/{asin}?tag={affiliate_tag}"
        ok, clean_amazon_url, affiliate_url, err = validate_and_build_affiliate_url(
            raw_url, asin, affiliate_tag
        )
        if not ok:
            raise RuntimeError(f"Invalid seed affiliate URL: {err}")

        product = Product(
            name="Xiaomi 20,000mAh Power Bank",
            slug="xiaomi-20000mah-power-bank",
            asin=asin,
            amazon_url=clean_amazon_url,
            affiliate_url=affiliate_url,
            short_description=(
                "High-capacity 20,000mAh portable charger from Xiaomi listed on Amazon India "
                "with verified affiliate destination."
            ),
            description=(
                "The Xiaomi 20,000mAh Power Bank is the flagship initial listing on VYRO. "
                "It is linked directly to the official Amazon India product page for ASIN B0DCZ3WDTB. "
                "Live INR pricing and official Amazon product photography remain marked for verification "
                "until synced via authorized Amazon PA-API 5.0 credentials or confirmed by a VYRO administrator. "
                "Use the Check Price on Amazon button to view the real-time price, availability, and seller details directly on Amazon.in."
            ),
            price=None,
            currency="INR",
            image_url=None,
            category_id=category.id,
            publication_status="published",
            is_featured=True,
            price_verification_status="unverified",
            price_verification_note=(
                "Awaiting Amazon PA-API 5.0 sync or administrator verification. "
                "Check live price directly on Amazon India."
            ),
            last_price_verified_at=None,
        )
        product.set_specifications(
            [
                {"label": "Brand", "value": "Xiaomi"},
                {"label": "Battery Capacity", "value": "20,000 mAh"},
                {"label": "Amazon ASIN", "value": "B0DCZ3WDTB"},
                {"label": "Marketplace", "value": "Amazon India (amazon.in)"},
                {"label": "Price Verification", "value": "Check Live Price on Amazon"},
            ]
        )
        db.session.add(product)

    db.session.commit()
    return category, product


def register_cli_commands(app) -> None:
    """Attach VYRO operational CLI commands to Flask app."""

    @app.cli.command("init-db")
    @with_appcontext
    def init_db_command():
        """Create database tables if migrations are not yet applied."""
        db.create_all()
        click.echo("Database tables ensured.")

    @app.cli.command("seed-initial")
    @with_appcontext
    def seed_initial_command():
        """Seed the owner-supplied Xiaomi 20,000mAh Power Bank and base category."""
        category, product = seed_initial_catalog()
        click.echo(
            f"Seeded category '{category.name}' and product '{product.name}' (ASIN: {product.asin})."
        )

    @app.cli.command("create-admins")
    @with_appcontext
    def create_admins_command():
        """
        Securely create or update the two VYRO administrator accounts:
        Jeevanandhan S and Haridharan.
        Reads VYRO_ADMIN_JEEVANANDHAN_PASSWORD / VYRO_ADMIN_HARIDHARAN_PASSWORD
        from environment variables or prompts securely via getpass (never hardcoded).
        """
        admin_specs = [
            {
                "username": "jeevanandhan",
                "display_name": "Jeevanandhan S",
                "email": os.environ.get(
                    "VYRO_ADMIN_JEEVANANDHAN_EMAIL", "itsmejeevs2418@gmail.com"
                ).strip().lower(),
                "env_pw": "VYRO_ADMIN_JEEVANANDHAN_PASSWORD",
            },
            {
                "username": "haridharan",
                "display_name": "Haridharan",
                "email": os.environ.get(
                    "VYRO_ADMIN_HARIDHARAN_EMAIL", "haridharan@vyro.local"
                ).strip().lower(),
                "env_pw": "VYRO_ADMIN_HARIDHARAN_PASSWORD",
            },
        ]

        for spec in admin_specs:
            password = _prompt_strong_password(spec["display_name"], spec["env_pw"])
            user = User.query.filter_by(username=spec["username"]).first()
            if not user:
                user = User(
                    username=spec["username"],
                    display_name=spec["display_name"],
                    email=spec["email"],
                    role="admin",
                    is_active_account=True,
                )
                user.set_password(password)
                db.session.add(user)
                action = "Created"
            else:
                user.display_name = spec["display_name"]
                user.email = spec["email"]
                user.role = "admin"
                user.is_active_account = True
                user.set_password(password)
                action = "Updated"

            click.echo(f"{action} administrator account: {user.display_name} ({user.username})")

        db.session.commit()
        click.echo("Both VYRO administrator accounts are ready.")
