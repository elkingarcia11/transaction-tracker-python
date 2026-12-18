import unittest
from pathlib import Path
from unittest.mock import patch

from firebase_admin import firestore

import transaction_database as module


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.admin = self.enterContext(patch.object(module, "firebase_admin"))
        self.client = self.enterContext(patch.object(firestore, "client"))
        self.certificate = self.enterContext(patch.object(module.credentials, "Certificate"))
        self.db = module.TransactionDatabase("clients")
        self.collection = self.client.return_value.collection.return_value

    def test_reuses_app(self):
        self.client.assert_called_once_with(self.admin.get_app.return_value)
        self.client.return_value.collection.assert_called_once_with("clients")
        self.certificate.assert_not_called()
        self.admin.initialize_app.assert_not_called()

    def test_first_initialization(self):
        self.admin.get_app.side_effect = ValueError
        module.TransactionDatabase("other")
        key = Path(module.__file__).resolve().parent / "keys" / "credentials.json"
        self.certificate.assert_called_once_with(str(key))
        self.admin.initialize_app.assert_called_once_with(self.certificate.return_value)
        self.client.assert_called_with(self.admin.initialize_app.return_value)
        self.client.return_value.collection.assert_called_with("other")

    def test_invalid_lookup_types(self):
        self.assertIsNone(self.db.get_items_by_name(None))
        self.assertIsNone(self.db.get_items_by_id(123))
        self.collection.where.assert_not_called()
        self.collection.document.assert_not_called()

    def test_lookup(self):
        doc = self.collection.document.return_value.get.return_value
        doc.exists = False
        self.assertIsNone(self.db.get_items_by_id("abc"))
        doc.exists = True
        self.assertIs(self.db.get_items_by_id("abc"), doc)
        self.collection.document.assert_called_with("abc")

    def test_name_filter(self):
        query = self.collection.where.return_value
        self.assertIs(self.db.get_items_by_name("amy"), query.stream.return_value)
        field = self.collection.where.call_args.kwargs["filter"]
        self.assertEqual((field.field_path, field.op_string, field.value), ("name", "==", "amy"))

    def test_recent(self):
        query = self.collection.order_by.return_value
        self.assertIs(self.db.get_last_x_items(3), query.limit.return_value.stream.return_value)
        self.collection.order_by.assert_called_once_with("date_added", direction=firestore.Query.DESCENDING)
        query.limit.assert_called_once_with(3)

    def test_duplicate_filters(self):
        item = dict(name="amy", amount=10, date_processed="2024-01-01")
        self.collection.where.return_value = self.collection
        self.collection.limit.return_value.stream.side_effect = [[], [object()]]
        self.assertFalse(self.db.does_exist(item))
        filters = [call.kwargs["filter"] for call in self.collection.where.call_args_list]
        self.assertEqual([(f.field_path, f.op_string, f.value) for f in filters],
                         [(key, "==", value) for key, value in item.items()])
        self.collection.limit.assert_called_once_with(1)
        self.assertTrue(self.db.does_exist(item))

    def test_write_operations(self):
        ref = self.collection.document.return_value
        ref.id = "new-id"
        self.collection.add.return_value = (None, ref)
        self.assertEqual(self.db.insert_item({"amount": 10}), "new-id")
        self.collection.add.assert_called_once_with({"amount": 10, "date_added": firestore.SERVER_TIMESTAMP})
        self.db.update_item("abc", {"amount": 12})
        self.collection.document.assert_called_with("abc")
        self.collection.document.return_value.update.assert_called_once_with({"amount": 12})
        self.db.delete_item("xyz")
        self.collection.document.assert_called_with("xyz")
        self.collection.document.return_value.delete.assert_called_once_with()
