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

    def test_guest(self):
        status, body = request("guest")
        self.assertEqual(status, 200)
        self.assertEqual(body["total_cents"], 2500)
