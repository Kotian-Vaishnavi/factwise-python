import json

from team_base import TeamBase

from .errors import Conflict, InvalidInput
from .storage import get_store
from .utils import find, need_str, new_id, now, parse

MAX_USERS = 50


class TeamImpl(TeamBase):

    def __init__(self):
        self.teams = get_store("teams")
        self.users = get_store("users")

    # ---------- small helpers ----------

    def _name_free(self, name, own_id):
        """Team name must be unique. own_id = this team's id (None when creating)."""
        for tid in self.teams.data:
            if tid != own_id and self.teams.data[tid]["name"] == name:
                raise Conflict("team name '" + name + "' already exists")

    def _info(self, t):
        """The 4 public fields of a team."""
        return {
            "name": t["name"],
            "description": t["description"],
            "creation_time": t["creation_time"],
            "admin": t["admin"],
        }

    def _get_ids(self, d):
        """Read and check the 'users' list from a request."""
        ids = d.get("users")
        if not isinstance(ids, list) or len(ids) == 0:
            raise InvalidInput("'users' must be a non-empty list")
        if len(ids) > MAX_USERS:
            raise InvalidInput("max " + str(MAX_USERS) + " users per request")

        clean = []
        for i in ids:
            if not isinstance(i, str):
                raise InvalidInput("user ids must be text")
            if i not in clean:  # skip repeated ids
                clean.append(i)
        return clean

    # ---------- the API ----------

    def create_team(self, request: str) -> str:
        d = parse(request)
        name = need_str(d, "name", 64)
        desc = need_str(d, "description", 128)
        admin = d.get("admin")
        find(self.users, admin, "user")  # admin must be a real user
        self._name_free(name, None)

        tid = new_id()
        self.teams.data[tid] = {
            "name": name,
            "description": desc,
            "creation_time": now(),
            "admin": admin,
            "users": [admin],  # the admin is automatically a member
        }
        self.teams.save()
        return json.dumps({"id": tid})

    def list_teams(self) -> str:
        out = []
        for tid in self.teams.data:
            item = self._info(self.teams.data[tid])
            item["id"] = tid
            out.append(item)
        return json.dumps(out)

    def describe_team(self, request: str) -> str:
        d = parse(request)
        t = find(self.teams, d.get("id"), "team")
        return json.dumps(self._info(t))

    def update_team(self, request: str) -> str:
        d = parse(request)
        tid = d.get("id")
        t = find(self.teams, tid, "team")
        new = d.get("team")
        if not isinstance(new, dict):
            raise InvalidInput("'team' must be an object")

        # start with the old values, replace only what was sent
        name = t["name"]
        desc = t["description"]
        admin = t["admin"]
        if "name" in new:
            name = need_str(new, "name", 64)
        if "description" in new:
            desc = need_str(new, "description", 128)
        if "admin" in new:
            admin = new["admin"]

        # check everything BEFORE changing anything
        find(self.users, admin, "user")
        self._name_free(name, tid)
        if admin not in t["users"] and len(t["users"]) >= MAX_USERS:
            raise InvalidInput("team already has " + str(MAX_USERS) + " users")

        t["name"] = name
        t["description"] = desc
        t["admin"] = admin
        if admin not in t["users"]:  # a new admin joins the team
            t["users"].append(admin)
        self.teams.save()
        return json.dumps({})

    def add_users_to_team(self, request: str):
        d = parse(request)
        t = find(self.teams, d.get("id"), "team")
        ids = self._get_ids(d)

        # check every user first
        for uid in ids:
            find(self.users, uid, "user")

        # keep only the ones not already in the team
        new_ones = []
        for uid in ids:
            if uid not in t["users"]:
                new_ones.append(uid)

        if len(t["users"]) + len(new_ones) > MAX_USERS:
            raise InvalidInput("a team can have max " + str(MAX_USERS) + " users")

        t["users"] = t["users"] + new_ones
        self.teams.save()
        return json.dumps({})

    def remove_users_from_team(self, request: str):
        d = parse(request)
        t = find(self.teams, d.get("id"), "team")
        ids = self._get_ids(d)

        if t["admin"] in ids:
            raise InvalidInput("admin cannot be removed from the team")

        # keep everyone who is not being removed (non-members are just ignored)
        keep = []
        for uid in t["users"]:
            if uid not in ids:
                keep.append(uid)
        t["users"] = keep
        self.teams.save()
        return json.dumps({})

    def list_team_users(self, request: str):
        d = parse(request)
        t = find(self.teams, d.get("id"), "team")

        out = []
        for uid in t["users"]:
            u = self.users.data[uid]
            out.append({
                "id": uid,
                "name": u["name"],
                "display_name": u["display_name"],
            })
        return json.dumps(out)