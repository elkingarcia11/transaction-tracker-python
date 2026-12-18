# Transaction Tracker

A command-line application for managing transactions stored in Google Cloud
Firestore using the Firebase Admin Python SDK.

## Requirements

- Python 3
- A Firebase project with Cloud Firestore enabled
- A Firebase service-account key with access to that project's Firestore database

## Set up Cloud Firestore

1. Create or select a project in the [Firebase console](https://console.firebase.google.com/).
2. Open **Firestore Database** and create a database if the project does not
   already have one.
3. In **Project settings > Service accounts**, generate a new private key.
4. Save the downloaded JSON key as `keys/credentials.json` in the project root.

The key grants access to your Firebase project. Keep it private and do not commit
or share it. The `keys/` directory is excluded from Git.

The application uses the `clients` collection. Firestore creates the collection
when the first transaction is added; no manual collection setup is needed.

## Set up a virtual environment

From the project root, create and activate a virtual environment.

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the project's runtime dependency while the virtual environment is
active:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Activate the virtual environment again whenever you open a new terminal to
work on the project.

## Run the application

With the virtual environment active and `keys/credentials.json` in place, run:

```bash
python main.py
```

Choose an action when prompted:

- `G` — get transactions
- `A` — add a transaction
- `U` — update a transaction
- `D` — delete a transaction
- `Q` — quit

After adding a transaction, copy the displayed ID to use with `D` or `U`.
Use `G` to find a document ID before updating or deleting a transaction.
Changes apply directly to the configured Firestore project.

## Enter a transaction

Enter a positive payment such as `12`, `12.5` or `12.50` without a currency symbol
or commas. Enter the processing month, day, then four-digit year.
For February 29, enter a leap year or use `/back` to change the day. Invalid entries repeat just that prompt.

Press **Ctrl+C** or enter `/back` to re-enter the previous field. Earlier answers
are kept. Going back from the first field returns to the menu. Enter `/cancel`
to discard the whole entry. At the menu, **Ctrl+C** exits.

## Run tests

Use Python 3.11 or newer for the test suite. Run discovery from the project
root with the virtual environment active. No service-account key is needed.

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

With `FIRESTORE_EMULATOR_HOST` unset, the integration tests are skipped.
The offline tests cover validation, keyboard navigation, CLI actions,
Firebase initialization and database calls.

### Firestore integration and coverage

With Java 21 installed, download the emulator once and start it in a separate
terminal from the project root.

```bash
curl -fL https://storage.googleapis.com/firebase-preview-drop/emulator/cloud-firestore-emulator-v1.19.8.jar -o .venv/firestore-emulator.jar
java -jar .venv/firestore-emulator.jar --host 127.0.0.1 --port 8787 --project_id demo-tracker
```

Run the full suite in the activated environment on macOS or Linux.

```bash
FIRESTORE_EMULATOR_HOST=127.0.0.1:8787 python -m coverage run --branch --source=main,transaction_manager,transaction_database -m unittest discover -s tests
python -m coverage report -m --fail-under=100
```

The integration tests accept only a loopback emulator address. They use
anonymous credentials, create a unique collection per test in `demo-tracker`,
and delete their test documents afterward. Stop the emulator with Ctrl+C.

## Screenshot

![Program screenshot](./image.png)

## Acknowledgments

This project uses the
[Firebase Admin Python SDK](https://firebase.google.com/docs/reference/admin/python)
to access Cloud Firestore.

## Contact

For inquiries or feedback, email elkingarcia.11@gmail.com or connect on
[LinkedIn](https://www.linkedin.com/in/elkingarcia11/).
