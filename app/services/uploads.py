"""Safe file upload validation and storage for authorized product images."""

import os
import uuid
from io import BytesIO

from flask import current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

ALLOWED_PIL_FORMATS = {"PNG", "JPEG", "WEBP"}


def save_authorized_image(file_storage: FileStorage | None) -> tuple[str | None, str | None]:
    """
    Validate and save an uploaded product image safely.

    Checks:
      - Non-empty filename and allowed extension
      - Actual image signature & integrity via Pillow Image.verify()
      - Re-saves clean image under a randomized UUID filename (strips dangerous metadata)
    Returns:
      (relative_static_url, error_message)
    """
    if not file_storage or not file_storage.filename:
        return None, None

    original_name = secure_filename(file_storage.filename)
    if "." not in original_name:
        return None, "Uploaded file must have a valid image extension (.png, .jpg, .jpeg, .webp)."

    ext = original_name.rsplit(".", 1)[1].lower()
    allowed_exts = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    if ext not in allowed_exts:
        return None, "Unsupported image format. Allowed formats: PNG, JPG, JPEG, WEBP."

    raw_bytes = file_storage.read()
    if not raw_bytes:
        return None, "Uploaded image file is empty."

    max_bytes = current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    if len(raw_bytes) > max_bytes:
        return None, "Image exceeds maximum allowed size (5 MB)."

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_PIL_FORMATS:
                return None, "File contents do not match a valid PNG, JPEG, or WEBP image."

            upload_dir = current_app.config["UPLOAD_FOLDER"]
            os.makedirs(upload_dir, exist_ok=True)
            out_ext = "jpg" if fmt == "JPEG" else fmt.lower()
            filename = f"{uuid.uuid4().hex}.{out_ext}"
            dest_path = os.path.join(upload_dir, filename)

            if fmt == "JPEG" and img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.save(dest_path, format=fmt, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError):
        return None, "Invalid or corrupted image file."

    return f"/static/uploads/{filename}", None
