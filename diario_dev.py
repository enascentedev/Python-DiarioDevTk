import json
import os
import sys
import uuid
import datetime
import shutil
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox


APP_NAME = "DiarioDevTk"
PRIORITIES = ["Alta", "Media", "Baixa"]
PRIORITY_RANK = {"Alta": 0, "Media": 1, "Baixa": 2}
AUTOSAVE_MS = 15000


def get_base_dir():
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, APP_NAME)


def ensure_dirs():
    base = get_base_dir()
    data_dir = os.path.join(base, "data")
    exports_dir = os.path.join(base, "exports")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(exports_dir, exist_ok=True)
    return base, data_dir, exports_dir


def day_file_path(date_str):
    _, data_dir, _ = ensure_dirs()
    return os.path.join(data_dir, f"{date_str}.json")


def export_file_path(date_str):
    _, _, exports_dir = ensure_dirs()
    return os.path.join(exports_dir, f"{date_str}.md")


def parse_date(date_str):
    try:
        return datetime.date.fromisoformat(date_str)
    except ValueError:
        return None


def empty_state(date_str):
    return {"date": date_str, "tasks": [], "plan": "", "notes": ""}


def load_day(date_str, root):
    path = day_file_path(date_str)
    if not os.path.exists(path):
        return empty_state(date_str)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("invalid json root")
        tasks = data.get("tasks", [])
        if not isinstance(tasks, list):
            tasks = []
        normalized_tasks = []
        for task in tasks:
            if not isinstance(task, dict):
                continue
            task_id = task.get("id") or uuid.uuid4().hex
            priority = task.get("prioridade", "Media")
            if priority not in PRIORITIES:
                priority = "Media"
            normalized_tasks.append(
                {
                    "id": task_id,
                    "titulo": task.get("titulo", ""),
                    "prioridade": priority,
                    "concluida": bool(task.get("concluida", False)),
                }
            )
        return {
            "date": date_str,
            "tasks": normalized_tasks,
            "plan": data.get("plan", ""),
            "notes": data.get("notes", ""),
        }
    except Exception:
        # Backup corrupted file and start a fresh one
        bak_path = path + ".bak"
        try:
            shutil.move(path, bak_path)
        except Exception:
            pass
        messagebox.showwarning(
            "Aviso",
            "O arquivo JSON estava corrompido e foi movido para .bak. "
            "Um novo arquivo vazio sera criado.",
            parent=root,
        )
        return empty_state(date_str)


def save_day(state):
    date_str = state["date"]
    path = day_file_path(date_str)
    payload = {
        "date": date_str,
        "tasks": state["tasks"],
        "plan": state["plan"],
        "notes": state["notes"],
    }
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception as exc:
        messagebox.showerror("Erro", f"Nao foi possivel salvar: {exc}")


def export_markdown(state):
    date_str = state["date"]
    path = export_file_path(date_str)
    lines = [f"# DiarioDevTk - {date_str}", "", "## Tarefas", ""]
    tasks_sorted = sort_tasks_for_view(state["tasks"])
    if tasks_sorted:
        for task in tasks_sorted:
            box = "x" if task.get("concluida") else " "
            titulo = task.get("titulo", "")
            prioridade = task.get("prioridade", "")
            lines.append(f"- [{box}] {titulo} ({prioridade})")
    lines += ["", "## Plano do dia", ""]
    plan = state.get("plan", "")
    if plan:
        lines.append(plan)
    lines += ["", "## Notas / Aprendizados", ""]
    notes = state.get("notes", "")
    if notes:
        lines.append(notes)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines).rstrip() + "\n")
        return path
    except Exception as exc:
        messagebox.showerror("Erro", f"Nao foi possivel exportar: {exc}")
        return None


