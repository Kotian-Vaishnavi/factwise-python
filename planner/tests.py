import json
import os
import shutil
import tempfile

from django.test import SimpleTestCase

from planner import boards, storage
from planner.boards import BoardImpl
from planner.errors import Conflict, InvalidInput, NotFound
from planner.teams import TeamImpl
from planner.users import UserImpl


class BaseTest(SimpleTestCase):
    """Gives every test a fresh, empty database in a temp folder."""

    def setUp(self):
        self.old_db = storage.DB_DIR
        self.old_out = boards.OUT_DIR
        self.tmp = tempfile.mkdtemp()

        storage.DB_DIR = self.tmp   # data files go to the temp folder
        boards.OUT_DIR = self.tmp   # exported files too
        storage._stores.clear()     # forget old in-memory data

        self.u = UserImpl()
        self.t = TeamImpl()
        self.b = BoardImpl()

    def tearDown(self):
        storage.DB_DIR = self.old_db
        boards.OUT_DIR = self.old_out
        shutil.rmtree(self.tmp)

    # ---- shortcuts so the tests stay short ----

    def make_user(self, name="shiin"):
        req = json.dumps({"name": name, "display_name": name.title()})
        return json.loads(self.u.create_user(req))["id"]

    def make_team(self, admin, name="alpha"):
        req = json.dumps({"name": name, "description": "d", "admin": admin})
        return json.loads(self.t.create_team(req))["id"]

    def make_board(self, team, name="sprint 1"):
        req = json.dumps({"name": name, "description": "d", "team_id": team})
        return json.loads(self.b.create_board(req))["id"]

    def make_task(self, board, user, title="task 1"):
        req = json.dumps({"board_id": board, "title": title,
                          "description": "d", "user_id": user})
        return json.loads(self.b.add_task(req))["id"]

    def set_status(self, task, status):
        self.b.update_task_status(json.dumps({"id": task, "status": status}))


class UserTests(BaseTest):

    def test_create_and_describe(self):
        uid = self.make_user("shiin")
        res = json.loads(self.u.describe_user(json.dumps({"id": uid})))
        self.assertEqual(res["name"], "shiin")

    def test_duplicate_name_rejected(self):
        self.make_user("shiin")
        with self.assertRaises(Conflict):
            self.make_user("shiin")

    def test_name_too_long(self):
        with self.assertRaises(InvalidInput):
            self.make_user("a" * 65)

    def test_bad_json(self):
        with self.assertRaises(InvalidInput):
            self.u.create_user("not json")

    def test_name_cannot_be_updated(self):
        uid = self.make_user("shiin")
        req = json.dumps({"id": uid, "user": {"name": "other"}})
        with self.assertRaises(InvalidInput):
            self.u.update_user(req)

    def test_display_name_can_be_updated(self):
        uid = self.make_user("shiin")
        req = json.dumps({"id": uid, "user": {"display_name": "New"}})
        self.u.update_user(req)
        res = json.loads(self.u.describe_user(json.dumps({"id": uid})))
        self.assertEqual(res["display_name"], "New")

    def test_unknown_user(self):
        with self.assertRaises(NotFound):
            self.u.describe_user(json.dumps({"id": "nope"}))


