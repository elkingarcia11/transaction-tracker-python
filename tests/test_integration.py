"""Exercise the real SDK against a loopback Firestore emulator only."""
import io
import os
import socket
import unittest
from datetime import datetime
from unittest.mock import patch
from uuid import uuid4

import firebase_admin
from firebase_admin import firestore
from google.auth.credentials import AnonymousCredentials

from transaction_manager import TransactionManager


@unittest.skipUnless(os.getenv("FIRESTORE_EMULATOR_HOST"), "Firestore emulator not configured")
class FirestoreIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        host, _, port = os.environ["FIRESTORE_EMULATOR_HOST"].partition(":")
        if host != "127.0.0.1" or not port.isdecimal():
            raise ValueError("Use FIRESTORE_EMULATOR_HOST=127.0.0.1:PORT")
        with socket.create_connection((host, int(port)), timeout=2):
            pass
        app = firebase_admin.initialize_app(
            AnonymousCredentials(), {"projectId": "demo-tracker"}
        )
        cls.addClassCleanup(firebase_admin.delete_app, app)
        cls.client = firestore.client(app)

    def setUp(self):
        self.manager = TransactionManager()
        self.db = self.manager.db
        self.collection = self.client.collection("test_" + uuid4().hex)
        self.db.collection = self.collection
        self.addCleanup(self.clear_collection)
        self.fields = ["Alice", "INV", "R1", "12.50", "02", "29", "2024"]

    def clear_collection(self):
        for doc in self.collection.stream():
            doc.reference.delete()

    def cli(self, *answers):
        with patch("builtins.input", side_effect=[*answers, "q"]), \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            self.manager.main()
        return output.getvalue()

    def test_cli_lifecycle(self):
        output = self.cli("a", *self.fields)
        original, = self.collection.stream()
        self.assertIn(f"Transaction added. ID: {original.id}", output)
        created = original.get("date_added")
        self.assertIsInstance(created, datetime)
        self.assertIn(original.id, self.cli("g", "y", "ALICE"))
        self.cli("u", original.id, "Bob", "Inv2", "R2", "0", "9.99", "2", "29", "2023", "/back", "28", "2023")
        updated = self.db.get_items_by_id(original.id)
        self.assertEqual(updated.to_dict(), dict(
            name="bob", invoice="inv2", receipt="r2", amount=9.99,
            date_processed="2023-02-28", date_added=created,
        ))
        self.assertEqual(list(self.db.get_items_by_name("alice")), [])
        self.cli("d", original.id)
        self.assertIsNone(self.db.get_items_by_id(original.id))

    def test_duplicate_choices_and_matching(self):
        self.cli("a", *self.fields, "a", *self.fields, "n")
        doc, = self.collection.stream()
        for field, value in [("amount", 1), ("date_processed", "2024-02-28"), ("name", "bob")]:
            self.assertFalse(self.db.does_exist({**doc.to_dict(), field: value}))
        self.cli("a", *self.fields, "y")
        self.assertEqual(len(list(self.collection.stream())), 2)

    def test_recent_order_and_cancel(self):
        self.cli("a", *self.fields)
        first, = self.collection.stream()
        self.cli("a", "Bob", *self.fields[1:])
        self.cli("u", first.id, "Other", "/cancel", "d", "/back")
        output = self.cli("g", "n", "1")
        self.assertIn("bob", output)
        self.assertNotIn(first.id, output)
        self.assertEqual(self.db.get_items_by_id(first.id).get("name"), "alice")
