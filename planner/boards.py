import json
import os

from project_board_base import ProjectBoardBase

from .errors import Conflict, InvalidInput
from .storage import OUT_DIR, get_store
from .utils import find, need_str, new_id, now, parse

STATUSES = ["OPEN", "IN_PROGRESS", "COMPLETE"]


class BoardImpl(ProjectBoardBase):

    def __init__(self):
        self.boards = get_store("boards")
        self.tasks = get_store("tasks")
        self.teams = get_store("teams")
        self.users = get_store("users")

    def create_board(self, request: str):
        d = parse(request)
        name = need_str(d, "name", 64)
        desc = need_str(d, "description", 128)
        team_id = d.get("team_id")
        find(self.teams, team_id, "team")

        # board name must be unique inside ONE team
        for b in self.boards.data.values():
            if b["team_id"] == team_id and b["name"] == name:
                raise Conflict("this team already has a board named '" + name + "'")

        # use the creation_time from the request, or the current time if missing
        ctime = d.get("creation_time")
        if ctime is None:
            ctime = now()
        elif not isinstance(ctime, str):
            raise InvalidInput("'creation_time' must be text")

        bid = new_id()
        self.boards.data[bid] = {
            "name": name,
            "description": desc,
            "team_id": team_id,
            "creation_time": ctime,
            "status": "OPEN",
            "end_time": None,
            "tasks": [],  # ids of the tasks on this board
        }
        self.boards.save()
        return json.dumps({"id": bid})

    def close_board(self, request: str) -> str:
        d = parse(request)
        b = find(self.boards, d.get("id"), "board")

        if b["status"] == "CLOSED":
            raise Conflict("board is already closed")

        # every task must be COMPLETE
        for tid in b["tasks"]:
            t = self.tasks.data[tid]
            if t["status"] != "COMPLETE":
                raise InvalidInput("task '" + t["title"] + "' is not COMPLETE yet")

        b["status"] = "CLOSED"
        b["end_time"] = now()
        self.boards.save()
        return json.dumps({})

    def add_task(self, request: str) -> str:
        d = parse(request)
        b = find(self.boards, d.get("board_id"), "board")
        title = need_str(d, "title", 64)
        desc = need_str(d, "description", 128)
        uid = d.get("user_id")
        find(self.users, uid, "user")

        if b["status"] != "OPEN":
            raise InvalidInput("tasks can only be added to an OPEN board")

        # the user must belong to the team that owns this board
        team = self.teams.data[b["team_id"]]
        if uid not in team["users"]:
            raise InvalidInput("user is not a member of this board's team")

        # task title must be unique on this board
        for tid in b["tasks"]:
            if self.tasks.data[tid]["title"] == title:
                raise Conflict("this board already has a task titled '" + title + "'")

        ctime = d.get("creation_time")
        if ctime is None:
            ctime = now()
        elif not isinstance(ctime, str):
            raise InvalidInput("'creation_time' must be text")

        task_id = new_id()
        self.tasks.data[task_id] = {
            "board_id": d.get("board_id"),
            "title": title,
            "description": desc,
            "user_id": uid,
            "creation_time": ctime,
            "status": "OPEN",
        }
        b["tasks"].append(task_id)
        self.tasks.save()
        self.boards.save()
        return json.dumps({"id": task_id})

    def update_task_status(self, request: str):
        d = parse(request)
        t = find(self.tasks, d.get("id"), "task")
        status = d.get("status")
        if status not in STATUSES:
            raise InvalidInput("status must be one of " + ", ".join(STATUSES))

        # a closed board is finished, its tasks must not change
        if self.boards.data[t["board_id"]]["status"] == "CLOSED":
            raise InvalidInput("cannot change a task on a CLOSED board")

        t["status"] = status
        self.tasks.save()
        return json.dumps({})

    def list_boards(self, request: str) -> str:
        d = parse(request)
        team_id = d.get("id")
        find(self.teams, team_id, "team")

        # only OPEN boards of this team
        out = []
        for bid in self.boards.data:
            b = self.boards.data[bid]
            if b["team_id"] == team_id and b["status"] == "OPEN":
                out.append({"id": bid, "name": b["name"]})
        return json.dumps(out)

    def export_board(self, request: str) -> str:
        d = parse(request)
        bid = d.get("id")
        b = find(self.boards, bid, "board")

        if not os.path.exists(OUT_DIR):
            os.makedirs(OUT_DIR)
        filename = "board_" + bid + ".txt"
        with open(os.path.join(OUT_DIR, filename), "w", encoding="utf-8") as f:
            f.write(self._board_text(b))
        return json.dumps({"out_file": filename})

    def _board_text(self, b):
        """Build the pretty text view of a board."""
        team = self.teams.data[b["team_id"]]

        # sort the tasks into 3 groups by status
        groups = {"OPEN": [], "IN_PROGRESS": [], "COMPLETE": []}
        for tid in b["tasks"]:
            t = self.tasks.data[tid]
            groups[t["status"]].append(t)

        # progress bar: 1 '#' for every 10% done
        total = len(b["tasks"])
        done = len(groups["COMPLETE"])
        pct = 0
        if total > 0:
            pct = done * 100 // total
        bar = "#" * (pct // 10) + "-" * (10 - pct // 10)

        closed = b["end_time"]
        if closed is None:
            closed = "-"

        line = "=" * 50
        lines = [
            line,
            "  BOARD: " + b["name"],
            line,
            "  Team        : " + team["name"],
            "  Description : " + b["description"],
            "  Status      : " + b["status"],
            "  Created     : " + b["creation_time"],
            "  Closed      : " + closed,
            "  Progress    : [" + bar + "] " + str(pct) + "%  (" + str(done) + "/" + str(total) + " done)",
            "",
        ]

        # one section per status
        sections = [
            ("OPEN", "TO DO", "[ ]"),
            ("IN_PROGRESS", "IN PROGRESS", "[~]"),
            ("COMPLETE", "DONE", "[x]"),
        ]
        for key, title, mark in sections:
            tasks = groups[key]
            lines.append("-" * 50)
            lines.append("  " + title + " (" + str(len(tasks)) + ")")
            lines.append("-" * 50)
            if len(tasks) == 0:
                lines.append("  (no tasks)")
            for t in tasks:
                who = self.users.data[t["user_id"]]["display_name"]
                lines.append("  " + mark + " " + t["title"])
                lines.append("        Assigned to : " + who)
                lines.append("        Details     : " + t["description"])
            lines.append("")

        lines.append(line)
        return "\n".join(lines) + "\n"