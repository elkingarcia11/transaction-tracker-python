import unittest
from unittest.mock import patch

from firebase_admin import firestore

from transaction_database import TransactionDatabase
from transaction_manager import TransactionManager


class TransactionTests(unittest.TestCase):
    def setUp(self):
        database = patch.object(TransactionDatabase, "initialize_database")
        self.collection = database.start().return_value
        self.addCleanup(database.stop)
        self.collection.where.return_value = self.collection
        self.collection.limit.return_value = self.collection
        self.collection.stream.return_value = []
        ref = self.collection.document.return_value
        ref.id = "NewId123"
        self.collection.add.return_value = (None, ref)
        self.manager = TransactionManager()
        self.fields = [" Alice ", "INV", "R1", "12.50", "2", "29", "2024"]

    def run_cli(self, *answers):
        with patch("builtins.input", side_effect=[*answers, "q"]), patch("builtins.print"):
            self.manager.main()

    def test_add_and_update(self):
        self.run_cli("a", *self.fields, "u", "abc", *self.fields)
        expected = dict(name="alice", invoice="inv", receipt="r1", amount=12.5,
                        date_processed="2024-02-29")
        self.collection.add.assert_called_once_with(
            dict(expected, date_added=firestore.SERVER_TIMESTAMP)
        )
        self.collection.document.assert_called_with("abc")
        self.collection.document.return_value.update.assert_called_once_with(expected)

    def test_duplicate_declined(self):
        self.collection.stream.return_value = [object()]
        self.run_cli("a", *self.fields, "n")
        self.collection.add.assert_not_called()

    def test_invalid_date(self):
        self.run_cli("a", *self.fields[:4], "2", "29", "2023", "/cancel")
        self.collection.add.assert_not_called()

    def test_retry_each_field(self):
        self.run_cli("a", *self.fields[:3], "", "-1", "0", "NaN", "inf", "1e3",
                     "3.456", "12.50", "0", "13", "02", "00", "30", "29",
                     "24", "0000", "2023", "/back", "28", "2023")
        item = self.collection.add.call_args.args[0]
        self.assertEqual(item["amount"], 12.5)
        self.assertEqual(item["date_processed"], "2023-02-28")

    def test_back_and_change_month_on_update(self):
        self.run_cli("u", "abc", *self.fields[:-2], KeyboardInterrupt, "4", "31", "30", "2024")
        item = self.collection.document.return_value.update.call_args.args[0]
        self.assertEqual(item["date_processed"], "2024-04-30")
        self.assertEqual(item["name"], "alice")

    def test_back_at_start_and_cancel(self):
        self.run_cli("a", "/back", "u", "abc", "Alice", "/cancel")
        self.collection.add.assert_not_called()
        self.collection.document.return_value.update.assert_not_called()

    def test_search_and_delete(self):
        self.run_cli("g", "y", "ALICE", "d", "abc")
        self.assertEqual(self.collection.where.call_args.kwargs["filter"].value, "alice")
        self.collection.document.assert_called_with("abc")
        self.collection.document.return_value.delete.assert_called_once()

    def test_missing_document(self):
        doc = self.collection.document.return_value
        doc.get.return_value.exists = False
        self.run_cli("u", "missing", "/cancel", "d", "missing", "/cancel")
        doc.update.assert_not_called()
        doc.delete.assert_not_called()

    def test_recent_after_back_and_invalid_count(self):
        self.run_cli("?", "g", "y", "/back", "n", "0", "2")
        self.collection.order_by.return_value.limit.assert_called_once_with(2)

    def test_duplicate_accepted_after_back(self):
        self.collection.stream.return_value = [object()]
        self.run_cli("a", *self.fields, "/back", "/back", "28", "2024", "yes", "y")
        self.collection.add.assert_called_once()
        self.assertEqual(self.collection.add.call_args.args[0]["date_processed"], "2024-02-28")

    def test_path_rejected_before_lookup(self):
        self.run_cli("d", "a/b/c", "/back")
        self.collection.document.assert_not_called()

    def test_exit_without_writes(self):
        for answers in [(EOFError,), (KeyboardInterrupt,), ("a", "Amy", EOFError)]:
            with self.subTest(answers=answers):
                self.run_cli(*answers)
        self.collection.add.assert_not_called()

    def test_entry_point(self):
        import runpy
        with patch("builtins.input", return_value="q") as read, patch("builtins.print"):
            runpy.run_module("main", run_name="__main__")
            runpy.run_module("main", run_name="import_test")
        read.assert_called_once()

    def test_aligned_prompts_and_added_id(self):
        answers = ["a", *self.fields, "d", "NewId123", "q"]
        with patch("builtins.input", side_effect=answers) as read, patch("builtins.print") as output:
            self.manager.main()
        prompts = [call.args[0] for call in read.call_args_list]
        self.assertEqual(len(set(map(len, prompts))), 1)
        self.assertEqual([p.split()[1] for p in prompts[5:8]], ["month", "day", "year"])
        prefix = "Result:".ljust(len(prompts[0]))
        output.assert_any_call(f"{prefix}Transaction added. ID: NewId123")
        self.collection.document.assert_called_with("NewId123")
