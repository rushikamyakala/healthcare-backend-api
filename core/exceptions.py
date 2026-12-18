"""
Project-wide exception handling.

Every error response has the same shape so API clients can rely on it:

    {
        "success": false,
        "status_code": 400,
        "message": "Short human readable summary",
        "errors": { ...field level details... }
    }
"""
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _summarise(detail):
    """Pull the first readable message out of a DRF error payload."""
    if isinstance(detail, list) and detail:
        return _summarise(detail[0])
    if isinstance(detail, dict) and detail:
        key, value = next(iter(detail.items()))
        msg = _summarise(value)
        return msg if key in ("detail", "non_field_errors") else f"{key}: {msg}"
    return str(detail)


def custom_exception_handler(exc, context):
    # Translate Django-level errors into DRF-friendly ones first.
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(getattr(exc, "message_dict", None) or exc.messages)

    response = exception_handler(exc, context)

    if response is None:
        if isinstance(exc, IntegrityError):
            return Response(
                {
                    "success": False,
                    "status_code": status.HTTP_409_CONFLICT,
                    "message": "The request conflicts with existing data.",
                    "errors": {},
                },
                status=status.HTTP_409_CONFLICT,
            )
        # Unhandled exception: log it, never leak internals to the client.
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            {
                "success": False,
                "status_code": 500,
                "message": "An unexpected server error occurred.",
                "errors": {},
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    data = response.data
    if isinstance(exc, Http404) or response.status_code == 404:
        message = "Resource not found."
    else:
        message = _summarise(data)

    if isinstance(data, dict):
        # "detail" is already represented by `message`.
        errors = {k: v for k, v in data.items() if k != "detail"}
    else:
        errors = {"non_field_errors": data}

    response.data = {
        "success": False,
        "status_code": response.status_code,
        "message": message,
        "errors": errors,
    }
    return response
