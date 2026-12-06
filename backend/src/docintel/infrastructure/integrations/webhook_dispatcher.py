"""Signed HTTP webhook/callback dispatcher for returning extracted results to external systems."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import json
import socket
from typing import Any
from urllib.parse import urlparse

import httpx

from docintel.domain.exceptions import ValidationDomainError


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_callback_url(callback_url: str, *, allow_private_urls: bool = False) -> str:
    """Validate that a callback URL is a well-formed HTTP/HTTPS URL and SSRF-safe."""
    cleaned = callback_url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValidationDomainError(
            code="VALIDATION_FAILED",
            message="callback_url must be a valid http:// or https:// URL.",
        )
    if not allow_private_urls:
        host = parsed.hostname.lower()
        if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
            raise ValidationDomainError(
                code="VALIDATION_FAILED",
                message="callback_url cannot target localhost or loopback addresses.",
            )
        try:
            addr_info = socket.getaddrinfo(host, None)
            for item in addr_info:
                ip_str = item[4][0]
                if _is_blocked_ip(ip_str):
                    raise ValidationDomainError(
                        code="VALIDATION_FAILED",
                        message="callback_url cannot target private or link-local IP ranges.",
                    )
        except socket.gaierror:
            # Allow unresolved external hostnames at validation time if DNS is external;
            # IP literals are still caught above.
            try:
                if _is_blocked_ip(host):
                    raise ValidationDomainError(
                        code="VALIDATION_FAILED",
                        message="callback_url cannot target private or link-local IP ranges.",
                    )
            except ValueError:
                pass
    return cleaned


def sign_webhook_payload(payload_bytes: bytes, secret: str) -> str:
    """Compute HMAC-SHA256 signature for webhook payload verification."""
    digest = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


async def deliver_extraction_callback(
    *,
    callback_url: str,
    payload: dict[str, Any],
    signing_secret: str,
    correlation_id: str,
    timeout_seconds: float = 10.0,
    max_retries: int = 3,
    allow_private_urls: bool = False,
) -> dict[str, Any]:
    """Deliver extracted document payload to an external system with HMAC signature and retries."""
    url = validate_callback_url(callback_url, allow_private_urls=allow_private_urls)
    body_bytes = json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
    signature = sign_webhook_payload(body_bytes, signing_secret)
    headers = {
        "Content-Type": "application/json",
        "X-DocIntel-Event": "document.processing.completed",
        "X-DocIntel-Signature": signature,
        "X-Correlation-ID": correlation_id,
    }

    last_error: str | None = None
    last_status: int | None = None
    attempts = 0

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        for attempt in range(1, max(1, max_retries) + 1):
            attempts = attempt
            try:
                res = await client.post(url, content=body_bytes, headers=headers)
                last_status = res.status_code
                if 200 <= res.status_code < 300:
                    return {
                        "delivered": True,
                        "status_code": res.status_code,
                        "attempts": attempts,
                        "callback_url": url,
                        "error": None,
                    }
                last_error = f"External endpoint returned HTTP {res.status_code}"
            except httpx.HTTPError as exc:
                last_error = str(exc)[:300]

            if attempt < max_retries:
                await asyncio.sleep(0.5 * (2 ** (attempt - 1)))

    return {
        "delivered": False,
        "status_code": last_status,
        "attempts": attempts,
        "callback_url": url,
        "error": last_error,
    }
