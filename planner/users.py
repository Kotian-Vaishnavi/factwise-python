import json

from user_base import UserBase

from .errors import Conflict, InvalidInput
from .storage import get_store
from .utils import find, need_str, new_id, now, parse


class UserImpl(UserBase):

    def __init__(self):
        self.users = get_store("users")
        self.teams = get_store("teams")  # needed for get_user_teams

    def create_user(self, request: str) -> str:
        d = parse(request)
        name = need_str(d, "name", 64)
        disp = need_str(d, "display_name", 64)

        # user name must be unique
        for u in self.users.data.values():
            if u["name"] == name:
                raise Conflict("user name '" + name + "' already exists")

        uid = new_id()
        self.users.data[uid] = {
            "name": name,
            "display_name": disp,
            "creation_time": now(),
        }
        self.users.save()
        return json.dumps({"id": uid})

    def list_users(self) -> str:
        out = []
        for uid in self.users.data:
            u = self.users.data[uid]
            out.append({
                "id": uid,
                "name": u["name"],
                "display_name": u["display_name"],
                "creation_time": u["creation_time"],
            })
        return json.dumps(out)

    def describe_user(self, request: str) -> str:
        d = parse(request)
        u = find(self.users, d.get("id"), "user")
        return json.dumps({
            "name": u["name"],
            "display_name": u["display_name"],
            "creation_time": u["creation_time"],
        })

    def update_user(self, request: str) -> str:
        d = parse(request)
        u = find(self.users, d.get("id"), "user")
        new = d.get("user")
        if not isinstance(new, dict):
            raise InvalidInput("'user' must be an object")

        # the name is locked: same value is fine, a different one is not
        if "name" in new and new["name"] != u["name"]:
            raise InvalidInput("user name cannot be updated")

        if "display_name" in new:
            u["display_name"] = need_str(new, "display_name", 64)

        self.users.save()
        return json.dumps({})

    def get_user_teams(self, request: str) -> str:
        d = parse(request)
        uid = d.get("id")
        find(self.users, uid, "user")  # raises if user does not exist

        # collect every team that has this user as a member
        out = []
        for t in self.teams.data.values():
            if uid in t["users"]:
                out.append({
                    "name": t["name"],
                    "description": t["description"],
                    "creation_time": t["creation_time"],
                })
        return json.dumps(out)