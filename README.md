# Team Project Planner

A Python/Django implementation of the user, team and board APIs defined in
`user_base.py`, `team_base.py` and `project_board_base.py`.
Every method takes a JSON string and returns a JSON string.

## Structure

```
planner/
  errors.py    # InvalidInput, NotFound, Conflict
  storage.py   # reads/writes JSON files in db/
  utils.py     # shared helpers: parse, validate, find, ids, time
  users.py     # UserImpl
  teams.py     # TeamImpl
  boards.py    # BoardImpl (boards, tasks, export)
  tests.py     # 24 tests
```

## How to run

```
pip install -r requirements.txt
python manage.py test
```

Example:

```python
from planner.users import UserImpl
UserImpl().create_user('{"name": "shiin", "display_name": "Shiin"}')
```

## Design choices

- **Storage:** one JSON file per collection in `db/` (users, teams, boards,
  tasks). Simple, readable, and needs no database.
- **In-memory copy:** each file is loaded once and kept in memory, so reads
  are fast. Every change is saved straight away.
- **Safe saving:** data is written to a temp file and then swapped in, so a
  crash cannot leave a half-written file.
- **Shared storage layer:** all three classes use the same `Store`, so there is
  one copy of the data and no repeated code.
- **Ids:** random UUIDs, so there is no counter to maintain.
- **Errors:** three clear error types. Input is fully checked before anything
  is changed, so a failed request never leaves partial data.
- **Boards keep their task ids:** closing or exporting a board only looks at
  that board's tasks.
- **Django:** used as the project and test framework. Persistence is file
  based as required, so Django's database is not used.

## Assumptions

- The team admin is automatically a team member and cannot be removed; a new
  admin is added to the team.
- Removing a user who is not in the team is ignored, not an error.
- `add_task` needs a `board_id` (missing from the docstring), and the task's
  user must be a member of the board's team.
- Display name max length is 64 (the docstrings say both 64 and 128).
- `describe_user` returns `display_name` instead of `description`.
- List APIs also return `id` so records can be used in later calls.
- `creation_time` is used if sent, otherwise the current time.
- A board with no tasks can be closed. A closed board cannot get new tasks
  or task status changes.
- `list_boards` returns only OPEN boards, as the method comment says.
- Exported boards are saved as `out/board_<board_id>.txt`.
- The app is single-process, so there is no file locking.
