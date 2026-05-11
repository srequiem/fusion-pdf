#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════╗
║           FUSION PDF — avec en-têtes             ║
║   Compatible Mac / Windows · 1 à 300 PDF         ║
╚══════════════════════════════════════════════════╝

Dépendances :
    pip install pypdf reportlab

Usage :
    python fusion_pdf.py
"""

import os
import io
import sys
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

# ── Vérification des dépendances ─────────────────────────────────────────────
MISSING = []
try:
    from pypdf import PdfReader, PdfWriter
except ImportError:
    MISSING.append("pypdf")

try:
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.lib.units import mm
except ImportError:
    MISSING.append("reportlab")


# ═════════════════════════════════════════════════════════════════════════════
#  PALETTE — thème sombre moderne
# ═════════════════════════════════════════════════════════════════════════════

BG       = "#1e1e2e"   # fond principal
BG_ALT   = "#252537"   # fond secondaire (barre du bas)
BG_CARD  = "#2a2a3e"   # fond cartes
TEXT     = "#e4e4f0"   # texte principal
TEXT_DIM = "#9090a8"   # texte secondaire
ACCENT   = "#7aa2f7"   # bleu accent
GREEN    = "#9ece6a"
RED      = "#f7768e"
GRAY     = "#565f89"
BORDER   = "#3a3a52"


# ═════════════════════════════════════════════════════════════════════════════
#  LOGIQUE MÉTIER
# ═════════════════════════════════════════════════════════════════════════════

def create_header_overlay(text, page_width, page_height, font_size=9):
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_width, page_height))
    c.setFillColorRGB(0.94, 0.96, 1.0)
    c.setStrokeColorRGB(0.2, 0.2, 0.7)
    c.setLineWidth(0.5)
    bar_h = font_size * 1.8
    c.rect(0, page_height - bar_h, page_width, bar_h, fill=1, stroke=1)
    c.setFillColorRGB(0.2, 0.2, 0.7)
    c.setFont("Helvetica-Bold", font_size)
    c.drawString(6 * mm, page_height - bar_h + (bar_h - font_size) / 2 + 1, text)
    c.save()
    buf.seek(0)
    return buf.read()


def merge_pdfs(pdf_paths, output_path, font_size=9, progress_cb=None, log_cb=None):
    writer = PdfWriter()
    total_pages = 0
    n = len(pdf_paths)

    for i, path in enumerate(pdf_paths):
        stem = Path(path).stem
        if log_cb:
            log_cb(f"[{i+1}/{n}] {stem}")
        try:
            reader = PdfReader(path)
        except Exception as e:
            if log_cb:
                log_cb(f"   ⚠️  Erreur : {e}")
            continue

        for page in reader.pages:
            w = float(page.mediabox.width)
            h = float(page.mediabox.height)
            overlay_bytes = create_header_overlay(stem, w, h, font_size)
            overlay_reader = PdfReader(io.BytesIO(overlay_bytes))
            page.merge_page(overlay_reader.pages[0])
            writer.add_page(page)
            total_pages += 1

        if progress_cb:
            progress_cb((i + 1) / n * 100)

    with open(output_path, "wb") as f:
        writer.write(f)
    return total_pages


def open_folder(path):
    folder = str(Path(path).parent)
    if sys.platform == "darwin":
        subprocess.run(["open", folder])
    elif sys.platform == "win32":
        os.startfile(folder)
    else:
        subprocess.run(["xdg-open", folder])


# ═════════════════════════════════════════════════════════════════════════════
#  INTERFACE GRAPHIQUE
# ═════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Fusion PDF")
        self.minsize(820, 580)
        self.configure(bg=BG)

        self._files = []
        self._running = False

        self._setup_styles()
        self._build_ui()
        self._check_deps()

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("Custom.Horizontal.TProgressbar",
                        background=ACCENT, troughcolor=BG_CARD,
                        bordercolor=BG_CARD, lightcolor=ACCENT,
                        darkcolor=ACCENT, thickness=8)

        style.configure("Custom.Vertical.TScrollbar",
                        background=BG_CARD, troughcolor=BG,
                        bordercolor=BG, arrowcolor=TEXT_DIM, gripcount=0)
        style.map("Custom.Vertical.TScrollbar",
                  background=[("active", GRAY)])

        style.configure("Custom.TSpinbox",
                        fieldbackground=BG_CARD, background=BG_CARD,
                        foreground=TEXT, arrowcolor=ACCENT,
                        bordercolor=BORDER, insertcolor=TEXT)

        style.configure("Custom.TCheckbutton",
                        background=BG_CARD, foreground=TEXT,
                        focuscolor=BG_CARD)
        style.map("Custom.TCheckbutton",
                  background=[("active", BG_CARD)],
                  foreground=[("active", ACCENT)])

    def _build_ui(self):
        # En-tête
        hdr = tk.Frame(self, bg=BG, pady=18)
        hdr.pack(fill="x", padx=20)

        title_row = tk.Frame(hdr, bg=BG)
        title_row.pack(anchor="w")
        tk.Label(title_row, text="📄", font=("Helvetica", 22),
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(title_row, text="  Fusion PDF",
                 font=("Helvetica", 20, "bold"),
                 fg=TEXT, bg=BG).pack(side="left")

        tk.Label(hdr, text="Combinez plusieurs PDF en un seul, avec en-têtes automatiques.",
                 font=("Helvetica", 10), fg=TEXT_DIM, bg=BG).pack(anchor="w", pady=(4, 0))

        # Zone principale
        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        # Gauche : liste
        left = tk.Frame(main, bg=BG)
        left.pack(side="left", fill="both", expand=True)

        tk.Label(left, text="FICHIERS PDF",
                 font=("Helvetica", 9, "bold"),
                 fg=TEXT_DIM, bg=BG).pack(anchor="w", pady=(0, 6))

        list_card = tk.Frame(left, bg=BG_CARD,
                             highlightbackground=BORDER, highlightthickness=1)
        list_card.pack(fill="both", expand=True)

        list_frame = tk.Frame(list_card, bg=BG_CARD)
        list_frame.pack(fill="both", expand=True, padx=2, pady=2)

        scrollbar = ttk.Scrollbar(list_frame, style="Custom.Vertical.TScrollbar")
        scrollbar.pack(side="right", fill="y")

        self._listbox = tk.Listbox(
            list_frame, yscrollcommand=scrollbar.set,
            selectmode="extended",
            font=("Menlo", 11) if sys.platform == "darwin" else ("Consolas", 10),
            bg=BG_CARD, fg=TEXT,
            selectbackground=ACCENT, selectforeground=BG,
            activestyle="none", bd=0, highlightthickness=0,
        )
        self._listbox.pack(fill="both", expand=True)
        scrollbar.config(command=self._listbox.yview)
        self._listbox.bind("<Double-Button-1>", lambda e: self._remove())

        self._empty_label = tk.Label(
            self._listbox,
            text="📂  Aucun PDF\n\nCliquez sur « Ajouter » pour commencer",
            font=("Helvetica", 11), fg=TEXT_DIM, bg=BG_CARD, justify="center"
        )
        self._update_empty_state()

        # Boutons
        btn_row = tk.Frame(left, bg=BG)
        btn_row.pack(fill="x", pady=(10, 0))

        self._btn(btn_row, "＋ Ajouter", self._add_files, GREEN).pack(side="left", padx=(0, 6))
        self._btn(btn_row, "✕ Retirer", self._remove, RED).pack(side="left", padx=3)
        self._btn(btn_row, "↑", self._move_up, GRAY, width=3).pack(side="left", padx=3)
        self._btn(btn_row, "↓", self._move_down, GRAY, width=3).pack(side="left", padx=3)
        self._btn(btn_row, "🗑  Vider", self._clear, GRAY).pack(side="right")

        # Droite : options + journal
        right = tk.Frame(main, bg=BG, width=260)
        right.pack(side="right", fill="y", padx=(16, 0))
        right.pack_propagate(False)

        tk.Label(right, text="OPTIONS",
                 font=("Helvetica", 9, "bold"),
                 fg=TEXT_DIM, bg=BG).pack(anchor="w", pady=(0, 6))

        opt_card = tk.Frame(right, bg=BG_CARD,
                            highlightbackground=BORDER, highlightthickness=1)
        opt_card.pack(fill="x", pady=(0, 14))

        tk.Label(opt_card, text="Taille de la police d'en-tête",
                 bg=BG_CARD, fg=TEXT,
                 font=("Helvetica", 10)).pack(anchor="w", padx=12, pady=(12, 4))
        self._font_size = tk.IntVar(value=9)
        ttk.Spinbox(opt_card, from_=6, to=18, textvariable=self._font_size,
                    width=6, style="Custom.TSpinbox").pack(anchor="w", padx=12, pady=(0, 12))

        tk.Frame(opt_card, bg=BORDER, height=1).pack(fill="x", padx=12)

        self._sort_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt_card, text="Trier les fichiers (A → Z)",
                        variable=self._sort_var, command=self._apply_sort,
                        style="Custom.TCheckbutton").pack(anchor="w", padx=12, pady=12)

        tk.Label(right, text="JOURNAL",
                 font=("Helvetica", 9, "bold"),
                 fg=TEXT_DIM, bg=BG).pack(anchor="w", pady=(0, 6))

        log_card = tk.Frame(right, bg=BG_CARD,
                            highlightbackground=BORDER, highlightthickness=1)
        log_card.pack(fill="both", expand=True)

        log_frame = tk.Frame(log_card, bg=BG_CARD)
        log_frame.pack(fill="both", expand=True, padx=2, pady=2)

        log_scroll = ttk.Scrollbar(log_frame, style="Custom.Vertical.TScrollbar")
        log_scroll.pack(side="right", fill="y")
        self._log = tk.Text(log_frame, yscrollcommand=log_scroll.set,
                            font=("Menlo", 9) if sys.platform == "darwin" else ("Consolas", 9),
                            bg=BG_CARD, fg=GREEN,
                            insertbackground=TEXT,
                            bd=0, highlightthickness=0,
                            state="disabled", wrap="word")
        self._log.pack(fill="both", expand=True)
        log_scroll.config(command=self._log.yview)

        # Bas
        bot = tk.Frame(self, bg=BG_ALT, pady=14)
        bot.pack(fill="x")

        bot_inner = tk.Frame(bot, bg=BG_ALT)
        bot_inner.pack(fill="x", padx=20)

        left_bot = tk.Frame(bot_inner, bg=BG_ALT)
        left_bot.pack(side="left", fill="x", expand=True)

        self._status = tk.Label(left_bot, text="Prêt — ajoutez vos fichiers PDF",
                                bg=BG_ALT, fg=TEXT_DIM,
                                font=("Helvetica", 10))
        self._status.pack(anchor="w")

        self._progress = ttk.Progressbar(left_bot, length=420, mode="determinate",
                                         style="Custom.Horizontal.TProgressbar")
        self._progress.pack(anchor="w", pady=(6, 0))

        self._btn_merge = self._btn(bot_inner, "🚀  Fusionner", self._start_merge,
                                    ACCENT, fg=BG, font_size=12, big=True)
        self._btn_merge.pack(side="right", padx=(20, 0))

    def _btn(self, parent, text, cmd, color, fg=BG, font_size=10, big=False, width=None):
        b = tk.Button(
            parent, text=text, command=cmd,
            bg=color, fg=fg,
            activebackground=self._lighten(color),
            activeforeground=fg,
            font=("Helvetica", font_size, "bold"),
            relief="flat", bd=0, cursor="hand2",
            padx=18 if big else 12, pady=8 if big else 6,
            highlightthickness=0,
        )
        if width:
            b.config(width=width)
        b.bind("<Enter>", lambda e: b.config(bg=self._lighten(color)))
        b.bind("<Leave>", lambda e: b.config(bg=color))
        return b

    @staticmethod
    def _lighten(hex_color, factor=0.15):
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        r = min(255, int(r + (255 - r) * factor))
        g = min(255, int(g + (255 - g) * factor))
        b = min(255, int(b + (255 - b) * factor))
        return f"#{r:02x}{g:02x}{b:02x}"

    def _check_deps(self):
        if MISSING:
            libs = " ".join(MISSING)
            messagebox.showerror(
                "Dépendances manquantes",
                f"Bibliothèques manquantes : {libs}\n\nInstallez-les :\n  pip install {libs}"
            )
            self._btn_merge.config(state="disabled")

    def _add_files(self):
        paths = filedialog.askopenfilenames(
            title="Sélectionner des PDF",
            filetypes=[("Fichiers PDF", "*.pdf"), ("Tous", "*.*")],
        )
        for p in paths:
            if p not in self._files:
                self._files.append(p)
        self._refresh_list()

    def _remove(self):
        sel = list(self._listbox.curselection())
        for i in reversed(sel):
            del self._files[i]
        self._refresh_list()

    def _clear(self):
        if self._files and messagebox.askyesno("Vider la liste",
                                                "Retirer tous les fichiers ?"):
            self._files.clear()
            self._refresh_list()

    def _move_up(self):
        sel = list(self._listbox.curselection())
        if not sel or sel[0] == 0:
            return
        for i in sel:
            self._files[i - 1], self._files[i] = self._files[i], self._files[i - 1]
        self._refresh_list(select=[s - 1 for s in sel])

    def _move_down(self):
        sel = list(self._listbox.curselection())
        if not sel or sel[-1] == len(self._files) - 1:
            return
        for i in reversed(sel):
            self._files[i], self._files[i + 1] = self._files[i + 1], self._files[i]
        self._refresh_list(select=[s + 1 for s in sel])

    def _apply_sort(self):
        if self._sort_var.get():
            self._files.sort(key=lambda p: Path(p).stem.lower())
        self._refresh_list()

    def _refresh_list(self, select=None):
        self._listbox.delete(0, "end")
        for i, p in enumerate(self._files):
            self._listbox.insert("end", f"  {i+1:>3}.  {Path(p).name}")
        if select:
            for i in select:
                self._listbox.selection_set(i)
        n = len(self._files)
        if n == 0:
            self._status.config(text="Prêt — ajoutez vos fichiers PDF")
        else:
            self._status.config(text=f"{n} fichier{'s' if n > 1 else ''} prêt{'s' if n > 1 else ''} à fusionner")
        self._update_empty_state()

    def _update_empty_state(self):
        if not self._files:
            self._empty_label.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self._empty_label.place_forget()

    def _start_merge(self):
        if self._running:
            return
        if not self._files:
            messagebox.showwarning("Aucun fichier", "Ajoutez au moins un PDF.")
            return
        output = filedialog.asksaveasfilename(
            title="Enregistrer le PDF fusionné",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile="fusion_finale.pdf",
        )
        if not output:
            return

        self._running = True
        self._btn_merge.config(state="disabled", text="⏳  Fusion en cours…")
        self._progress["value"] = 0
        self._log_clear()
        self._status.config(text="Fusion en cours…")

        font_size = self._font_size.get()

        def run():
            try:
                total = merge_pdfs(
                    self._files, output, font_size=font_size,
                    progress_cb=lambda v: self.after(0, self._set_progress, v),
                    log_cb=lambda msg: self.after(0, self._log_append, msg),
                )
                self.after(0, self._done, output, total)
            except Exception as e:
                self.after(0, self._error, str(e))

        threading.Thread(target=run, daemon=True).start()

    def _set_progress(self, v):
        self._progress["value"] = v

    def _log_append(self, msg):
        self._log.config(state="normal")
        self._log.insert("end", msg + "\n")
        self._log.see("end")
        self._log.config(state="disabled")

    def _log_clear(self):
        self._log.config(state="normal")
        self._log.delete("1.0", "end")
        self._log.config(state="disabled")

    def _done(self, path, pages):
        self._running = False
        self._btn_merge.config(state="normal", text="🚀  Fusionner")
        self._progress["value"] = 100
        self._log_append(f"\n✅ Terminé — {pages} pages → {Path(path).name}")
        self._status.config(text=f"✅ {pages} pages fusionnées dans {Path(path).name}")
        if messagebox.askyesno("Succès !",
                                f"PDF créé avec succès ({pages} pages).\n\nOuvrir le dossier ?"):
            open_folder(path)

    def _error(self, msg):
        self._running = False
        self._btn_merge.config(state="normal", text="🚀  Fusionner")
        self._log_append(f"❌ Erreur : {msg}")
        self._status.config(text="❌ Erreur lors de la fusion")
        messagebox.showerror("Erreur", msg)


if __name__ == "__main__":
    app = App()
    app.mainloop()