def open_folder(path):
    if sys.platform.startswith("win"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.run(["open", path], check=False)
    else:
        subprocess.run(["xdg-open", path], check=False)


def sort_tasks_for_view(tasks):
    def key_fn(task):
        concl = task.get("concluida", False)
        prio = task.get("prioridade", "Baixa")
        return (concl, PRIORITY_RANK.get(prio, 9))

    return sorted(tasks, key=key_fn)


class TaskDialog(tk.Toplevel):
    def __init__(self, parent, title="Tarefa", initial_title="", initial_priority="Media"):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.result = None

        self.var_title = tk.StringVar(value=initial_title)
        self.var_priority = tk.StringVar(value=initial_priority)

        ttk.Label(self, text="Titulo:").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        entry = ttk.Entry(self, textvariable=self.var_title, width=40)
        entry.grid(row=0, column=1, padx=8, pady=8)

        ttk.Label(self, text="Prioridade:").grid(row=1, column=0, padx=8, pady=8, sticky="w")
        combo = ttk.Combobox(
            self, textvariable=self.var_priority, values=PRIORITIES, state="readonly", width=15
        )
        combo.grid(row=1, column=1, padx=8, pady=8, sticky="w")

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=8)
        ttk.Button(btn_frame, text="OK", command=self.on_ok).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Cancelar", command=self.on_cancel).grid(row=0, column=1, padx=6)

        self.bind("<Return>", lambda _e: self.on_ok())
        self.bind("<Escape>", lambda _e: self.on_cancel())
        self.transient(parent)
        self.grab_set()
        entry.focus_set()
        self.wait_window(self)

    def on_ok(self):
        title = self.var_title.get().strip()
        if not title:
            messagebox.showwarning("Aviso", "O titulo nao pode ficar vazio.", parent=self)
            return
        self.result = (title, self.var_priority.get())
        self.destroy()

    def on_cancel(self):
        self.result = None
        self.destroy()


class DiarioDevApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("960x600")
        self.state = empty_state(datetime.date.today().isoformat())

        self.date_var = tk.StringVar(value=self.state["date"])

        self.build_ui()
        self.load_date(self.state["date"], initial=True)
        self.root.after(AUTOSAVE_MS, self.autosave)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def build_ui(self):
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text="Data (YYYY-MM-DD):").pack(side="left")
        self.date_entry = ttk.Entry(top, textvariable=self.date_var, width=12)
        self.date_entry.pack(side="left", padx=6)
        self.date_entry.bind("<FocusOut>", self.on_date_entry)
        self.date_entry.bind("<Return>", self.on_date_entry)

        ttk.Button(top, text="Hoje", command=self.go_today).pack(side="left", padx=4)
        ttk.Button(top, text="<", command=lambda: self.shift_date(-1)).pack(
            side="left", padx=2
        )
        ttk.Button(top, text=">", command=lambda: self.shift_date(1)).pack(side="left", padx=2)

        main = ttk.Frame(self.root, padding=8)
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        right = ttk.Frame(main)
        right.pack(side="left", fill="both", expand=True)

        self.tree = ttk.Treeview(left, columns=("status", "titulo", "prioridade"), show="headings")
        self.tree.heading("status", text="Status")
        self.tree.heading("titulo", text="Titulo")
        self.tree.heading("prioridade", text="Prioridade")
        self.tree.column("status", width=60, anchor="center")
        self.tree.column("titulo", width=240)
        self.tree.column("prioridade", width=100, anchor="center")
        self.tree.pack(fill="both", expand=True)

        task_btns = ttk.Frame(left, padding=(0, 8, 0, 0))
        task_btns.pack(fill="x")
        ttk.Button(task_btns, text="Adicionar", command=self.add_task).pack(
            side="left", padx=4
        )
        ttk.Button(task_btns, text="Editar", command=self.edit_task).pack(side="left", padx=4)
        ttk.Button(task_btns, text="Remover", command=self.remove_task).pack(
            side="left", padx=4
        )
        ttk.Button(task_btns, text="Concluir/Reabrir", command=self.toggle_task).pack(
            side="left", padx=4
        )

        plan_frame = ttk.LabelFrame(right, text="Plano do dia", padding=8)
        plan_frame.pack(fill="both", expand=True)
        self.plan_text = tk.Text(plan_frame, height=8, wrap="word")
        self.plan_text.pack(fill="both", expand=True)
        ttk.Button(plan_frame, text="Gerar plano do dia", command=self.generate_plan).pack(
            pady=6
        )

        notes_frame = ttk.LabelFrame(right, text="Notas / Aprendizados", padding=8)
        notes_frame.pack(fill="both", expand=True, pady=(8, 0))
        self.notes_text = tk.Text(notes_frame, height=8, wrap="word")
        self.notes_text.pack(fill="both", expand=True)

        bottom = ttk.Frame(self.root, padding=8)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Exportar Markdown", command=self.export_md).pack(
            side="left", padx=4
        )
        ttk.Button(bottom, text="Abrir pasta data", command=self.open_data_folder).pack(
            side="left", padx=4
        )
        ttk.Button(bottom, text="Abrir pasta exports", command=self.open_exports_folder).pack(
            side="left", padx=4
        )

    def get_selected_task_id(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Aviso", "Nenhuma tarefa selecionada.")
            return None
        return selection[0]

    def refresh_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for task in sort_tasks_for_view(self.state["tasks"]):
            status = "✓" if task.get("concluida") else ""
            titulo = task.get("titulo", "")
            prioridade = task.get("prioridade", "")
            self.tree.insert(
                "",
                "end",
                iid=task.get("id"),
                values=(status, titulo, prioridade),
            )

    def sync_state_from_ui(self):
        self.state["plan"] = self.plan_text.get("1.0", "end-1c")
        self.state["notes"] = self.notes_text.get("1.0", "end-1c")

    def load_state_into_ui(self):
        self.refresh_tree()
        self.plan_text.delete("1.0", "end")
        self.plan_text.insert("1.0", self.state.get("plan", ""))
        self.notes_text.delete("1.0", "end")
        self.notes_text.insert("1.0", self.state.get("notes", ""))

    def load_date(self, date_str, initial=False):
        if not initial:
            self.save_current()
        self.state = load_day(date_str, self.root)
        self.date_var.set(date_str)
        self.load_state_into_ui()

    def save_current(self):
        self.sync_state_from_ui()
        save_day(self.state)

    def autosave(self):
        # Periodic auto-save to reduce data loss
        self.save_current()
        self.root.after(AUTOSAVE_MS, self.autosave)

    def on_close(self):
        self.save_current()
        self.root.destroy()

    def on_date_entry(self, _event):
        date_str = self.date_var.get().strip()
        if not parse_date(date_str):
            messagebox.showwarning("Aviso", "Data invalida. Use YYYY-MM-DD.")
            self.date_var.set(self.state["date"])
            return
        if date_str != self.state["date"]:
            self.load_date(date_str)

    def go_today(self):
        today = datetime.date.today().isoformat()
        if today != self.state["date"]:
            self.load_date(today)

    def shift_date(self, delta_days):
        current = parse_date(self.state["date"])
        if not current:
            return
        new_date = current + datetime.timedelta(days=delta_days)
        self.load_date(new_date.isoformat())

    def add_task(self):
        dialog = TaskDialog(self.root, title="Adicionar tarefa")
        if not dialog.result:
            return
        title, priority = dialog.result
        task = {
            "id": uuid.uuid4().hex,
            "titulo": title,
            "prioridade": priority,
            "concluida": False,
        }
        self.state["tasks"].append(task)
        self.refresh_tree()

    def edit_task(self):
        task_id = self.get_selected_task_id()
        if not task_id:
            return
        task = next((t for t in self.state["tasks"] if t.get("id") == task_id), None)
        if not task:
            return
        dialog = TaskDialog(
            self.root,
            title="Editar tarefa",
            initial_title=task.get("titulo", ""),
            initial_priority=task.get("prioridade", "Media"),
        )
        if not dialog.result:
            return
        title, priority = dialog.result
        task["titulo"] = title
        task["prioridade"] = priority
        self.refresh_tree()

    def remove_task(self):
        task_id = self.get_selected_task_id()
        if not task_id:
            return
        if not messagebox.askyesno("Confirmar", "Remover a tarefa selecionada?"):
            return
        self.state["tasks"] = [t for t in self.state["tasks"] if t.get("id") != task_id]
        self.refresh_tree()

    def toggle_task(self):
        task_id = self.get_selected_task_id()
        if not task_id:
            return
        task = next((t for t in self.state["tasks"] if t.get("id") == task_id), None)
        if not task:
            return
        task["concluida"] = not task.get("concluida", False)
        self.refresh_tree()

    def generate_plan(self):
        current_text = self.plan_text.get("1.0", "end-1c").strip()
        if current_text:
            if not messagebox.askyesno(
                "Sobrescrever",
                "O plano ja possui texto. Deseja sobrescrever?",
            ):
                return
        pending = [t for t in self.state["tasks"] if not t.get("concluida")]
        pending_sorted = sort_tasks_for_view(pending)
        lines = []
        for task in pending_sorted:
            titulo = task.get("titulo", "")
            prioridade = task.get("prioridade", "")
            lines.append(f"- {titulo} ({prioridade})")
        self.plan_text.delete("1.0", "end")
        self.plan_text.insert("1.0", "\n".join(lines))

    def export_md(self):
        self.sync_state_from_ui()
        path = export_markdown(self.state)
        if path:
            messagebox.showinfo("Exportado", f"Arquivo gerado em:\n{path}")

    def open_data_folder(self):
        _, data_dir, _ = ensure_dirs()
        open_folder(data_dir)

    def open_exports_folder(self):
        _, _, exports_dir = ensure_dirs()
        open_folder(exports_dir)


def main():
    ensure_dirs()
    root = tk.Tk()
    ttk.Style().theme_use("clam")
    DiarioDevApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
