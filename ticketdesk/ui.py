import tkinter as tk
from tkinter import messagebox, ttk

from ticketdesk.exceptions import TicketDeskError
from ticketdesk.security import format_warsaw_timestamp
from ticketdesk.services import SessionContext, TicketDeskService

BG_DARK = "#0B1120"
BG_CARD = "#162033"
BG_INPUT = "#090E1A"
BG_HOVER = "#23304A"
FG_TEXT = "#F1F5F9"
FG_MUTED = "#94A3B8"
ACCENT = "#38BDF8"
ACCENT_HOVER = "#0284C7"
SUCCESS = "#10B981"
WARN = "#F59E0B"
DANGER = "#EF4444"
BORDER = "#2B3A55"


class TicketDeskApp(tk.Tk):
    def __init__(self, service: TicketDeskService):
        super().__init__()
        self.service = service
        self.session: SessionContext | None = None
        self.selected_ticket_id: int | None = None

        try:
            dpi = self.winfo_fpixels("1i")
            self.scale = max(1.0, min(dpi / 96.0, 1.75))
            self.tk.call("tk", "scaling", dpi / 72.0)
        except Exception:
            self.scale = 1.0

        win_w = int(1280 * min(self.scale, 1.25))
        win_h = int(790 * min(self.scale, 1.25))
        self.title("TicketDesk — Desktopowy System Zgłoszeń Serwisowych")
        self.geometry(f"{win_w}x{win_h}")
        self.minsize(int(1080 * min(self.scale, 1.2)), int(680 * min(self.scale, 1.2)))
        self.configure(bg=BG_DARK)

        self._setup_styles()
        self.root_frame = tk.Frame(self, bg=BG_DARK)
        self.root_frame.pack(fill=tk.BOTH, expand=True, padx=18, pady=16)

        self.show_login_view()

    def _f(self, size: int, weight: str = "normal") -> tuple:
        scaled = max(9, int(round(size * (1.0 + (self.scale - 1.0) * 0.25))))
        return ("Segoe UI", scaled, weight) if weight != "normal" else ("Segoe UI", scaled)

    def _setup_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("Title.TLabel", background=BG_DARK, foreground=FG_TEXT, font=self._f(24, "bold"))
        style.configure("Subtitle.TLabel", background=BG_DARK, foreground=FG_MUTED, font=self._f(10))
        style.configure("CardTitle.TLabel", background=BG_CARD, foreground=FG_TEXT, font=self._f(12, "bold"))
        style.configure("CardText.TLabel", background=BG_CARD, foreground=FG_TEXT, font=self._f(10))
        style.configure("Muted.TLabel", background=BG_CARD, foreground=FG_MUTED, font=self._f(9))

        style.configure(
            "Primary.TButton",
            background=ACCENT,
            foreground="#082F49",
            font=self._f(10, "bold"),
            padding=(12, 7),
            borderwidth=0,
        )
        style.map("Primary.TButton", background=[("active", ACCENT_HOVER)], foreground=[("active", "#FFFFFF")])

        style.configure(
            "Success.TButton",
            background=SUCCESS,
            foreground="#042F2E",
            font=self._f(9, "bold"),
            padding=(10, 6),
            borderwidth=0,
        )
        style.map("Success.TButton", background=[("active", "#059669")])

        style.configure(
            "Danger.TButton",
            background="#7F1D1D",
            foreground="#FEE2E2",
            font=self._f(9, "bold"),
            padding=(10, 6),
            borderwidth=0,
        )
        style.map("Danger.TButton", background=[("active", DANGER)])

        style.configure(
            "Ghost.TButton",
            background=BG_HOVER,
            foreground=FG_TEXT,
            font=self._f(9, "bold"),
            padding=(10, 6),
            borderwidth=0,
        )
        style.map("Ghost.TButton", background=[("active", "#334155")])

        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_HOVER,
            foreground=FG_TEXT,
            arrowcolor=FG_TEXT,
            bordercolor=BORDER,
        )

        row_h = int(28 * self.scale)
        style.configure(
            "Ticket.Treeview",
            background=BG_INPUT,
            foreground=FG_TEXT,
            fieldbackground=BG_INPUT,
            bordercolor=BORDER,
            rowheight=row_h,
            font=self._f(10),
        )
        style.configure(
            "Ticket.Treeview.Heading",
            background=BG_HOVER,
            foreground=FG_TEXT,
            font=self._f(9, "bold"),
            relief="flat",
        )
        style.map("Ticket.Treeview", background=[("selected", "#0369A1")], foreground=[("selected", "#FFFFFF")])

    def _make_entry(
        self,
        parent: tk.Misc,
        textvariable: tk.StringVar | None = None,
        show: str | None = None,
        width: int = 30,
    ) -> tk.Entry:
        kwargs = {
            "bg": BG_INPUT,
            "fg": FG_TEXT,
            "insertbackground": ACCENT,
            "relief": tk.FLAT,
            "highlightthickness": 1,
            "highlightbackground": BORDER,
            "highlightcolor": ACCENT,
            "font": self._f(10),
            "width": width,
        }
        if textvariable is not None:
            kwargs["textvariable"] = textvariable
        if show is not None:
            kwargs["show"] = show
        return tk.Entry(parent, **kwargs)

    def _clear(self) -> None:
        for widget in self.root_frame.winfo_children():
            widget.destroy()

    # --- Ekran 1: Logowanie i rejestracja ---
    def show_login_view(self) -> None:
        self._clear()
        self.session = None
        self.selected_ticket_id = None

        center = tk.Frame(self.root_frame, bg=BG_DARK)
        center.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        ttk.Label(center, text="TicketDesk", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(center, text="Desktopowy System Zgłoszeń Serwisowych", style="Subtitle.TLabel").pack(
            anchor=tk.W, pady=(2, 16)
        )

        card = tk.Frame(center, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=26, pady=22)
        card.pack(fill=tk.X)

        ttk.Label(card, text="Logowanie", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 12))

        ttk.Label(card, text="Login", style="Muted.TLabel").pack(anchor=tk.W)
        u_var = tk.StringVar()
        u_entry = self._make_entry(card, textvariable=u_var, width=42)
        u_entry.pack(fill=tk.X, pady=(4, 12), ipady=5)
        u_entry.focus_set()

        ttk.Label(card, text="Hasło", style="Muted.TLabel").pack(anchor=tk.W)
        p_var = tk.StringVar()
        p_entry = self._make_entry(card, textvariable=p_var, show="•", width=42)
        p_entry.pack(fill=tk.X, pady=(4, 16), ipady=5)

        def do_login() -> None:
            try:
                sess = self.service.login(u_var.get(), p_var.get())
                p_var.set("")
                self.session = sess
                if sess.role == "ADMIN":
                    self.show_admin_view()
                else:
                    self.show_workspace_view()
            except TicketDeskError as exc:
                p_var.set("")
                messagebox.showerror("Odmowa logowania", str(exc))

        p_entry.bind("<Return>", lambda _e: do_login())

        btn_row = tk.Frame(card, bg=BG_CARD)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="Zaloguj się", style="Primary.TButton", command=do_login).pack(side=tk.LEFT)
        ttk.Button(
            btn_row,
            text="Zarejestruj się",
            style="Ghost.TButton",
            command=self.open_register_modal,
        ).pack(side=tk.RIGHT)

    def open_register_modal(self) -> None:
        win = tk.Toplevel(self)
        win.title("Rejestracja")
        win.geometry(f"{int(460 * min(self.scale, 1.2))}x{int(340 * min(self.scale, 1.2))}")
        win.configure(bg=BG_CARD)
        win.transient(self)
        win.grab_set()

        box = tk.Frame(win, bg=BG_CARD, padx=20, pady=18)
        box.pack(fill=tk.BOTH, expand=True)

        ttk.Label(box, text="Nowe konto", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(box, text="Login", style="Muted.TLabel").pack(anchor=tk.W)
        u_var = tk.StringVar()
        self._make_entry(box, textvariable=u_var).pack(fill=tk.X, pady=(2, 8), ipady=4)

        ttk.Label(box, text="Imię i nazwisko", style="Muted.TLabel").pack(anchor=tk.W)
        fn_var = tk.StringVar()
        self._make_entry(box, textvariable=fn_var).pack(fill=tk.X, pady=(2, 8), ipady=4)

        ttk.Label(box, text="Hasło", style="Muted.TLabel").pack(anchor=tk.W)
        p_var = tk.StringVar()
        self._make_entry(box, textvariable=p_var, show="•").pack(fill=tk.X, pady=(2, 14), ipady=4)

        def submit() -> None:
            try:
                self.service.register_user(u_var.get(), fn_var.get(), p_var.get(), role="REPORTER")
                p_var.set("")
                messagebox.showinfo("Konto utworzone", "Możesz teraz zalogować się do systemu.", parent=win)
                win.destroy()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd rejestracji", str(exc), parent=win)

        ttk.Button(box, text="Utwórz konto", style="Primary.TButton", command=submit).pack(anchor=tk.E)

    # --- Ekran 2: Przestrzeń robocza REPORTER i TECHNICIAN ---
    def show_workspace_view(self) -> None:
        self._clear()
        assert self.session is not None

        role_color = ACCENT if self.session.role == "REPORTER" else SUCCESS
        header_title = "TicketDesk" if self.session.role == "REPORTER" else "TicketDesk • Panel technika"

        top = tk.Frame(self.root_frame, bg=BG_DARK)
        top.pack(fill=tk.X, pady=(0, 12))

        left_top = tk.Frame(top, bg=BG_DARK)
        left_top.pack(side=tk.LEFT)
        tk.Label(left_top, text=header_title, bg=BG_DARK, fg=role_color, font=self._f(18, "bold")).pack(side=tk.LEFT)
        tk.Label(
            left_top,
            text=f"   •   Zalogowano jako: {self.session.username} [{self.session.role}]",
            bg=BG_DARK,
            fg=FG_MUTED,
            font=self._f(10),
        ).pack(side=tk.LEFT, padx=(6, 0))

        right_top = tk.Frame(top, bg=BG_DARK)
        right_top.pack(side=tk.RIGHT)
        if self.session.role == "REPORTER":
            ttk.Button(
                right_top,
                text="+ Nowe zgłoszenie",
                style="Primary.TButton",
                command=self.open_new_ticket_modal,
            ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(right_top, text="Odśwież", style="Ghost.TButton", command=self.refresh_tickets).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(right_top, text="Wyloguj", style="Ghost.TButton", command=self.do_logout).pack(side=tk.LEFT)

        filters = tk.Frame(self.root_frame, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=10)
        filters.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(filters, text="Szukaj:", style="Muted.TLabel").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        s_entry = self._make_entry(filters, textvariable=self.search_var, width=28)
        s_entry.pack(side=tk.LEFT, padx=(6, 14), ipady=3)
        s_entry.bind("<Return>", lambda _e: self.refresh_tickets())

        ttk.Label(filters, text="Status:", style="Muted.TLabel").pack(side=tk.LEFT)
        self.status_filter_var = tk.StringVar(value="ALL")
        st_cb = ttk.Combobox(
            filters,
            textvariable=self.status_filter_var,
            values=["ALL", "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"],
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        )
        st_cb.pack(side=tk.LEFT, padx=(6, 14))
        st_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_tickets())

        ttk.Label(filters, text="Kategoria:", style="Muted.TLabel").pack(side=tk.LEFT)
        self.cat_filter_var = tk.StringVar(value="ALL")
        cat_cb = ttk.Combobox(
            filters,
            textvariable=self.cat_filter_var,
            values=["ALL", "HARDWARE", "SOFTWARE", "NETWORK", "ACCESS"],
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        )
        cat_cb.pack(side=tk.LEFT, padx=(6, 14))
        cat_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_tickets())

        ttk.Button(filters, text="Filtruj", style="Ghost.TButton", command=self.refresh_tickets).pack(side=tk.LEFT)

        body = tk.Frame(self.root_frame, bg=BG_DARK)
        body.pack(fill=tk.BOTH, expand=True)

        list_card = tk.Frame(body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=12)
        list_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 12))

        list_title = "Moje zgłoszenia serwisowe" if self.session.role == "REPORTER" else "Lista zgłoszeń"
        ttk.Label(list_card, text=list_title, style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 8))

        if self.session.role == "TECHNICIAN":
            cols = ("id", "title", "reporter", "category", "priority", "status", "assignee")
            col_defs = [
                ("id", "ID", 42, tk.CENTER),
                ("title", "Temat zgłoszenia", 190, tk.W),
                ("reporter", "Zgłaszający", 135, tk.W),
                ("category", "Kategoria", 90, tk.CENTER),
                ("priority", "Priorytet", 80, tk.CENTER),
                ("status", "Status", 100, tk.CENTER),
                ("assignee", "Serwisant", 135, tk.W),
            ]
        else:
            cols = ("id", "title", "category", "priority", "status", "assignee")
            col_defs = [
                ("id", "ID", 45, tk.CENTER),
                ("title", "Temat zgłoszenia", 220, tk.W),
                ("category", "Kategoria", 95, tk.CENTER),
                ("priority", "Priorytet", 85, tk.CENTER),
                ("status", "Status", 105, tk.CENTER),
                ("assignee", "Serwisant", 145, tk.W),
            ]
        self.tree = ttk.Treeview(list_card, columns=cols, show="headings", style="Ticket.Treeview")
        for cid, heading, w, anch in col_defs:
            self.tree.heading(cid, text=heading)
            self.tree.column(cid, width=int(w * min(self.scale, 1.2)), anchor=anch)

        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_ticket_select)

        detail_w = int(440 * min(self.scale, 1.2))
        detail_card = tk.Frame(
            body,
            bg=BG_CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=16,
            pady=14,
            width=detail_w,
        )
        detail_card.pack(side=tk.RIGHT, fill=tk.Y)
        detail_card.pack_propagate(False)

        ttk.Label(detail_card, text="Szczegóły zgłoszenia i akcje", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 6))

        wrap_w = detail_w - 40
        self.detail_header_lbl = ttk.Label(
            detail_card,
            text="Wybierz zgłoszenie z listy po lewej stronie.",
            style="CardText.TLabel",
            wraplength=wrap_w,
            justify=tk.LEFT,
        )
        self.detail_header_lbl.pack(anchor=tk.W, pady=(0, 8))

        self.detail_desc_lbl = ttk.Label(detail_card, text="", style="Muted.TLabel", wraplength=wrap_w, justify=tk.LEFT)
        self.detail_desc_lbl.pack(anchor=tk.W, pady=(0, 8))

        self.resolution_lbl = ttk.Label(detail_card, text="", style="CardText.TLabel", wraplength=wrap_w, justify=tk.LEFT)
        self.resolution_lbl.pack(anchor=tk.W, pady=(0, 10))

        actions_row = tk.Frame(detail_card, bg=BG_CARD)
        actions_row.pack(fill=tk.X, pady=(0, 10))

        if self.session.role == "TECHNICIAN":
            ttk.Button(actions_row, text="Przejmij (IN_PROGRESS)", style="Primary.TButton", command=self.do_claim_ticket).pack(
                side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
            )
            ttk.Button(actions_row, text="Wykonane (RESOLVED)", style="Success.TButton", command=self.open_resolve_modal).pack(
                side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0)
            )
        elif self.session.role == "REPORTER":
            ttk.Button(
                actions_row,
                text="Potwierdź i zamknij (CLOSED)",
                style="Success.TButton",
                command=lambda: self.do_reporter_decision("CLOSED"),
            ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
            ttk.Button(
                actions_row,
                text="Otwórz ponownie",
                style="Ghost.TButton",
                command=lambda: self.do_reporter_decision("IN_PROGRESS"),
            ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        ttk.Label(detail_card, text="Historia komunikacji w zgłoszeniu:", style="Muted.TLabel").pack(anchor=tk.W, pady=(4, 4))

        self.comments_box = tk.Text(
            detail_card,
            height=12,
            bg=BG_INPUT,
            fg=FG_TEXT,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=BORDER,
            font=self._f(9),
            wrap=tk.WORD,
            state=tk.DISABLED,
        )
        self.comments_box.pack(fill=tk.BOTH, expand=True)

        comment_row = tk.Frame(detail_card, bg=BG_CARD)
        comment_row.pack(fill=tk.X, pady=(8, 0))
        self.comment_var = tk.StringVar()
        c_entry = self._make_entry(comment_row, textvariable=self.comment_var, width=28)
        c_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        c_entry.bind("<Return>", lambda _e: self.do_add_comment())
        ttk.Button(comment_row, text="Wyślij", style="Primary.TButton", command=self.do_add_comment).pack(
            side=tk.LEFT, padx=(6, 0)
        )

        self.refresh_tickets()

    def do_logout(self) -> None:
        if self.session:
            self.service.logout(self.session.token)
        self.show_login_view()

    def refresh_tickets(self) -> None:
        assert self.session is not None
        for iid in self.tree.get_children():
            self.tree.delete(iid)

        try:
            tickets = self.service.list_tickets(
                self.session.token,
                status_filter=self.status_filter_var.get(),
                category_filter=self.cat_filter_var.get(),
                query=self.search_var.get(),
            )
        except TicketDeskError as exc:
            messagebox.showerror("Sesja / Błąd", str(exc))
            if "sesja" in str(exc).lower() or "zalogowanie" in str(exc).lower():
                self.show_login_view()
            return

        for t in tickets:
            if self.session.role == "TECHNICIAN":
                vals = (
                    t["id"],
                    t["title"],
                    t["reporter_name"],
                    t["category"],
                    t["priority"],
                    t["status"],
                    t["assignee_name"],
                )
            else:
                vals = (t["id"], t["title"], t["category"], t["priority"], t["status"], t["assignee_name"])
            self.tree.insert("", tk.END, iid=str(t["id"]), values=vals)

        if self.selected_ticket_id is not None and str(self.selected_ticket_id) in self.tree.get_children():
            self.tree.selection_set(str(self.selected_ticket_id))
            self.load_selected_ticket_details()
        else:
            self.selected_ticket_id = None
            self.detail_header_lbl.config(text="Wybierz zgłoszenie z listy po lewej stronie.")
            self.detail_desc_lbl.config(text="")
            self.resolution_lbl.config(text="")
            self._set_comments_text("Brak wybranego zgłoszenia.")

    def _set_comments_text(self, text: str) -> None:
        self.comments_box.config(state=tk.NORMAL)
        self.comments_box.delete("1.0", tk.END)
        self.comments_box.insert(tk.END, text)
        self.comments_box.config(state=tk.DISABLED)

    def on_ticket_select(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        self.selected_ticket_id = int(sel[0])
        self.load_selected_ticket_details()

    def load_selected_ticket_details(self) -> None:
        assert self.session is not None
        if self.selected_ticket_id is None:
            return
        try:
            data = self.service.get_ticket_details(self.session.token, self.selected_ticket_id)
        except TicketDeskError as exc:
            messagebox.showerror("Odmowa dostępu / Błąd", str(exc))
            return

        self.detail_header_lbl.config(
            text=(
                f"#{data['id']} • {data['title']}\n"
                f"Status: {data['status']} | Priorytet: {data['priority']} | Kategoria: {data['category']}\n"
                f"Zgłaszający: {data['reporter_name']} | Serwisant: {data['assignee_name']}"
            )
        )
        self.detail_desc_lbl.config(text=f"Opis problemu: {data['description']}")
        if data["resolution_note"]:
            self.resolution_lbl.config(text=f"Rozwiązanie IT: {data['resolution_note']}")
        else:
            self.resolution_lbl.config(text="")

        if not data["comments"]:
            self._set_comments_text("Brak komentarzy w tym zgłoszeniu.")
        else:
            lines = []
            for c in data["comments"]:
                ts_waw = format_warsaw_timestamp(c["created_at"])
                lines.append(f"[{ts_waw}] {c['author_name']} ({c['author_role']}):\n{c['content']}\n")
            self._set_comments_text("\n".join(lines))

    def open_new_ticket_modal(self) -> None:
        assert self.session is not None
        win = tk.Toplevel(self)
        win.title("Nowe zgłoszenie serwisowe")
        win.geometry(f"{int(500 * min(self.scale, 1.2))}x{int(420 * min(self.scale, 1.2))}")
        win.configure(bg=BG_CARD)
        win.transient(self)
        win.grab_set()

        box = tk.Frame(win, bg=BG_CARD, padx=20, pady=18)
        box.pack(fill=tk.BOTH, expand=True)

        ttk.Label(box, text="Utwórz zgłoszenie serwisowe", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(box, text="Temat zgłoszenia", style="Muted.TLabel").pack(anchor=tk.W)
        title_var = tk.StringVar()
        self._make_entry(box, textvariable=title_var).pack(fill=tk.X, pady=(2, 8), ipady=4)

        row_meta = tk.Frame(box, bg=BG_CARD)
        row_meta.pack(fill=tk.X, pady=(0, 8))

        left_m = tk.Frame(row_meta, bg=BG_CARD)
        left_m.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        ttk.Label(left_m, text="Kategoria", style="Muted.TLabel").pack(anchor=tk.W)
        cat_var = tk.StringVar(value="SOFTWARE")
        ttk.Combobox(
            left_m,
            textvariable=cat_var,
            values=["HARDWARE", "SOFTWARE", "NETWORK", "ACCESS"],
            state="readonly",
            style="Dark.TCombobox",
        ).pack(fill=tk.X, pady=(2, 0))

        right_m = tk.Frame(row_meta, bg=BG_CARD)
        right_m.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))
        ttk.Label(right_m, text="Priorytet", style="Muted.TLabel").pack(anchor=tk.W)
        prio_var = tk.StringVar(value="MEDIUM")
        ttk.Combobox(
            right_m,
            textvariable=prio_var,
            values=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
            state="readonly",
            style="Dark.TCombobox",
        ).pack(fill=tk.X, pady=(2, 0))

        ttk.Label(box, text="Szczegółowy opis problemu", style="Muted.TLabel").pack(anchor=tk.W)
        desc_text = tk.Text(
            box,
            height=6,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=ACCENT,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=BORDER,
            font=self._f(10),
            wrap=tk.WORD,
        )
        desc_text.pack(fill=tk.BOTH, expand=True, pady=(2, 12))

        def submit() -> None:
            assert self.session is not None
            try:
                tid = self.service.create_ticket(
                    self.session.token,
                    title_var.get(),
                    desc_text.get("1.0", tk.END),
                    cat_var.get(),
                    prio_var.get(),
                )
                self.selected_ticket_id = tid
                self.refresh_tickets()
                win.destroy()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd walidacji", str(exc), parent=win)

        ttk.Button(box, text="Wyślij zgłoszenie", style="Primary.TButton", command=submit).pack(anchor=tk.E)

    def do_claim_ticket(self) -> None:
        assert self.session is not None
        if self.selected_ticket_id is None:
            messagebox.showwarning("Brak wyboru", "Wybierz zgłoszenie z listy.")
            return
        try:
            self.service.claim_and_start_ticket(self.session.token, self.selected_ticket_id)
            self.refresh_tickets()
        except TicketDeskError as exc:
            messagebox.showerror("Błąd operacji", str(exc))

    def open_resolve_modal(self) -> None:
        assert self.session is not None
        if self.selected_ticket_id is None:
            messagebox.showwarning("Brak wyboru", "Wybierz zgłoszenie z listy.")
            return

        win = tk.Toplevel(self)
        win.title("Rozwiązanie zgłoszenia")
        win.geometry(f"{int(450 * min(self.scale, 1.2))}x{int(250 * min(self.scale, 1.2))}")
        win.configure(bg=BG_CARD)
        win.transient(self)
        win.grab_set()

        box = tk.Frame(win, bg=BG_CARD, padx=20, pady=18)
        box.pack(fill=tk.BOTH, expand=True)

        ttk.Label(box, text="Opis wykonanej naprawy", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 8))
        note_var = tk.StringVar()
        self._make_entry(box, textvariable=note_var, width=44).pack(fill=tk.X, pady=(0, 14), ipady=5)

        def submit() -> None:
            assert self.session is not None and self.selected_ticket_id is not None
            try:
                self.service.resolve_ticket(self.session.token, self.selected_ticket_id, note_var.get())
                self.refresh_tickets()
                win.destroy()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd rozwiązania", str(exc), parent=win)

        ttk.Button(box, text="Zapisz", style="Success.TButton", command=submit).pack(anchor=tk.E)

    def do_reporter_decision(self, new_status: str) -> None:
        assert self.session is not None
        if self.selected_ticket_id is None:
            messagebox.showwarning("Brak wyboru", "Wybierz zgłoszenie z listy.")
            return
        try:
            self.service.close_or_reopen_ticket(self.session.token, self.selected_ticket_id, new_status)
            self.refresh_tickets()
        except TicketDeskError as exc:
            messagebox.showerror("Reguła statusu / Błąd", str(exc))

    def do_add_comment(self) -> None:
        assert self.session is not None
        if self.selected_ticket_id is None:
            messagebox.showwarning("Brak wyboru", "Wybierz zgłoszenie z listy.")
            return
        try:
            self.service.add_comment(self.session.token, self.selected_ticket_id, self.comment_var.get())
            self.comment_var.set("")
            self.load_selected_ticket_details()
        except TicketDeskError as exc:
            messagebox.showerror("Błąd komentarza", str(exc))

    # --- Ekran 3: Panel administratora ---
    def show_admin_view(self) -> None:
        self._clear()
        assert self.session is not None

        top = tk.Frame(self.root_frame, bg=BG_DARK)
        top.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            top,
            text="TicketDesk • Panel administratora",
            bg=BG_DARK,
            fg=WARN,
            font=self._f(17, "bold"),
        ).pack(side=tk.LEFT)
        tk.Label(
            top,
            text=f"   •   Zalogowano jako: {self.session.username} [{self.session.role}]",
            bg=BG_DARK,
            fg=FG_MUTED,
            font=self._f(10),
        ).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Button(top, text="Wyloguj", style="Ghost.TButton", command=self.do_logout).pack(side=tk.RIGHT)
        ttk.Button(top, text="Odśwież", style="Ghost.TButton", command=self.show_admin_view).pack(
            side=tk.RIGHT, padx=(0, 8)
        )
        ttk.Button(
            top,
            text="+ Dodaj użytkownika",
            style="Primary.TButton",
            command=self.open_admin_create_user_modal,
        ).pack(side=tk.RIGHT, padx=(0, 8))

        upper = tk.Frame(self.root_frame, bg=BG_DARK)
        upper.pack(fill=tk.X, pady=(0, 12))

        users_card = tk.Frame(upper, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        users_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        ttk.Label(users_card, text="Zarządzanie użytkownikami", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 6))

        u_cols = ("id", "username", "full_name", "role", "status", "failed")
        u_tree = ttk.Treeview(users_card, columns=u_cols, show="headings", height=6, style="Ticket.Treeview")
        for cid, heading, w, anch in [
            ("id", "ID", 38, tk.CENTER),
            ("username", "Login", 95, tk.W),
            ("full_name", "Imię i nazwisko", 165, tk.W),
            ("role", "Rola", 95, tk.CENTER),
            ("status", "Status", 75, tk.CENTER),
            ("failed", "Błędy", 48, tk.CENTER),
        ]:
            u_tree.heading(cid, text=heading)
            u_tree.column(cid, width=int(w * min(self.scale, 1.2)), anchor=anch)
        u_tree.pack(fill=tk.X)

        all_users = self.service.list_users_admin(self.session.token)
        active_techs = [u for u in all_users if u["role"] == "TECHNICIAN" and u["account_status"] == "ACTIVE"]
        for u in all_users:
            u_tree.insert(
                "",
                tk.END,
                iid=str(u["id"]),
                values=(u["id"], u["username"], u["full_name"], u["role"], u["account_status"], u["failed_attempts"]),
            )

        role_bar = tk.Frame(users_card, bg=BG_CARD)
        role_bar.pack(fill=tk.X, pady=(8, 4))

        ttk.Label(role_bar, text="Rola dla konta:", style="Muted.TLabel").pack(side=tk.LEFT)
        target_role_var = tk.StringVar(value="TECHNICIAN")
        ttk.Combobox(
            role_bar,
            textvariable=target_role_var,
            values=["REPORTER", "TECHNICIAN", "ADMIN"],
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        ).pack(side=tk.LEFT, padx=(6, 8))

        def on_user_select(_event=None) -> None:
            sel = u_tree.selection()
            if sel:
                vals = u_tree.item(sel[0], "values")
                if len(vals) >= 4:
                    target_role_var.set(vals[3])

        u_tree.bind("<<TreeviewSelect>>", on_user_select)

        def apply_role_change() -> None:
            assert self.session is not None
            sel = u_tree.selection()
            if not sel:
                messagebox.showwarning("Brak wyboru", "Wybierz konto użytkownika z listy powyżej.")
                return
            try:
                self.service.change_user_role(self.session.token, int(sel[0]), target_role_var.get())
                messagebox.showinfo("Rola zaktualizowana", f"Przypisano rolę {target_role_var.get()} wybranemu kontu.")
                self.show_admin_view()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd zmiany roli", str(exc))

        ttk.Button(role_bar, text="Przypisz rolę", style="Primary.TButton", command=apply_role_change).pack(side=tk.LEFT)

        acct_bar = tk.Frame(users_card, bg=BG_CARD)
        acct_bar.pack(fill=tk.X, pady=(4, 0))

        def lock_selected() -> None:
            assert self.session is not None
            sel = u_tree.selection()
            if not sel:
                messagebox.showwarning("Brak wyboru", "Wybierz konto do zablokowania.")
                return
            try:
                self.service.lock_user_account(self.session.token, int(sel[0]))
                messagebox.showinfo("Konto zablokowane", "Konto zostało zablokowane (LOCKED).")
                self.show_admin_view()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd blokady", str(exc))

        def unlock_selected() -> None:
            assert self.session is not None
            sel = u_tree.selection()
            if not sel:
                messagebox.showwarning("Brak wyboru", "Wybierz konto do odblokowania.")
                return
            try:
                self.service.unlock_user_account(self.session.token, int(sel[0]))
                messagebox.showinfo("Konto odblokowane", "Konto zostało odblokowane (ACTIVE).")
                self.show_admin_view()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd odblokowania", str(exc))

        def open_reset_pw() -> None:
            sel = u_tree.selection()
            if not sel:
                messagebox.showwarning("Brak wyboru", "Wybierz konto, dla którego chcesz ustawić nowe hasło.")
                return
            vals = u_tree.item(sel[0], "values")
            self.open_admin_reset_password_modal(int(sel[0]), str(vals[1]))

        ttk.Button(acct_bar, text="Zablokuj konto", style="Danger.TButton", command=lock_selected).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(acct_bar, text="Odblokuj konto", style="Success.TButton", command=unlock_selected).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(acct_bar, text="Resetuj hasło", style="Ghost.TButton", command=open_reset_pw).pack(side=tk.RIGHT)

        assign_card = tk.Frame(upper, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        assign_card.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(8, 0))
        ttk.Label(assign_card, text="Przydział zgłoszeń do serwisantów", style="CardTitle.TLabel").pack(
            anchor=tk.W, pady=(0, 6)
        )

        t_cols = ("id", "title", "status", "assignee")
        t_tree = ttk.Treeview(assign_card, columns=t_cols, show="headings", height=6, style="Ticket.Treeview")
        for cid, heading, w, anch in [
            ("id", "ID", 38, tk.CENTER),
            ("title", "Temat", 210, tk.W),
            ("status", "Status", 95, tk.CENTER),
            ("assignee", "Przypisany", 130, tk.W),
        ]:
            t_tree.heading(cid, text=heading)
            t_tree.column(cid, width=int(w * min(self.scale, 1.2)), anchor=anch)
        t_tree.pack(fill=tk.X)

        for t in self.service.list_tickets(self.session.token):
            t_tree.insert("", tk.END, iid=str(t["id"]), values=(t["id"], t["title"], t["status"], t["assignee_name"]))

        assign_bar = tk.Frame(assign_card, bg=BG_CARD)
        assign_bar.pack(fill=tk.X, pady=(12, 0))

        tech_options = [f"{t['id']}: {t['full_name']}" for t in active_techs]
        tech_var = tk.StringVar(value=tech_options[0] if tech_options else "Brak aktywnych techników")
        ttk.Combobox(
            assign_bar,
            textvariable=tech_var,
            values=tech_options,
            state="readonly",
            style="Dark.TCombobox",
            width=28,
        ).pack(side=tk.LEFT)

        def assign_selected() -> None:
            assert self.session is not None
            sel = t_tree.selection()
            if not sel or ":" not in tech_var.get():
                messagebox.showwarning("Brak wyboru", "Wybierz zgłoszenie oraz aktywnego technika.")
                return
            tech_id = int(tech_var.get().split(":", 1)[0])
            try:
                self.service.assign_ticket_to_technician(self.session.token, int(sel[0]), tech_id)
                self.show_admin_view()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd przypisania", str(exc))

        ttk.Button(assign_bar, text="Przypisz technika", style="Success.TButton", command=assign_selected).pack(
            side=tk.RIGHT
        )

        log_card = tk.Frame(self.root_frame, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        log_card.pack(fill=tk.BOTH, expand=True)
        ttk.Label(log_card, text="Dziennik zdarzeń bezpieczeństwa (Audit Log)", style="CardTitle.TLabel").pack(
            anchor=tk.W, pady=(0, 6)
        )

        l_cols = ("id", "ts", "actor", "action", "resource", "outcome", "details")
        l_tree = ttk.Treeview(log_card, columns=l_cols, show="headings", style="Ticket.Treeview")
        for cid, heading, w, anch in [
            ("id", "ID", 45, tk.CENTER),
            ("ts", "Czas (Warszawa)", 165, tk.CENTER),
            ("actor", "Aktor", 100, tk.W),
            ("action", "Zdarzenie", 165, tk.W),
            ("resource", "Zasób", 110, tk.W),
            ("outcome", "Wynik", 85, tk.CENTER),
            ("details", "Szczegóły", 420, tk.W),
        ]:
            l_tree.heading(cid, text=heading)
            l_tree.column(cid, width=int(w * min(self.scale, 1.2)), anchor=anch)
        l_tree.pack(fill=tk.BOTH, expand=True)

        for entry in self.service.list_audit_logs(self.session.token, limit=150):
            l_tree.insert(
                "",
                tk.END,
                values=(
                    entry["id"],
                    format_warsaw_timestamp(entry["timestamp"]),
                    entry["actor_username"],
                    entry["action"],
                    entry["resource"],
                    entry["outcome"],
                    entry["details"],
                ),
            )

    def open_admin_create_user_modal(self) -> None:
        assert self.session is not None
        win = tk.Toplevel(self)
        win.title("Dodaj użytkownika")
        win.geometry(f"{int(470 * min(self.scale, 1.2))}x{int(390 * min(self.scale, 1.2))}")
        win.configure(bg=BG_CARD)
        win.transient(self)
        win.grab_set()

        box = tk.Frame(win, bg=BG_CARD, padx=20, pady=18)
        box.pack(fill=tk.BOTH, expand=True)

        ttk.Label(box, text="Dodaj użytkownika", style="CardTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(box, text="Login", style="Muted.TLabel").pack(anchor=tk.W)
        u_var = tk.StringVar()
        self._make_entry(box, textvariable=u_var).pack(fill=tk.X, pady=(2, 8), ipady=4)

        ttk.Label(box, text="Imię i nazwisko", style="Muted.TLabel").pack(anchor=tk.W)
        fn_var = tk.StringVar()
        self._make_entry(box, textvariable=fn_var).pack(fill=tk.X, pady=(2, 8), ipady=4)

        ttk.Label(box, text="Rola", style="Muted.TLabel").pack(anchor=tk.W)
        role_var = tk.StringVar(value="TECHNICIAN")
        ttk.Combobox(
            box,
            textvariable=role_var,
            values=["REPORTER", "TECHNICIAN", "ADMIN"],
            state="readonly",
            style="Dark.TCombobox",
        ).pack(fill=tk.X, pady=(2, 8))

        ttk.Label(box, text="Hasło", style="Muted.TLabel").pack(anchor=tk.W)
        p_var = tk.StringVar()
        self._make_entry(box, textvariable=p_var, show="•").pack(fill=tk.X, pady=(2, 14), ipady=4)

        def submit() -> None:
            assert self.session is not None
            try:
                self.service.create_user_by_admin(
                    self.session.token,
                    u_var.get(),
                    fn_var.get(),
                    p_var.get(),
                    role_var.get(),
                )
                p_var.set("")
                win.destroy()
                self.show_admin_view()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd tworzenia konta", str(exc), parent=win)

        ttk.Button(box, text="Utwórz konto", style="Primary.TButton", command=submit).pack(anchor=tk.E)

    def open_admin_reset_password_modal(self, target_user_id: int, username: str) -> None:
        assert self.session is not None
        win = tk.Toplevel(self)
        win.title(f"Reset hasła: {username}")
        win.geometry(f"{int(450 * min(self.scale, 1.2))}x{int(240 * min(self.scale, 1.2))}")
        win.configure(bg=BG_CARD)
        win.transient(self)
        win.grab_set()

        box = tk.Frame(win, bg=BG_CARD, padx=20, pady=18)
        box.pack(fill=tk.BOTH, expand=True)

        ttk.Label(box, text=f"Nowe hasło dla użytkownika: {username}", style="CardTitle.TLabel").pack(
            anchor=tk.W, pady=(0, 8)
        )
        ttk.Label(box, text="Hasło", style="Muted.TLabel").pack(anchor=tk.W)
        p_var = tk.StringVar()
        self._make_entry(box, textvariable=p_var, show="•").pack(fill=tk.X, pady=(6, 14), ipady=4)

        def submit() -> None:
            assert self.session is not None
            try:
                self.service.reset_user_password_by_admin(self.session.token, target_user_id, p_var.get())
                p_var.set("")
                messagebox.showinfo("Hasło zmienione", f"Zaktualizowano hasło dla konta {username}.", parent=win)
                win.destroy()
            except TicketDeskError as exc:
                messagebox.showerror("Błąd resetu hasła", str(exc), parent=win)

        ttk.Button(box, text="Zapisz", style="Primary.TButton", command=submit).pack(anchor=tk.E)
