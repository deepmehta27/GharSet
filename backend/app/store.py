"""Where tasks live. In memory for now, which is fine for one server running the demo.

It hands out copies, so a step that gets refused halfway leaves the saved task untouched.
Reading, changing and saving happen without an `await` in between, so two requests can't
overlap. Real calls will need a database that gives the same promise.
"""

from collections import OrderedDict
from functools import lru_cache

from app.task import Task

MAX_TASKS = 1000


class TaskNotFound(Exception):
    pass


class TaskStore:
    def __init__(self) -> None:
        self._tasks: OrderedDict[str, Task] = OrderedDict()

    def get(self, task_id: str) -> Task:
        if task_id not in self._tasks:
            raise TaskNotFound
        return self._tasks[task_id].model_copy(deep=True)

    def save(self, task: Task) -> Task:
        self._tasks[task.id] = task.model_copy(deep=True)
        self._tasks.move_to_end(task.id)
        while len(self._tasks) > MAX_TASKS:
            self._tasks.popitem(last=False)
        return task


@lru_cache
def get_store() -> TaskStore:
    return TaskStore()
