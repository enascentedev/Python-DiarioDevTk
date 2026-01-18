import csv
import json
import logging
import os
import sys
import threading
import urllib.request
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from tkinter import Tk, StringVar, IntVar, ttk, messagebox, filedialog

import pyodbc

APP_VERSION = "1.0.0"

DEFAULT_CONFIG = {
    "connection": {
        "server": "localhost",
        "database": "LoanOps",
        "driver": "ODBC Driver 17 for SQL Server",
        "encrypt": False,
        "trust_server_certificate": True,
        "use_integrated_security": False,
        "connect_timeout_seconds": 5,
    },
    "update_check": {"version_url_or_path": ""},
    "app": {"page_size": 100, "query_timeout_seconds": 15},
}


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_appdata_dir():
    base = os.getenv("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "LoanStoreQueryApp")


def load_config():
    config = json.loads(json.dumps(DEFAULT_CONFIG))
    app_dir = get_app_dir()
    appdata_dir = get_appdata_dir()
    candidates = [
        os.path.join(app_dir, "config.json"),
        os.path.join(appdata_dir, "config.json"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                config = deep_merge(config, loaded)
                return config, path
            except Exception:
                break
    return config, None


def deep_merge(base, override):
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key] = deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def setup_logging():
    log_dir = os.path.join(get_appdata_dir(), "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "app.log")
    handler = RotatingFileHandler(log_path, maxBytes=1024 * 1024, backupCount=3)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s - %(message)s")
    handler.setFormatter(formatter)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    return log_path


def parse_version(text):
    parts = []
    for part in text.strip().split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return tuple(parts)


class LoanStoreQueryApp:
    def __init__(self, root):
        self.root = root
        self.root.title("LoanStoreQueryApp")
        self.root.geometry("1100x700")
        self.config, self.config_path = load_config()
        self.conn = None
        self.current_role = None
        self.current_store = None
        self.current_columns = []
        self.current_rows = []
        self.current_query = None
        self.current_page = IntVar(value=1)
        self.page_size = IntVar(value=self.config["app"]["page_size"])
        self.query_timeout = self.config["app"]["query_timeout_seconds"]

        self._build_ui()
        self._start_update_check()

    def _build_ui(self):
        header = ttk.Frame(self.root)
        header.pack(fill="x", padx=10, pady=8)

        title = ttk.Label(
            header, text="LoanStoreQueryApp", font=("Segoe UI", 14, "bold")
        )
        title.pack(side="left")

        self.version_label = ttk.Label(header, text=f"Versao {APP_VERSION}")
        self.version_label.pack(side="left", padx=12)

        self.update_label = ttk.Label(header, text="")
        self.update_label.pack(side="left", padx=12)

        self.login_frame = ttk.Labelframe(self.root, text="Login")
        self.login_frame.pack(fill="x", padx=10, pady=6)

        self.server_var = StringVar(value=self.config["connection"]["server"])
        self.db_var = StringVar(value=self.config["connection"]["database"])
        self.user_var = StringVar()
        self.pass_var = StringVar()
        self.integrated_var = IntVar(
            value=1 if self.config["connection"].get("use_integrated_security") else 0
        )

        ttk.Label(self.login_frame, text="Servidor").grid(
            row=0, column=0, sticky="w", padx=6, pady=4
        )
        ttk.Entry(self.login_frame, textvariable=self.server_var, width=32).grid(
            row=0, column=1, sticky="w", padx=6, pady=4
        )
        ttk.Label(self.login_frame, text="Banco").grid(
            row=0, column=2, sticky="w", padx=6, pady=4
        )
        ttk.Entry(self.login_frame, textvariable=self.db_var, width=20).grid(
            row=0, column=3, sticky="w", padx=6, pady=4
        )

        ttk.Label(self.login_frame, text="Usuario").grid(
            row=1, column=0, sticky="w", padx=6, pady=4
        )
        ttk.Entry(self.login_frame, textvariable=self.user_var, width=24).grid(
            row=1, column=1, sticky="w", padx=6, pady=4
        )
        ttk.Label(self.login_frame, text="Senha").grid(
            row=1, column=2, sticky="w", padx=6, pady=4
        )
        ttk.Entry(
            self.login_frame, textvariable=self.pass_var, show="*", width=20
        ).grid(row=1, column=3, sticky="w", padx=6, pady=4)

        ttk.Checkbutton(
            self.login_frame,
            text="Usar Windows Integrated Security",
            variable=self.integrated_var,
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=6, pady=4)

        ttk.Button(self.login_frame, text="Conectar", command=self.connect).grid(
            row=2, column=3, sticky="e", padx=6, pady=4
        )

        self.query_frame = ttk.Labelframe(self.root, text="Consultas")
        self.query_frame.pack(fill="x", padx=10, pady=6)

        ttk.Label(self.query_frame, text="Consulta").grid(
            row=0, column=0, sticky="w", padx=6, pady=4
        )
        self.query_var = StringVar()
        self.query_combo = ttk.Combobox(
            self.query_frame, textvariable=self.query_var, state="readonly", width=46
        )
        self.query_combo.grid(row=0, column=1, sticky="w", padx=6, pady=4)
        self.query_combo.bind("<<ComboboxSelected>>", lambda _evt: self.render_params())

        ttk.Label(self.query_frame, text="Pagina").grid(
            row=0, column=2, sticky="w", padx=6, pady=4
        )
        ttk.Entry(self.query_frame, textvariable=self.current_page, width=6).grid(
            row=0, column=3, sticky="w", padx=6, pady=4
        )
        ttk.Label(self.query_frame, text="Tamanho").grid(
            row=0, column=4, sticky="w", padx=6, pady=4
        )
        ttk.Entry(self.query_frame, textvariable=self.page_size, width=6).grid(
            row=0, column=5, sticky="w", padx=6, pady=4
        )

        self.param_frame = ttk.Frame(self.query_frame)
        self.param_frame.grid(row=1, column=0, columnspan=6, sticky="w", padx=6, pady=4)

        action_frame = ttk.Frame(self.root)
        action_frame.pack(fill="x", padx=10, pady=6)

        ttk.Button(action_frame, text="Executar", command=self.execute_query).pack(
            side="left", padx=4
        )
        ttk.Button(action_frame, text="Pagina anterior", command=self.prev_page).pack(
            side="left", padx=4
        )
        ttk.Button(action_frame, text="Proxima pagina", command=self.next_page).pack(
            side="left", padx=4
        )
        ttk.Button(action_frame, text="Exportar CSV", command=self.export_csv).pack(
            side="left", padx=4
        )
        ttk.Button(
            action_frame, text="Copiar selecionado", command=self.copy_selected
        ).pack(side="left", padx=4)

        self.status_var = StringVar(value="Desconectado")
        ttk.Label(action_frame, textvariable=self.status_var).pack(side="right", padx=6)

        self.tree = ttk.Treeview(self.root, columns=(), show="headings")
        self.tree.pack(fill="both", expand=True, padx=10, pady=8)

    def _start_update_check(self):
        def worker():
            path = self.config.get("update_check", {}).get("version_url_or_path")
            if not path:
                return
            try:
                if path.lower().startswith("http"):
                    with urllib.request.urlopen(path, timeout=5) as resp:
                        data = resp.read().decode("utf-8")
                else:
                    with open(path, "r", encoding="utf-8") as f:
                        data = f.read()
                version_info = json.loads(data)
                remote_version = version_info.get("version", "")
                if remote_version and parse_version(remote_version) > parse_version(
                    APP_VERSION
                ):
                    self.update_label.config(
                        text=f"Atualizacao disponivel: {remote_version}"
                    )
            except Exception:
                logging.info("Falha ao checar update", exc_info=True)

        threading.Thread(target=worker, daemon=True).start()

    def connect(self):
        self._disconnect()
        conn_str = self._build_connection_string()
        try:
            self.conn = pyodbc.connect(
                conn_str, timeout=self.config["connection"]["connect_timeout_seconds"]
            )
            self.conn.autocommit = True
            self.conn.timeout = self.query_timeout
            self._load_user_context()
            self.status_var.set(
                f"Conectado: Store {self.current_store} ({self.current_role})"
            )
            self._load_queries_for_role()
        except pyodbc.Error as exc:
            logging.error("Falha de conexao", exc_info=True)
            messagebox.showerror(
                "Erro de conexao", f"Nao foi possivel conectar.\nDetalhe: {exc}"
            )
            self.status_var.set("Falha de conexao")

    def _build_connection_string(self):
        conn = self.config["connection"]
        encrypt = "yes" if conn.get("encrypt") else "no"
        trust = "yes" if conn.get("trust_server_certificate") else "no"
        if self.integrated_var.get() == 1:
            return (
                f"DRIVER={{{conn['driver']}}};"
                f"SERVER={self.server_var.get()};"
                f"DATABASE={self.db_var.get()};"
                f"Trusted_Connection=yes;"
                f"Encrypt={encrypt};"
                f"TrustServerCertificate={trust};"
            )
        return (
            f"DRIVER={{{conn['driver']}}};"
            f"SERVER={self.server_var.get()};"
            f"DATABASE={self.db_var.get()};"
            f"UID={self.user_var.get()};"
            f"PWD={self.pass_var.get()};"
            f"Encrypt={encrypt};"
            f"TrustServerCertificate={trust};"
        )

    def _load_user_context(self):
        if not self.conn:
            return
        with self.conn.cursor() as cursor:
            cursor.execute("{CALL dbo.sp_WhoAmI}")
            row = cursor.fetchone()
            if not row:
                raise pyodbc.Error("Nao foi possivel identificar usuario")
            self.current_store = row.StoreId
            self.current_role = row.RoleName

    def _load_queries_for_role(self):
        queries = build_queries_for_role(self.current_role)
        self.queries_by_label = {q["label"]: q for q in queries}
        self.query_combo["values"] = [q["label"] for q in queries]
        if queries:
            self.query_combo.current(0)
            self.render_params()

    def render_params(self):
        for child in self.param_frame.winfo_children():
            child.destroy()
        selected = self.query_var.get()
        if not selected:
            return
        query = self.queries_by_label.get(selected)
        if not query:
            return
        self.current_query = query
        self.param_vars = {}
        row = 0
        for param in query["params"]:
            ttk.Label(self.param_frame, text=param["label"]).grid(
                row=row, column=0, sticky="w", padx=6, pady=2
            )
            var = StringVar(value=param.get("default", ""))
            if param["type"] == "date":
                field = ttk.Frame(self.param_frame)
                field.grid(row=row, column=1, sticky="w", padx=6, pady=2)
                ttk.Entry(field, textvariable=var, width=16).pack(side="left")
                ttk.Button(
                    field, text="Hoje", command=lambda v=var: self._set_date_var(v, 0)
                ).pack(side="left", padx=(4, 0))
                ttk.Button(
                    field, text="Ontem", command=lambda v=var: self._set_date_var(v, -1)
                ).pack(side="left", padx=(4, 0))
            else:
                ttk.Entry(self.param_frame, textvariable=var, width=24).grid(
                    row=row, column=1, sticky="w", padx=6, pady=2
                )
            self.param_vars[param["name"]] = var
            row += 1

    def execute_query(self):
        if not self.conn or not self.current_query:
            messagebox.showwarning("Aviso", "Conecte primeiro e escolha uma consulta.")
            return
        try:
            params = []
            for param in self.current_query["params"]:
                raw = self.param_vars[param["name"]].get().strip()
                value = self._parse_param(raw, param["type"])
                params.append(value)
            if self.current_query.get("use_paging"):
                page = max(self.current_page.get(), 1)
                page_size = max(self.page_size.get(), 1)
                offset = (page - 1) * page_size
                params.extend([offset, page_size])

            sql = (
                "{CALL "
                + self.current_query["proc"]
                + "("
                + ",".join(["?"] * len(params))
                + ")}"
            )
            with self.conn.cursor() as cursor:
                cursor.execute(sql, params)
                rows = cursor.fetchall()
                columns = (
                    [desc[0] for desc in cursor.description]
                    if cursor.description
                    else []
                )
            self._render_results(columns, rows)
        except pyodbc.Error as exc:
            logging.error("Erro de query", exc_info=True)
            msg = str(exc)
            if "permission" in msg.lower() or "acesso" in msg.lower():
                messagebox.showerror("Permissao", "Acesso negado para este relatorio.")
            else:
                messagebox.showerror(
                    "Erro", "Erro ao executar consulta. Verifique os parametros."
                )
        except ValueError as exc:
            messagebox.showerror("Parametro invalido", str(exc))

    def _parse_param(self, raw, param_type):
        if param_type == "date":
            if not raw:
                raise ValueError("Data obrigatoria.")
            normalized = raw.strip().lower()
            today = datetime.today().date()
            if normalized in ("hoje", "today"):
                return today
            if normalized in ("ontem", "yesterday"):
                return today - timedelta(days=1)
            try:
                if "/" in raw:
                    return datetime.strptime(raw, "%d/%m/%Y").date()
                return datetime.strptime(raw, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError(
                    "Data invalida. Use YYYY-MM-DD ou DD/MM/AAAA, ou 'hoje'/'ontem'."
                )
        if param_type == "int":
            try:
                return int(raw)
            except ValueError:
                raise ValueError("Informe um numero inteiro valido.")
        return raw

    def _set_date_var(self, var, days_offset):
        target = (datetime.today() + timedelta(days=days_offset)).date()
        var.set(target.strftime("%Y-%m-%d"))

    def _render_results(self, columns, rows):
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = columns
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=120, anchor="w")
        self.current_columns = columns
        self.current_rows = rows
        for row in rows:
            self.tree.insert("", "end", values=list(row))

    def export_csv(self):
        if not self.current_rows:
            messagebox.showinfo("Exportar", "Nao ha resultados para exportar.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")], title="Salvar CSV"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(self.current_columns)
                for row in self.current_rows:
                    writer.writerow(list(row))
            messagebox.showinfo("Exportar", "Arquivo exportado com sucesso.")
        except Exception:
            logging.error("Falha ao exportar CSV", exc_info=True)
            messagebox.showerror("Erro", "Falha ao exportar CSV.")

    def copy_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Copiar", "Selecione uma linha.")
            return
        values = self.tree.item(selected[0], "values")
        text = "\t".join([str(v) for v in values])
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Copiar", "Linha copiada para a area de transferencia.")

    def prev_page(self):
        if self.current_page.get() > 1:
            self.current_page.set(self.current_page.get() - 1)
            self.execute_query()

    def next_page(self):
        self.current_page.set(self.current_page.get() + 1)
        self.execute_query()

    def _disconnect(self):
        try:
            if self.conn:
                self.conn.close()
        finally:
            self.conn = None


def build_queries_for_role(role_name):
    queries = []
    if role_name == "role_store_clerk":
        queries = [
            {
                "label": "Emprestimos por periodo",
                "proc": "dbo.sp_LoansByPeriod_Clerk",
                "params": [
                    {
                        "name": "start_date",
                        "label": "Data inicio (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                    {
                        "name": "end_date",
                        "label": "Data fim (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": True,
            },
            {
                "label": "Emprestimos em aberto",
                "proc": "dbo.sp_OpenLoans_Clerk",
                "params": [],
                "use_paging": True,
            },
            {
                "label": "Pagamentos por periodo",
                "proc": "dbo.sp_PaymentsByPeriod_Clerk",
                "params": [
                    {
                        "name": "start_date",
                        "label": "Data inicio (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                    {
                        "name": "end_date",
                        "label": "Data fim (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": True,
            },
            {
                "label": "Inadimplencia (dias sem pagamento)",
                "proc": "dbo.sp_Delinquency",
                "params": [
                    {
                        "name": "days_no_payment",
                        "label": "Dias sem pagamento",
                        "type": "int",
                        "default": "30",
                    },
                ],
                "use_paging": True,
            },
            {
                "label": "Resumo do dia",
                "proc": "dbo.sp_DailySummary",
                "params": [
                    {
                        "name": "summary_date",
                        "label": "Data (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": False,
            },
        ]
    elif role_name == "role_store_manager":
        queries = [
            {
                "label": "Emprestimos por periodo",
                "proc": "dbo.sp_LoansByPeriod_Manager",
                "params": [
                    {
                        "name": "start_date",
                        "label": "Data inicio (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                    {
                        "name": "end_date",
                        "label": "Data fim (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": True,
            },
            {
                "label": "Emprestimos em aberto",
                "proc": "dbo.sp_OpenLoans_Manager",
                "params": [],
                "use_paging": True,
            },
            {
                "label": "Pagamentos por periodo",
                "proc": "dbo.sp_PaymentsByPeriod_Manager",
                "params": [
                    {
                        "name": "start_date",
                        "label": "Data inicio (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                    {
                        "name": "end_date",
                        "label": "Data fim (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": True,
            },
            {
                "label": "Inadimplencia detalhada",
                "proc": "dbo.sp_Delinquency_Manager",
                "params": [
                    {
                        "name": "days_no_payment",
                        "label": "Dias sem pagamento",
                        "type": "int",
                        "default": "30",
                    },
                ],
                "use_paging": True,
            },
            {
                "label": "Cliente por documento",
                "proc": "dbo.sp_CustomerByDocument_Manager",
                "params": [
                    {"name": "document", "label": "Documento", "type": "str"},
                ],
                "use_paging": True,
            },
            {
                "label": "Resumo do dia",
                "proc": "dbo.sp_DailySummary",
                "params": [
                    {
                        "name": "summary_date",
                        "label": "Data (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": False,
            },
        ]
    else:
        queries = [
            {
                "label": "Inadimplencia agregada",
                "proc": "dbo.sp_Delinquency_Aggregated",
                "params": [
                    {
                        "name": "days_no_payment",
                        "label": "Dias sem pagamento",
                        "type": "int",
                        "default": "30",
                    },
                ],
                "use_paging": False,
            },
            {
                "label": "Resumo do dia",
                "proc": "dbo.sp_DailySummary",
                "params": [
                    {
                        "name": "summary_date",
                        "label": "Data (YYYY-MM-DD ou DD/MM/AAAA)",
                        "type": "date",
                    },
                ],
                "use_paging": False,
            },
        ]
    return queries


def main():
    setup_logging()
    root = Tk()
    LoanStoreQueryApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
