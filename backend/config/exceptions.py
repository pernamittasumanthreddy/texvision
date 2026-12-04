"""Custom DRF exception handler and shared permissions for TexVision AI."""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("texvision.api")


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Return structured JSON error payloads while preserving DRF status codes."""
    response = exception_handler(exc, context)
    if response is not None:
        return Response(
            {
                "error": True,
                "status_code": response.status_code,
                "detail": response.data,
            },
            status=response.status_code,
        )

    logger.exception("Unhandled API exception: %s", exc)
    return Response(
        {
            "error": True,
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
            "detail": "An unexpected internal server error occurred.",
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
