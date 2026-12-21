"""Amazon Product Advertising API (PA-API 5.0) integration structure.

Uses environment variables for credentials. When PA-API credentials are missing,
this module explicitly reports unavailability and NEVER fabricates prices,
scrapes Amazon HTML, or invents replacement product images.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import requests
from flask import current_app


@dataclass(frozen=True)
class PaApiStatus:
    """Configuration state of Amazon PA-API 5.0 integration."""

    configured: bool
    partner_tag: str
    host: str
    region: str
    message: str


@dataclass(frozen=True)
class PaApiProductSnapshot:
    """Verified snapshot returned by Amazon PA-API 5.0."""

    asin: str
    title: str | None
    price_inr: Decimal | None
    currency: str | None
    image_url: str | None
    detail_page_url: str | None
    verified_at: datetime
    raw_status: str


def get_paapi_status() -> PaApiStatus:
    """Inspect environment configuration for Amazon PA-API 5.0 without exposing secrets."""
    access_key = current_app.config.get("AMAZON_PAAPI_ACCESS_KEY", "")
    secret_key = current_app.config.get("AMAZON_PAAPI_SECRET_KEY", "")
    partner_tag = current_app.config.get("AMAZON_PAAPI_PARTNER_TAG", "")
    host = current_app.config.get("AMAZON_PAAPI_HOST", "webservices.amazon.in")
    region = current_app.config.get("AMAZON_PAAPI_REGION", "eu-west-1")

    configured = bool(access_key and secret_key and partner_tag)
    if configured:
        message = "Amazon PA-API 5.0 credentials detected in environment."
    else:
        message = (
            "Amazon PA-API 5.0 credentials are not configured. "
            "Admins must enter verified INR prices and authorized Amazon image URLs manually."
        )

    return PaApiStatus(
        configured=configured,
        partner_tag=partner_tag,
        host=host,
        region=region,
        message=message,
    )


def _sign_aws_v4_headers(
    *,
    access_key: str,
    secret_key: str,
    host: str,
    region: str,
    payload: str,
    amz_target: str,
) -> dict[str, str]:
    """Generate AWS Signature Version 4 headers for Amazon PA-API 5.0 GetItems."""
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    service = "ProductAdvertisingAPI"
    canonical_uri = "/paapi5/getitems"
    content_type = "application/json; charset=utf-8"

    canonical_headers = (
        f"content-encoding:amz-1.0\n"
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-amz-date:{amz_date}\n"
        f"x-amz-target:{amz_target}\n"
    )
    signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"
    payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    canonical_request = "\n".join(
        [
            "POST",
            canonical_uri,
            "",
            canonical_headers,
            signed_headers,
            payload_hash,
        ]
    )
    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )

    def _hmac(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    k_date = _hmac(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _hmac(k_date, region)
    k_service = _hmac(k_region, service)
    k_signing = _hmac(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    authorization = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return {
        "Content-Encoding": "amz-1.0",
        "Content-Type": content_type,
        "Host": host,
        "X-Amz-Date": amz_date,
        "X-Amz-Target": amz_target,
        "Authorization": authorization,
    }


def fetch_amazon_item_via_paapi(asin: str) -> tuple[PaApiProductSnapshot | None, str]:
    """
    Fetch verified product price and primary image from Amazon PA-API 5.0.
    Returns (snapshot, status_message). Never scrapes or fabricates data.
    """
    status = get_paapi_status()
    if not status.configured:
        return None, status.message

    access_key = current_app.config["AMAZON_PAAPI_ACCESS_KEY"]
    secret_key = current_app.config["AMAZON_PAAPI_SECRET_KEY"]
    amz_target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.GetItems"

    body: dict[str, Any] = {
        "ItemIds": [asin.strip().upper()],
        "Resources": [
            "Images.Primary.Large",
            "ItemInfo.Title",
            "Offers.Listings.Price",
        ],
        "PartnerTag": status.partner_tag,
        "PartnerType": "Associates",
        "Marketplace": "www.amazon.in",
    }
    payload = json.dumps(body, separators=(",", ":"))
    headers = _sign_aws_v4_headers(
        access_key=access_key,
        secret_key=secret_key,
        host=status.host,
        region=status.region,
        payload=payload,
        amz_target=amz_target,
    )

    endpoint = f"https://{status.host}/paapi5/getitems"
    try:
        response = requests.post(endpoint, data=payload, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        return None, f"Amazon PA-API request failed: {exc}"
    except ValueError:
        return None, "Amazon PA-API returned invalid JSON."

    items = data.get("ItemsResult", {}).get("Items", [])
    if not items:
        errors = data.get("Errors", [])
        detail = errors[0].get("Message") if errors else "No matching item returned."
        return None, f"Amazon PA-API returned no item for {asin}: {detail}"

    item = items[0]
    title = item.get("ItemInfo", {}).get("Title", {}).get("DisplayValue")
    image_url = item.get("Images", {}).get("Primary", {}).get("Large", {}).get("URL")
    detail_url = item.get("DetailPageURL")
    listings = item.get("Offers", {}).get("Listings", [])

    price_inr = None
    currency = None
    if listings:
        price_obj = listings[0].get("Price", {})
        amount = price_obj.get("Amount")
        currency = price_obj.get("Currency")
        if amount is not None and currency == "INR":
            price_inr = Decimal(str(amount))

    snapshot = PaApiProductSnapshot(
        asin=asin.strip().upper(),
        title=title,
        price_inr=price_inr,
        currency=currency,
        image_url=image_url,
        detail_page_url=detail_url,
        verified_at=datetime.now(timezone.utc).replace(tzinfo=None),
        raw_status="verified" if price_inr is not None else "unavailable",
    )
    return snapshot, "Successfully synced verified data from Amazon PA-API 5.0."
