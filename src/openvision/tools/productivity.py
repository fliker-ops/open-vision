"""Personal productivity: tasks, notes, lists, habits, journal, timers. Stored locally."""

from __future__ import annotations

import datetime as dt
import json
import time
from typing import TYPE_CHECKING, Any

from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext


def _load(ctx: ToolContext, name: str) -> Any:
    raw = next((f.value for f in ctx.memory.search_facts(limit=10_000)
                if f.key == f"__{name}"), None)
    return json.loads(raw) if raw else ({} if name in {"lists", "habits"} else [])


def _save(ctx: ToolContext, name: str, value: Any) -> None:
    ctx.memory.remember(f"__{name}", json.dumps(value, ensure_ascii=False), ["internal"])


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def task_add(ctx: ToolContext, title: str, due: str = "", priority: int = 2) -> str:
        """Add a task to the to-do list.

        Args:
            title: What to do.
            due: Optional due date YYYY-MM-DD.
            priority: 1 high, 2 normal, 3 low.
        """
        tasks = _load(ctx, "tasks")
        new_id = max([t["id"] for t in tasks], default=0) + 1
        tasks.append({"id": new_id, "title": title, "due": due, "priority": priority,
                      "done": False, "created": time.time()})
        _save(ctx, "tasks", tasks)
        return f"Task #{new_id} added."

    @reg.tool()
    def task_list(ctx: ToolContext, include_done: bool = False) -> str:
        """Show the to-do list, highest priority and earliest due first.

        Args:
            include_done: Also show completed tasks.
        """
        tasks = [t for t in _load(ctx, "tasks") if include_done or not t["done"]]
        tasks.sort(key=lambda t: (t["done"], t["priority"], t["due"] or "9999"))
        icons = {1: "🔴", 2: "🟡", 3: "🟢"}
        return "\n".join(
            f"{'✅' if t['done'] else icons.get(t['priority'], '•')} #{t['id']} {t['title']}"
            + (f" (due {t['due']})" if t["due"] else "") for t in tasks) or "No pending tasks."

    @reg.tool()
    def task_done(ctx: ToolContext, task_id: int) -> str:
        """Mark a task as completed.

        Args:
            task_id: Task number.
        """
        tasks = _load(ctx, "tasks")
        for t in tasks:
            if t["id"] == task_id:
                t["done"] = True
                _save(ctx, "tasks", tasks)
                return f"✅ #{task_id} {t['title']}"
        raise ToolError(f"No task #{task_id}")

    @reg.tool()
    def task_remove(ctx: ToolContext, task_id: int) -> str:
        """Delete a task.

        Args:
            task_id: Task number.
        """
        tasks = _load(ctx, "tasks")
        kept = [t for t in tasks if t["id"] != task_id]
        if len(kept) == len(tasks):
            raise ToolError(f"No task #{task_id}")
        _save(ctx, "tasks", kept)
        return f"Removed #{task_id}"

    @reg.tool()
    def note_save(ctx: ToolContext, title: str, body: str, tags: list[str] | None = None) -> str:
        """Save a note.

        Args:
            title: Note title.
            body: Note text.
            tags: Optional tags.
        """
        notes = _load(ctx, "notes")
        notes.append({"title": title, "body": body, "tags": tags or [],
                      "ts": dt.datetime.now().isoformat(timespec="minutes")})
        _save(ctx, "notes", notes)
        return f"Note '{title}' saved ({len(notes)} notes)."

    @reg.tool()
    def note_search(ctx: ToolContext, query: str = "") -> str:
        """Search notes by words in the title, body or tags (empty = latest notes).

        Args:
            query: Words to find.
        """
        notes = _load(ctx, "notes")
        q = query.lower()
        hits = [n for n in reversed(notes)
                if not q or q in f"{n['title']} {n['body']} {' '.join(n['tags'])}".lower()]
        return "\n\n".join(f"📝 {n['title']} ({n['ts']})\n{n['body'][:400]}"
                           for n in hits[:10]) or "No notes found."

    @reg.tool()
    def list_add(ctx: ToolContext, list_name: str, items: list[str]) -> str:
        """Add items to a named list (shopping, movies, ideas...).

        Args:
            list_name: e.g. "compras".
            items: Items to add.
        """
        lists = _load(ctx, "lists")
        current = lists.setdefault(list_name.lower(), [])
        current.extend(i for i in items if i not in current)
        _save(ctx, "lists", lists)
        return f"{list_name}: {len(current)} items"

    @reg.tool()
    def list_show(ctx: ToolContext, list_name: str = "") -> str:
        """Show a named list, or all list names.

        Args:
            list_name: List to show (empty = all lists).
        """
        lists = _load(ctx, "lists")
        if not list_name:
            return "\n".join(f"{k} ({len(v)})" for k, v in lists.items()) or "No lists."
        items = lists.get(list_name.lower(), [])
        return "\n".join(f"• {i}" for i in items) or f"'{list_name}' is empty."

    @reg.tool()
    def list_remove(ctx: ToolContext, list_name: str, item: str) -> str:
        """Remove an item from a named list.

        Args:
            list_name: The list.
            item: Item to remove.
        """
        lists = _load(ctx, "lists")
        items = lists.get(list_name.lower(), [])
        if item not in items:
            raise ToolError(f"'{item}' is not in {list_name}")
        items.remove(item)
        _save(ctx, "lists", lists)
        return f"Removed '{item}'."

    @reg.tool()
    def habit_log(ctx: ToolContext, habit: str) -> str:
        """Mark a habit as done today and show the streak.

        Args:
            habit: e.g. "exercise", "read".
        """
        habits = _load(ctx, "habits")
        days = set(habits.get(habit.lower(), []))
        days.add(dt.date.today().isoformat())
        habits[habit.lower()] = sorted(days)
        _save(ctx, "habits", habits)
        return f"{habit}: streak {_streak(days)} days 🔥"

    @reg.tool()
    def habit_report(ctx: ToolContext) -> str:
        """Current streak and total days for every habit."""
        habits = _load(ctx, "habits")
        return "\n".join(f"{h}: streak {_streak(set(d))}, total {len(d)}"
                         for h, d in habits.items()) or "No habits yet."

    @reg.tool()
    def journal_entry(ctx: ToolContext, text: str, mood: int = 0) -> str:
        """Write a private journal entry.

        Args:
            text: The entry.
            mood: Optional mood 1-5.
        """
        journal = _load(ctx, "journal")
        journal.append({"ts": dt.datetime.now().isoformat(timespec="minutes"), "text": text,
                        "mood": mood})
        _save(ctx, "journal", journal)
        return f"Entry saved ({len(journal)} total)."

    @reg.tool()
    def start_timer(ctx: ToolContext, minutes: float, label: str = "Timer") -> str:
        """Start a countdown timer that alerts when it ends.

        Args:
            minutes: Duration.
            label: What the timer is for.
        """
        if ctx.scheduler is None:
            raise ToolError("Timers need the assistant to be running.")
        ctx.scheduler.at(time.time() + minutes * 60,
                         lambda: ctx.emit("reminder", message=f"⏱ {label} finished"), label)
        return f"⏱ {label}: {minutes:g} min started."

    @reg.tool()
    def pomodoro(ctx: ToolContext, cycles: int = 4, work_minutes: int = 25,
                 break_minutes: int = 5) -> str:
        """Schedule a Pomodoro session (focus blocks with short breaks).

        Args:
            cycles: Number of focus blocks.
            work_minutes: Focus length.
            break_minutes: Break length.
        """
        if ctx.scheduler is None:
            raise ToolError("Pomodoro needs the assistant to be running.")
        t = time.time()
        for i in range(1, cycles + 1):
            t += work_minutes * 60
            ctx.scheduler.at(t, lambda i=i: ctx.emit(
                "reminder", message=f"🍅 Focus block {i} done — take a break"), f"pomodoro {i}")
            t += break_minutes * 60
            if i < cycles:
                ctx.scheduler.at(t, lambda i=i: ctx.emit(
                    "reminder", message=f"🍅 Break over — block {i + 1}"), f"break {i}")
        end = dt.datetime.fromtimestamp(t).strftime("%H:%M")
        return f"🍅 {cycles} × {work_minutes} min scheduled, ends ~{end}."


def _streak(days: set[str]) -> int:
    streak, day = 0, dt.date.today()
    while day.isoformat() in days:
        streak += 1
        day -= dt.timedelta(days=1)
    return streak
