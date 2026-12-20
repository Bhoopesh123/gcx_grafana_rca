import json
import unittest
from unittest.mock import Mock
from app import Handler, checkout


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
        with self.assertRaises(KeyError):
            checkout({"discount_cents": 500})

    def test_missing_discount_preserves_subtotal(self):
        self.assertEqual(checkout({"subtotal_cents": 1299}), {"total_cents": 1299})

    def test_guest(self):
        status, body = request("guest")
        self.assertEqual(status, 200)
        self.assertEqual(body["total_cents"], 2500)
