import json
import unittest
from unittest.mock import Mock, patch
from app import Handler, InvalidCart, checkout


def request(mode):
    handler = Mock(path="/checkout/" + mode)
    Handler.do_POST(handler)
    status, body = handler.reply.call_args.args
    return status, json.loads(body)


class CheckoutTests(unittest.TestCase):
    def test_member(self):
        status, body = request("member")
        self.assertEqual(status, 200)
        self.assertEqual(body["total_cents"], 2000)

    def test_required_subtotal(self):
        with self.assertRaises(InvalidCart):
            checkout({"discount_cents": 500})

    def test_discount_applied(self):
        self.assertEqual(checkout({"subtotal_cents": 2500, "discount_cents": 500}), {"total_cents": 2000})

    def test_none_discount_is_zero(self):
        self.assertEqual(checkout({"subtotal_cents": 2500, "discount_cents": None}), {"total_cents": 2500})

    def test_negative_discount_rejected(self):
        with self.assertRaises(InvalidCart):
            checkout({"subtotal_cents": 2500, "discount_cents": -1})

    def test_total_clamped_at_zero(self):
        self.assertEqual(checkout({"subtotal_cents": 300, "discount_cents": 500}), {"total_cents": 0})

    def test_invalid_cart_returns_400(self):
        with patch("app.checkout", side_effect=InvalidCart("subtotal_cents is required")):
            status, body = request("guest")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "subtotal_cents is required")

    def test_unexpected_error_returns_500(self):
        with patch("app.checkout", side_effect=KeyError("discount_cents")):
            status, _ = request("guest")
        self.assertEqual(status, 500)

    def test_missing_discount_preserves_subtotal(self):
        self.assertEqual(checkout({"subtotal_cents": 1299}), {"total_cents": 1299})

    def test_guest_cart_without_discount(self):
        self.assertEqual(checkout({"subtotal_cents": 2500}, mode="guest"), {"total_cents": 2500})

    def test_guest(self):
        status, body = request("guest")
        self.assertEqual(status, 200)
        self.assertEqual(body["total_cents"], 2500)


class TracingTests(unittest.TestCase):
    def setUp(self):
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
        self.exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        patcher = patch.multiple("app", tracer=provider.get_tracer("test"), counter=Mock())
        patcher.start()
        self.addCleanup(patcher.stop)

    def spans(self):
        return {span.name: span for span in self.exporter.get_finished_spans()}

    def test_guest_child_spans(self):
        status, _ = request("guest")
        self.assertEqual(status, 200)
        spans = self.spans()
        root = spans["POST /checkout"]
        for name in ("checkout.cart_lookup", "checkout.validate", "checkout.create_order"):
            self.assertEqual(spans[name].parent.span_id, root.context.span_id)
            self.assertEqual(spans[name].attributes["checkout.mode"], "guest")

    def test_unexpected_error_recorded_on_span(self):
        from opentelemetry.trace import StatusCode
        with patch("app.checkout", side_effect=KeyError("discount_cents")):
            status, _ = request("guest")
        self.assertEqual(status, 500)
        root = self.spans()["POST /checkout"]
        self.assertEqual(root.status.status_code, StatusCode.ERROR)
        self.assertIn("KeyError", root.status.description)
        self.assertEqual(root.events[0].name, "exception")
        self.assertIn("exception.stacktrace", root.events[0].attributes)
