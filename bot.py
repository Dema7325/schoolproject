import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

DATA_FILE = Path("todo_data.json")


@dataclass
class Task:
    id: int
    text: str
    done: bool = False


class TodoStore:
    def __init__(self, path: Path):
        self.path = path
        self._data: Dict[str, List[Task]] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        for chat_id, tasks in raw.items():
            self._data[chat_id] = [Task(**task) for task in tasks]

    def _save(self) -> None:
        serializable = {
            chat_id: [asdict(task) for task in tasks]
            for chat_id, tasks in self._data.items()
        }
        with self.path.open("w", encoding="utf-8") as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2)

    def list_tasks(self, chat_id: int) -> List[Task]:
        return self._data.get(str(chat_id), [])

    def add_task(self, chat_id: int, text: str) -> Task:
        key = str(chat_id)
        tasks = self._data.setdefault(key, [])
        next_id = max((task.id for task in tasks), default=0) + 1
        task = Task(id=next_id, text=text)
        tasks.append(task)
        self._save()
        return task

    def mark_done(self, chat_id: int, task_id: int) -> bool:
        for task in self._data.get(str(chat_id), []):
            if task.id == task_id:
                task.done = True
                self._save()
                return True
        return False

    def delete_task(self, chat_id: int, task_id: int) -> bool:
        key = str(chat_id)
        tasks = self._data.get(key, [])
        new_tasks = [task for task in tasks if task.id != task_id]
        if len(new_tasks) == len(tasks):
            return False
        self._data[key] = new_tasks
        self._save()
        return True

    def clear(self, chat_id: int) -> None:
        self._data[str(chat_id)] = []
        self._save()


store = TodoStore(DATA_FILE)


HELP_TEXT = (
    "Команды:\n"
    "/add <текст> — добавить задачу\n"
    "/list — показать задачи\n"
    "/done <id> — отметить выполненной\n"
    "/delete <id> — удалить задачу\n"
    "/clear — очистить список"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Привет! Я To-Do бот. Помогу вести список задач.\n\n" + HELP_TEXT
    )


async def add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Использование: /add <текст задачи>")
        return
    text = " ".join(context.args).strip()
    task = store.add_task(update.effective_chat.id, text)
    await update.message.reply_text(f"✅ Добавлено: [{task.id}] {task.text}")


async def list_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tasks = store.list_tasks(update.effective_chat.id)
    if not tasks:
        await update.message.reply_text("Список задач пуст.")
        return

    lines = ["Ваши задачи:"]
    for task in tasks:
        mark = "✅" if task.done else "⬜"
        lines.append(f"{mark} [{task.id}] {task.text}")
    await update.message.reply_text("\n".join(lines))


async def done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Использование: /done <id>")
        return

    task_id = int(context.args[0])
    if store.mark_done(update.effective_chat.id, task_id):
        await update.message.reply_text(f"✅ Задача [{task_id}] отмечена выполненной")
    else:
        await update.message.reply_text("❌ Задача с таким id не найдена")


async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Использование: /delete <id>")
        return

    task_id = int(context.args[0])
    if store.delete_task(update.effective_chat.id, task_id):
        await update.message.reply_text(f"🗑 Задача [{task_id}] удалена")
    else:
        await update.message.reply_text("❌ Задача с таким id не найдена")


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store.clear(update.effective_chat.id)
    await update.message.reply_text("🧹 Все задачи удалены")


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Не задан TELEGRAM_BOT_TOKEN")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add))
    app.add_handler(CommandHandler("list", list_tasks))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("delete", delete))
    app.add_handler(CommandHandler("clear", clear))

    app.run_polling()


if __name__ == "__main__":
    main()
