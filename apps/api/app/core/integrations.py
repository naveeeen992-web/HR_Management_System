"""External Integration Connectors: OCI/S3 (boto3 & oci SDK), Resend Email / SMTP, WhatsApp Cloud API & Razorpay HMAC."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import smtplib
from email.message import EmailMessage
from typing import Any

import httpx

from app.core.config import get_settings


def _get_s3_client():
    settings = get_settings()
    if not (settings.oci_s3_endpoint and settings.oci_s3_access_key and settings.oci_s3_secret_key):
        return None
    try:
        import boto3  # type: ignore

        return boto3.client(
            "s3",
            endpoint_url=settings.oci_s3_endpoint,
            aws_access_key_id=settings.oci_s3_access_key,
            aws_secret_access_key=settings.oci_s3_secret_key,
            region_name=settings.oci_s3_region,
        )
    except Exception:
        return None


def upload_to_object_storage(object_key: str, raw_bytes: bytes, content_type: str = "application/octet-stream") -> bool:
    """Upload object to OCI/S3 via boto3 S3 compatibility client or native OCI ObjectStorage SDK."""
    settings = get_settings()
    client = _get_s3_client()
    if client is not None:
        try:
            client.put_object(
                Bucket=settings.storage_bucket,
                Key=object_key,
                Body=raw_bytes,
                ContentType=content_type,
                ServerSideEncryption="AES256",
            )
            return True
        except Exception:
            pass

    if settings.oci_namespace:
        try:
            import oci  # type: ignore

            cfg = oci.config.from_file()
            os_client = oci.object_storage.ObjectStorageClient(cfg)
            os_client.put_object(
                namespace_name=settings.oci_namespace,
                bucket_name=settings.storage_bucket,
                object_name=object_key,
                put_object_body=raw_bytes,
                content_type=content_type,
            )
            return True
        except Exception:
            return False

    return False


def generate_presigned_object_url(object_key: str, *, expires_seconds: int = 900) -> str:
    """Generate a cryptographic S3 pre-signed URL via boto3 when configured, else deterministic OCI URI."""
    settings = get_settings()
    client = _get_s3_client()
    if client is not None:
        try:
            return str(
                client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": settings.storage_bucket, "Key": object_key},
                    ExpiresIn=expires_seconds,
                )
            )
        except Exception:
            pass
    return f"https://objectstorage.{settings.oci_s3_region}.oraclecloud.com/{settings.storage_bucket}/{object_key}?expires={expires_seconds}"


def _send_smtp_sync(host: str, port: int, user: str, password: str, msg: EmailMessage) -> None:
    with smtplib.SMTP(host, port, timeout=5) as server:
        server.starttls()
        if user and password:
            server.login(user, password)
        server.send_message(msg)


async def send_email_message(
    *,
    recipients: list[str],
    subject: str,
    body_text: str,
    body_html: str | None = None,
) -> dict[str, Any]:
    """Send email via Resend REST API (when RESEND_API_KEY is configured) or TLS SMTP."""
    settings = get_settings()
    if settings.resend_api_key:
        try:
            payload: dict[str, Any] = {
                "from": settings.resend_from_email,
                "to": recipients,
                "subject": subject,
                "text": body_text,
            }
            if body_html:
                payload["html"] = body_html
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                    json=payload,
                )
            if resp.is_success:
                return {"channel": "Resend", "delivered": True, "status_code": resp.status_code}
            return {"channel": "Resend", "delivered": False, "status_code": resp.status_code}
        except Exception as exc:
            return {"channel": "Resend", "delivered": False, "error": str(exc)}

    if settings.smtp_host:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.smtp_user or "peoplesync@nuvam.in"
            msg["To"] = ", ".join(recipients)
            msg.set_content(body_text)
            if body_html:
                msg.add_alternative(body_html, subtype="html")
            await asyncio.to_thread(
                _send_smtp_sync,
                settings.smtp_host,
                settings.smtp_port,
                settings.smtp_user,
                settings.smtp_password,
                msg,
            )
            return {"channel": "SMTP", "delivered": True}
        except Exception as exc:
            return {"channel": "SMTP", "delivered": False, "error": str(exc)}

    return {"channel": "DryRun", "delivered": False}


async def send_whatsapp_message(
    *,
    recipient_phone: str,
    message_text: str,
) -> dict[str, Any]:
    """Dispatch notification via WhatsApp Cloud Graph API or configured WhatsApp webhook."""
    settings = get_settings()
    if settings.whatsapp_access_token and settings.whatsapp_phone_number_id:
        try:
            url = f"https://graph.facebook.com/v20.0/{settings.whatsapp_phone_number_id}/messages"
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
                    json={
                        "messaging_product": "whatsapp",
                        "to": recipient_phone,
                        "type": "text",
                        "text": {"body": message_text[:1024]},
                    },
                )
            return {"channel": "WhatsAppCloud", "delivered": resp.is_success, "status_code": resp.status_code}
        except Exception as exc:
            return {"channel": "WhatsAppCloud", "delivered": False, "error": str(exc)}

    if settings.whatsapp_webhook_url:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    settings.whatsapp_webhook_url,
                    json={"event": "whatsapp_notification", "to": recipient_phone, "summary": message_text},
                )
            return {"channel": "WhatsAppWebhook", "delivered": resp.is_success, "status_code": resp.status_code}
        except Exception as exc:
            return {"channel": "WhatsAppWebhook", "delivered": False, "error": str(exc)}

    return {"channel": "DryRun", "delivered": False}


def verify_razorpay_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Verify Razorpay X-Razorpay-Signature HMAC-SHA256 webhook signature."""
    if not signature_header:
        return False
    secret = get_settings().razorpay_webhook_secret.encode("utf-8")
    expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())
