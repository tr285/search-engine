"""
OpenTelemetry tracing setup.
Instruments FastAPI, SQLAlchemy, HTTPX, and Redis.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI


def setup_tracing(app: "FastAPI | None" = None) -> None:
    """Initialise OpenTelemetry tracing if enabled."""
    from app.core.config import settings

    if not settings.OTEL_ENABLED:
        return

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
        from opentelemetry.instrumentation.redis import RedisInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

        resource = Resource.create({SERVICE_NAME: settings.APP_NAME})
        provider = TracerProvider(resource=resource)

        exporter = OTLPSpanExporter(endpoint=settings.OTEL_ENDPOINT, insecure=True)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        if app:
            FastAPIInstrumentor.instrument_app(app)
        SQLAlchemyInstrumentor().instrument()
        RedisInstrumentor().instrument()
        HTTPXClientInstrumentor().instrument()

        from app.core.logging import logger
        logger.info(f"OpenTelemetry tracing enabled → {settings.OTEL_ENDPOINT}")

    except ImportError as exc:
        from app.core.logging import logger
        logger.warning(f"OpenTelemetry not fully installed, tracing disabled: {exc}")
    except Exception as exc:
        from app.core.logging import logger
        logger.warning(f"OpenTelemetry setup failed: {exc}")
