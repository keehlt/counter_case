import os
import tempfile

# Force deterministic offline mode and an isolated database before app modules import.
os.environ["GROQ_API_KEY"] = ""
os.environ["DATABASE_PATH"] = os.path.join(tempfile.gettempdir(), "countercase_pytest.db")
try:
    os.remove(os.environ["DATABASE_PATH"])
except FileNotFoundError:
    pass
