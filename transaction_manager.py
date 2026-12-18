import re
from calendar import monthrange
from datetime import date
from decimal import Decimal

from transaction_database import TransactionDatabase


class Back(Exception):
    """Return to the preceding prompt."""


class Cancel(Exception):
    """Discard the current action."""


def aligned(label):
    return f"{label + ':':<32}"


def ask(prompt, validate=str):
    while True:
        try:
            value = input(aligned(prompt)).strip()
        except KeyboardInterrupt:
            print()
            raise Back from None
        if value.lower() == "/back":
            raise Back
        if value.lower() == "/cancel":
            raise Cancel
        if not value:
            print("This field is required.")
            continue
        try:
            return validate(value)
        except ValueError as error:
            print(error)


def amount_paid(value):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", value):
        raise ValueError("Enter dollars and up to two decimal places, e.g. 12.50.")
    amount = float(value)
    if amount <= 0:
        raise ValueError("Amount paid must be greater than zero.")
    if Decimal(str(amount)) != Decimal(value):
        raise ValueError("Amount is too large to store accurately.")
    return amount


def number_between(low, high, width, exact=False):
    def validate(value):
        if (value.isascii() and value.isdecimal() and len(value) <= width
                and (not exact or len(value) == width)
                and low <= int(value) <= high):
            return int(value)
        if exact:
            raise ValueError(f"Enter {width} digits between {low:0{width}d} and {high}.")
        raise ValueError(f"Enter a whole number from {low} to {high}.")

    return validate


def yes_no(value):
    if value.lower() not in ("y", "n"):
        raise ValueError("Enter Y or N.")
    return value.lower() == "y"


class TransactionManager:
    def __init__(self):
        self.db = TransactionDatabase("clients")

    def existing_id(self, value):
        if "/" in value or not self.db.get_items_by_id(value):
            raise ValueError("Transaction not found. Try another ID.")
        return value

    def edit_transaction(self, updating=False):
        fields = [
            ("name", "Name", str.lower),
            ("invoice", "Invoice number", str.lower),
            ("receipt", "Receipt number", str.lower),
            ("amount", "Amount paid (e.g. 12.50)", amount_paid),
            ("month", "Processing month (1-12)", number_between(1, 12, 2)),
        ]
        if updating:
            fields.insert(0, ("id", "Transaction ID to update", self.existing_id))

        values = {}
        step = 0
        while True:
            try:
                if step < len(fields):
                    key, label, validate = fields[step]
                elif step == len(fields):
                    # Allow February 29 until the year is known.
                    last = monthrange(2000, values["month"])[1]
                    key, label = "day", f"Processing day (1-{last})"
                    validate = number_between(1, last, 2)
                elif step == len(fields) + 1:
                    key, label = "year", "Processing year (YYYY)"
                    validate = number_between(1, 9999, 4, exact=True)
                else:
                    item = {k: values[k] for k in ("name", "invoice", "receipt", "amount")}
                    item["date_processed"] = date(
                        values["year"], values["month"], values["day"]
                    ).isoformat()
                    if updating:
                        self.db.update_item(values["id"], item)
                        print("Transaction updated.")
                    else:
                        if self.db.does_exist(item) and not ask(
                            "Duplicate found. Add it? (y/n)", yes_no
                        ):
                            print("Duplicate skipped.")
                            return
                        item_id = self.db.insert_item(item)
                        print(f"{aligned('Result')}Transaction added. ID: {item_id}")
                    return
                values[key] = ask(label, validate)
                if key == "year" and values["day"] > monthrange(values["year"], values["month"])[1]:
                    print("February 29 requires a leap year. Retry the year or use /back to change the day.")
                    continue
                step += 1
            except Back:
                if step == 0:
                    return
                step -= 1

    def get_items(self):
        while True:
            by_name = ask("Search by name? (y/n)", yes_no)
            try:
                if by_name:
                    return self.db.get_items_by_name(ask("Full name", str.lower))
                count = ask("Number of recent transactions", number_between(1, 2147483647, 10))
                return self.db.get_last_x_items(count)
            except Back:
                continue

    def main(self):
        print("G Get   A Add   U Update   D Delete   Q Quit")
        print("Ctrl+C or /back goes back one field. /cancel returns to the menu.")
        while True:
            try:
                command = input(aligned("Action (G/A/U/D/Q)")).strip().lower()
            except (KeyboardInterrupt, EOFError):
                return
            try:
                if command == "q":
                    return
                if command == "g":
                    for item in self.get_items():
                        print(f"{item.id} => {item.to_dict()}")
                elif command in ("a", "u"):
                    self.edit_transaction(updating=command == "u")
                elif command == "d":
                    item_id = ask("Transaction ID to delete", self.existing_id)
                    self.db.delete_item(item_id)
                    print("Transaction deleted.")
                else:
                    print("Enter G, A, U, D or Q.")
            except (Back, Cancel):
                continue
            except EOFError:
                return
