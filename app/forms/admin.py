"""Admin CRUD forms for Products, Categories, and YouTube Videos."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField,
    DecimalField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Regexp


class ProductForm(FlaskForm):
    """Form for creating and updating Amazon affiliate products."""

    name = StringField(
        "Product Title",
        validators=[
            DataRequired(message="Product title is required."),
            Length(min=3, max=200),
        ],
    )
    slug = StringField(
        "URL Slug (optional)",
        validators=[
            Optional(),
            Length(max=220),
            Regexp(
                r"^[a-z0-9-]+$",
                message="Slug may contain only lowercase letters, numbers, and hyphens.",
            ),
        ],
    )
    asin = StringField(
        "Amazon ASIN",
        validators=[
            DataRequired(message="10-character Amazon ASIN is required."),
            Regexp(
                r"^[A-Za-z0-9]{10}$",
                message="ASIN must be exactly 10 alphanumeric characters (e.g. B0DCZ3WDTB).",
            ),
        ],
    )
    amazon_url = StringField(
        "Amazon India Product URL",
        validators=[
            DataRequired(message="Amazon India product URL is required."),
            Length(max=512),
        ],
    )
    category_id = SelectField(
        "Category",
        coerce=int,
        validators=[DataRequired(message="Please choose a category.")],
    )
    short_description = StringField(
        "Short Summary",
        validators=[
            DataRequired(message="Short summary is required."),
            Length(min=10, max=320),
        ],
    )
    description = TextAreaField(
        "Detailed Review & Overview",
        validators=[
            DataRequired(message="Product description is required."),
            Length(min=20, max=12000),
        ],
    )
    specifications_raw = TextAreaField(
        "Specifications (one per line: Label: Value)",
        validators=[Optional(), Length(max=6000)],
    )
    price = DecimalField(
        "Verified Price (INR ₹)",
        places=2,
        validators=[
            Optional(),
            NumberRange(min=0, max=9999999, message="Price must be a valid positive INR amount."),
        ],
    )
    price_verification_status = SelectField(
        "Price Verification Status",
        choices=[
            ("unverified", "Unverified (Hide Price — Prompt User to Check Amazon)"),
            ("verified", "Verified INR Price (Admin / PA-API Verified)"),
            ("unavailable", "Currently Unavailable"),
        ],
        validators=[DataRequired()],
    )
    price_verification_note = StringField(
        "Price Verification Note",
        validators=[Optional(), Length(max=255)],
    )
    image_url = StringField(
        "Authorized Amazon Image URL (HTTPS)",
        validators=[Optional(), Length(max=512)],
    )
    image_file = FileField(
        "Or Upload Authorized Product Image (PNG, JPG, WEBP)",
        validators=[
            Optional(),
            FileAllowed(["png", "jpg", "jpeg", "webp"], "Only PNG, JPG, JPEG, or WEBP images are allowed."),
        ],
    )
    publication_status = SelectField(
        "Publication Status",
        choices=[("draft", "Draft (Hidden from Public)"), ("published", "Published (Live on VYRO)")],
        validators=[DataRequired()],
    )
    is_featured = BooleanField("Feature on Homepage")
    submit = SubmitField("Save Product")


class CategoryForm(FlaskForm):
    """Form for creating and editing product categories."""

    name = StringField(
        "Category Name",
        validators=[DataRequired(message="Category name is required."), Length(min=2, max=80)],
    )
    slug = StringField(
        "URL Slug (optional)",
        validators=[
            Optional(),
            Length(max=96),
            Regexp(
                r"^[a-z0-9-]+$",
                message="Slug may contain only lowercase letters, numbers, and hyphens.",
            ),
        ],
    )
    description = StringField("Short Description", validators=[Optional(), Length(max=255)])
    icon_name = SelectField(
        "Icon Style",
        choices=[
            ("battery-charging", "Power & Charging"),
            ("headphones", "Audio & Wearables"),
            ("laptop", "Computing & Desk"),
            ("smartphone", "Mobile Accessories"),
            ("cpu", "Smart Tech & Gadgets"),
            ("camera", "Creator Gear"),
        ],
        default="cpu",
    )
    sort_order = IntegerField("Sort Order", default=0, validators=[Optional(), NumberRange(min=0, max=999)])
    submit = SubmitField("Save Category")


class VideoForm(FlaskForm):
    """Form for adding and editing VYRO videos and posts."""

    title = StringField(
        "Video Title",
        validators=[DataRequired(message="Video title is required."), Length(min=3, max=200)],
    )
    youtube_url = StringField(
        "Video or post URL",
        validators=[DataRequired(message="Video or post URL is required."), Length(max=512)],
    )
    description = TextAreaField("Video Notes / Summary", validators=[Optional(), Length(max=3000)])
    product_id = SelectField("Linked Product (optional)", coerce=int, validators=[Optional()])
    is_published = BooleanField("Publish Video on Website", default=True)
    submit = SubmitField("Save Video")
