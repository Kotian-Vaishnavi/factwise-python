import json
import uuid
from datetime import datetime

from .errors import InvalidInput, NotFound


def parse(req):
    """Turn the JSON text into a dict, or raise an error."""
    try:
        d = json.loads(req)
    except (TypeError, ValueError):
        raise InvalidInput("request is not valid JSON")
    if not isinstance(d, dict):
        raise InvalidInput("request must be a JSON object")
    return d


def need_str(d, key, max_len):
    """Get a text field that must exist, be non-empty and not too long."""
    v = d.get(key)
    if not isinstance(v, str) or v.strip() == "":
        raise InvalidInput("'" + key + "' is required and must be non-empty text")
    v = v.strip()
    if len(v) > max_len:
        raise InvalidInput("'" + key + "' can be max " + str(max_len) + " characters")
    return v


def find(store, key, label):
    """Get a record by id from a store, or raise NotFound."""
    if not isinstance(key, str) or key not in store.data:
        raise NotFound(label + " '" + str(key) + "' not found")
    return store.data[key]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def new_id():
    return uuid.uuid4().hex