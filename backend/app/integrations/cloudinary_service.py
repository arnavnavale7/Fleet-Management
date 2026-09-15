"""
Cloudinary integration — FR-DM-01 (Document Upload/Versioning).

PRD §10.4 specifies Cloudinary as the file storage provider (not AWS S3).

This module provides:
  - `get_upload_signature()` — generate a server-side signed upload signature
    so the client can upload directly to Cloudinary without proxying through
    the API server (per PRD §12: "File uploads: never proxy through API layer").
  - `delete_resource()` — remove a file from Cloudinary (for document replacement).
  - `build_upload_url()` — return the Cloudinary upload endpoint URL for the client.

Usage flow (PRD-aligned):
  1. Client calls  POST /api/v1/uploads/sign  with folder + resource_type.
  2. Backend returns a signed {timestamp, signature, api_key, cloud_name, folder}.
  3. Client uploads the file directly to Cloudinary using those credentials.
  4. Client receives the Cloudinary URL and passes it in the main resource payload
     (e.g., odometer_photo_url in TripCreateRequest).
"""

import hashlib
import hmac
import time
from typing import Literal

import cloudinary
import cloudinary.uploader
import cloudinary.api

from app.config import settings


def _configure() -> None:
    """Lazily configure the Cloudinary SDK from settings."""
    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )


ResourceType = Literal["image", "raw", "video", "auto"]


def get_upload_signature(
    folder: str = "fleetmx",
    resource_type: ResourceType = "auto",
    tags: list[str] | None = None,
) -> dict:
    """
    Generate a signed upload preset for direct-to-Cloudinary upload.

    The client uses these credentials to POST directly to Cloudinary's
    upload API without any file bytes passing through the FleetMX backend.

    Returns:
        {
            "cloud_name": str,
            "api_key": str,
            "timestamp": int,
            "signature": str,
            "folder": str,
            "upload_url": str,
        }

    Raises:
        RuntimeError: if Cloudinary credentials are not configured.
    """
    if not settings.cloudinary_api_secret:
        raise RuntimeError(
            "Cloudinary credentials are not configured. "
            "Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, "
            "CLOUDINARY_API_SECRET in your .env file."
        )

    _configure()
    timestamp = int(time.time())

    # Build the string to sign — alphabetical order per Cloudinary spec
    params: dict = {"folder": folder, "timestamp": timestamp}
    if tags:
        params["tags"] = ",".join(tags)

    param_str = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    signature_input = f"{param_str}{settings.cloudinary_api_secret}"
    signature = hashlib.sha256(signature_input.encode("utf-8")).hexdigest()

    return {
        "cloud_name": settings.cloudinary_cloud_name,
        "api_key": settings.cloudinary_api_key,
        "timestamp": timestamp,
        "signature": signature,
        "folder": folder,
        "upload_url": f"https://api.cloudinary.com/v1_1/{settings.cloudinary_cloud_name}/{resource_type}/upload",
    }


def delete_resource(public_id: str, resource_type: ResourceType = "image") -> dict:
    """
    Delete a file from Cloudinary by its public_id.
    Called when a document is replaced/versioned.

    Returns the Cloudinary API response dict.
    Raises RuntimeError if credentials are not configured.
    """
    if not settings.cloudinary_api_secret:
        raise RuntimeError("Cloudinary credentials are not configured.")
    _configure()
    return cloudinary.uploader.destroy(public_id, resource_type=resource_type)
