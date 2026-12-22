"""Local GrafanaCON demo. Enable OTLP with OTEL_EXPORTER_OTLP_ENDPOINT."""
import json
import logging
import os
from pathlib import Path
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

log = logging.getLogger("checkout")
tracer = counter = None
release = os.getenv("RELEASE", "local")


def telemetry():
    global tracer, counter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
    from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter

    resource = Resource.create({"service.name": "stage-checkout", "service.version": release})
    traces = TracerProvider(resource=resource)
    traces.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    tracer = traces.get_tracer("checkout")
    logs = LoggerProvider(resource=resource)
    logs.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
    log.addHandler(LoggingHandler(logger_provider=logs))
    reader = PeriodicExportingMetricReader(OTLPMetricExporter(), export_interval_millis=5000)
    metrics = MeterProvider(resource=resource, metric_readers=[reader])
    counter = metrics.get_meter("checkout").create_counter("demo_checkouts")


class InvalidCart(ValueError):
    pass


def cents(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InvalidCart(f"{name} must be a non-negative integer")
    return value


def step(name, mode):
    if not tracer:
        return nullcontext()
    return tracer.start_as_current_span(name, attributes={"checkout.mode": mode})


def checkout(cart, mode="unknown"):
    with step("checkout.validate", mode):
        if cart.get("subtotal_cents") is None:
            raise InvalidCart("subtotal_cents is required")
        subtotal = cents(cart["subtotal_cents"], "subtotal_cents")
        discount_raw = cart.get("discount_cents", 0)
        discount = cents(discount_raw or 0, "discount_cents")
    with step("checkout.create_order", mode):
        return {"total_cents": max(subtotal - discount, 0)}


PAGE = Path(__file__).with_name("store.html").read_text(encoding="utf8")


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, mime="application/json"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(200, PAGE, "text/html")

    def do_POST(self):
        if self.path not in ("/checkout/member", "/checkout/guest"):
            return self.send_error(404)
        mode = self.path.split("/")[-1]
        with tracer.start_as_current_span("POST /checkout") if tracer else nullcontext() as span:
            tid = format(span.get_span_context().trace_id, "032x") if span else "offline"
            if span:
                span.set_attributes({"mode": mode, "checkout.mode": mode, "release": release})
            try:
                with step("checkout.cart_lookup", mode):
                    cart = {"subtotal_cents": 2500}
                    if mode == "member":
                        cart["discount_cents"] = 500
                body, status = checkout(cart, mode), 200
            except InvalidCart as error:
                body, status = {"error": str(error)}, 400
                log.warning("checkout rejected mode=%s trace_id=%s error=%r", mode, tid, error)
            except Exception as error:
                body, status = {"error": "Checkout failed"}, 500
                if span:
                    from opentelemetry.trace import StatusCode
                    span.record_exception(error)
                    span.set_status(StatusCode.ERROR, f"{type(error).__name__}: {error}")
                log.exception("checkout failed mode=%s trace_id=%s error=%r", mode, tid, error)
            attrs = {"mode": mode, "status": str(status), "release": release}
            if span:
                span.set_attributes(attrs)
                counter.add(1, attrs)
            log.info("checkout mode=%s status=%s release=%s trace_id=%s", mode, status, release, tid)
            self.reply(status, json.dumps(dict(body, trace_id=tid, release=release)))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        telemetry()
    ThreadingHTTPServer(("127.0.0.1", int(os.getenv("PORT", "8080"))), Handler).serve_forever()
