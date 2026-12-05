"""
Upload router — FR-DM-01 (Document Upload/Versioning).

POST /api/v1/uploads/sign   — Generate a Cloudinary signed upload credential.

The client (web or mobile) uses the returned signature to upload the file
directly to Cloudinary. The resulting Cloudinary URL is then passed into
the main resource payload (e.g., odometer_photo_url, bill_photo_url, file_url).

Per PRD §12: "File uploads: pre-signed URLs (never proxy through API layer)."
"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from typing import Literal, Optional

from app.auth.dependencies import get_current_user
from app.integrations.cloudinary_service import get_upload_signature, ResourceType
from app.integrations.ocr_service import extract_document_fields
from app.user.models import User

router = APIRouter(prefix="/uploads", tags=["Uploads"])


class SignUploadRequest(BaseModel):
    folder: str = "fleetmx"
    resource_type: Literal["image", "raw", "video", "auto"] = "auto"
    tags: list[str] = []


class SignUploadResponse(BaseModel):
    cloud_name: str
    api_key: str
    timestamp: int
    signature: str
    folder: str
    upload_url: str


@router.post(
    "/sign",
    response_model=SignUploadResponse,
    summary="FR-DM-01 — Generate a Cloudinary signed upload credential",
)
async def sign_upload(
    payload: SignUploadRequest,
    current_user: User = Depends(get_current_user),
) -> SignUploadResponse:
    """
    Generate a short-lived signed upload credential for direct client-to-Cloudinary
    file uploads. Any authenticated user may upload (the backend enforces ownership
    of the resulting URL when it is stored on a resource).

    **Flow:**
    1. Client calls this endpoint to get a signature.
    2. Client POSTs the file directly to `upload_url` using the signature.
    3. Cloudinary returns a secure URL.
    4. Client passes the URL in the trip/fuel/compliance payload.
    """
    try:
        sig = get_upload_signature(
            folder=payload.folder or "fleetmx",
            resource_type=payload.resource_type,
            tags=payload.tags or None,
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    return SignUploadResponse(**sig)


@router.post(
    "/ocr",
    summary="FR-DM-02 — Extract amount, date & metadata from uploaded receipt/document",
)
async def ocr_extract(
    file: UploadFile = File(...),
    expected_amount: Optional[float] = Form(None),
    current_user: User = Depends(get_current_user),
):
    raw = await file.read()
    return extract_document_fields(
        filename=file.filename or "document",
        raw_bytes=raw,
        expected_amount=expected_amount,
    )