class TeamTests(BaseTest):

    def test_admin_is_member(self):
        uid = self.make_user()
        tid = self.make_team(uid)
        res = json.loads(self.t.list_team_users(json.dumps({"id": tid})))
        self.assertEqual(len(res), 1)

    def test_duplicate_team_name(self):
        uid = self.make_user()
        self.make_team(uid, "alpha")
        with self.assertRaises(Conflict):
            self.make_team(uid, "alpha")

    def test_unknown_admin(self):
        with self.assertRaises(NotFound):
            self.make_team("nope")

    def test_max_50_users(self):
        admin = self.make_user("admin")
        tid = self.make_team(admin)

        # admin + 49 more = 50 (allowed)
        ids = []
        for i in range(49):
            ids.append(self.make_user("user" + str(i)))
        self.t.add_users_to_team(json.dumps({"id": tid, "users": ids}))

        # one more should fail
        extra = self.make_user("extra")
        with self.assertRaises(InvalidInput):
            self.t.add_users_to_team(json.dumps({"id": tid, "users": [extra]}))

    def test_cannot_remove_admin(self):
        admin = self.make_user()
        tid = self.make_team(admin)
        with self.assertRaises(InvalidInput):
            self.t.remove_users_from_team(json.dumps({"id": tid, "users": [admin]}))

    def test_remove_user(self):
        admin = self.make_user("admin")
        other = self.make_user("other")
        tid = self.make_team(admin)
        self.t.add_users_to_team(json.dumps({"id": tid, "users": [other]}))
        self.t.remove_users_from_team(json.dumps({"id": tid, "users": [other]}))
        res = json.loads(self.t.list_team_users(json.dumps({"id": tid})))
        self.assertEqual(len(res), 1)

    def test_get_user_teams(self):
        uid = self.make_user()
        self.make_team(uid, "alpha")
        res = json.loads(self.u.get_user_teams(json.dumps({"id": uid})))
        self.assertEqual(res[0]["name"], "alpha")


class BoardTests(BaseTest):

    def setUp(self):
        BaseTest.setUp(self)
        self.uid = self.make_user()
        self.tid = self.make_team(self.uid)
        self.bid = self.make_board(self.tid)

    def test_board_name_unique_per_team(self):
        with self.assertRaises(Conflict):
            self.make_board(self.tid, "sprint 1")

        # same name in a DIFFERENT team is fine
        other_team = self.make_team(self.uid, "beta")
        self.make_board(other_team, "sprint 1")

    def test_task_title_unique_per_board(self):
        self.make_task(self.bid, self.uid, "task 1")
        with self.assertRaises(Conflict):
            self.make_task(self.bid, self.uid, "task 1")

    def test_task_user_must_be_in_team(self):
        outsider = self.make_user("outsider")
        with self.assertRaises(InvalidInput):
            self.make_task(self.bid, outsider)

    def test_bad_status(self):
        task = self.make_task(self.bid, self.uid)
        with self.assertRaises(InvalidInput):
            self.set_status(task, "DONE")

    def test_cannot_close_with_open_tasks(self):
        self.make_task(self.bid, self.uid)
        with self.assertRaises(InvalidInput):
            self.b.close_board(json.dumps({"id": self.bid}))

    def test_close_board(self):
        task = self.make_task(self.bid, self.uid)
        self.set_status(task, "COMPLETE")
        self.b.close_board(json.dumps({"id": self.bid}))

        # closed boards disappear from the open list
        res = json.loads(self.b.list_boards(json.dumps({"id": self.tid})))
        self.assertEqual(res, [])

    def test_closed_board_is_locked(self):
        task = self.make_task(self.bid, self.uid)
        self.set_status(task, "COMPLETE")
        self.b.close_board(json.dumps({"id": self.bid}))

        with self.assertRaises(InvalidInput):
            self.make_task(self.bid, self.uid, "task 2")  # no new tasks
        with self.assertRaises(InvalidInput):
            self.set_status(task, "OPEN")                 # no status change

    def test_list_boards_only_open(self):
        res = json.loads(self.b.list_boards(json.dumps({"id": self.tid})))
        self.assertEqual(len(res), 1)

    def test_export_creates_file(self):
        self.make_task(self.bid, self.uid)
        res = json.loads(self.b.export_board(json.dumps({"id": self.bid})))
        path = os.path.join(boards.OUT_DIR, res["out_file"])
        self.assertTrue(os.path.exists(path))


class PersistenceTests(BaseTest):

    def test_data_survives_restart(self):
        self.make_user("shiin")

        # pretend the program restarted: forget memory, build new objects
        storage._stores.clear()
        new_u = UserImpl()

        res = json.loads(new_u.list_users())
        self.assertEqual(res[0]["name"], "shiin")