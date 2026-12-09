import json
import os

# project root = the folder that contains manage.py
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(ROOT, "db")    # data files go here
OUT_DIR = os.path.join(ROOT, "out")  # exported boards go here


class Store:
    """One JSON file = one collection (users, teams, ...)."""

    def __init__(self, name):
        self.path = os.path.join(DB_DIR, name + ".json")
        self.data = {}  # {id: record}, kept in memory so reads are fast

        # if the file already exists, load it
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                self.data = json.load(f)

    def save(self):
        if not os.path.exists(DB_DIR):
            os.makedirs(DB_DIR)

        # write to a temp file first, then swap, so the real file is never half-written
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)


_stores = {}


def get_store(name):
    """Give the same Store to everyone who asks for the same name."""
    if name not in _stores:
        _stores[name] = Store(name)
    return _stores[name]