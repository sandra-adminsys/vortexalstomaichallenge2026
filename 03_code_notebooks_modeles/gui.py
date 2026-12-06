"""Interface graphique pour lancer le projet sans ligne de commande.

    python gui.py

1. « Choisir le dossier » : le dossier qui contient les CSV du datalogger (ou un dossier de donnees deja traitees).
2. Pour chaque fichier trouve, choisir le nom de l'enregistreur dans la liste deroulante (propose automatiquement).
3. « Lancer l'analyse » : execute la meme chaine que `python run_all.py`, avec le journal affiche en direct.
4. « Ouvrir la carte » : ouvre la carte interactive produite.

Utilise uniquement tkinter (livre avec Python) : rien a installer en plus des dependances du projet.
"""
import os
import queue
import re
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
NAME_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\s+(\d+)\s+[A-Za-z]*\d*-(B\d+)-(TM\d+)")
TRIP_CHOICES = [f"{day}-{b}-{m}" for day in ("S", "T2") for b in ("B1", "B2") for m in ("TM1", "TM2")]


def suggest_trip(path: Path, used: set) -> str:
    """Nom propose pour un fichier : motif du nom de fichier, sinon premier nom libre de la liste."""
    d = re.search(r"DM\d+-(B\d+-TM\d+)", path.stem)          # fichiers du samedi : "... DM2-B1-TM1"
    if d:
        return f"S-{d.group(1)}"
    m = NAME_PATTERN.search(path.stem)
    if m:
        return f"T{m.group(1)}-{m.group(2)}-{m.group(3)}"
    for name in TRIP_CHOICES:
        if name not in used:
            return name
    return path.stem.replace(" ", "_")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("VORTEX - analyse des vibrations")
        self.geometry("820x640")
        self.folder = None
        self.rows = []          # (BooleanVar, Path, StringVar)
        self.proc = None
        self.q = queue.Queue()

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Button(top, text="Choisir le dossier...", command=self.choose_folder).pack(side="left")
        self.folder_label = ttk.Label(top, text="Aucun dossier choisi", foreground="#555")
        self.folder_label.pack(side="left", padx=10)

        self.files_box = ttk.LabelFrame(self, text="Fichiers et enregistreurs", padding=10)
        self.files_box.pack(fill="x", padx=10)
        self.hint = ttk.Label(self.files_box, text="Choisissez un dossier pour voir les fichiers CSV.")
        self.hint.pack(anchor="w")

        bar = ttk.Frame(self, padding=10)
        bar.pack(fill="x")
        self.run_btn = ttk.Button(bar, text="Lancer l'analyse", command=self.run, state="disabled")
        self.run_btn.pack(side="left")
        self.map_btn = ttk.Button(bar, text="Ouvrir la carte", command=self.open_map, state="disabled")
        self.map_btn.pack(side="left", padx=8)
        self.status = ttk.Label(bar, text="")
        self.status.pack(side="left", padx=10)

        self.log = tk.Text(self, height=16, state="disabled", wrap="word", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    # ---- choix du dossier -------------------------------------------------------------
    def choose_folder(self):
        d = filedialog.askdirectory(title="Dossier des donnees")
        if not d:
            return
        self.folder = Path(d)
        self.folder_label.config(text=str(self.folder))
        for w in self.files_box.winfo_children():
            w.destroy()
        self.rows.clear()
        files = sorted(self.folder.rglob("*.csv"))
        processed = (self.folder / "processed" / "segments_20m.csv").exists() or (self.folder / "segments_20m.csv").exists()
        files = [f for f in files if f.name not in ("segments_20m.csv", "stops.csv", "windows_1s.csv")
                 and "processed" not in f.parts and "results" not in f.parts and "features" not in f.parts]
        if not files:
            msg = ("Donnees deja traitees detectees : l'analyse reprendra les troncons existants."
                   if processed else "Aucun fichier CSV trouve dans ce dossier.")
            ttk.Label(self.files_box, text=msg).pack(anchor="w")
            self.run_btn.config(state="normal" if processed else "disabled")
            return
        used = set()
        for f in files:
            row = ttk.Frame(self.files_box)
            row.pack(fill="x", pady=2)
            on = tk.BooleanVar(value=True)
            name = tk.StringVar(value=suggest_trip(f, used))
            used.add(name.get())
            ttk.Checkbutton(row, variable=on).pack(side="left")
            ttk.Label(row, text=f.relative_to(self.folder).as_posix(), width=48).pack(side="left")
            ttk.Combobox(row, textvariable=name, values=TRIP_CHOICES, width=14).pack(side="left", padx=6)
            self.rows.append((on, f, name))
        self.run_btn.config(state="normal")

    # ---- execution --------------------------------------------------------------------
    def append(self, text):
        self.log.config(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.config(state="disabled")

    def run(self):
        chosen = [(f, n.get().strip()) for on, f, n in self.rows if on.get()]
        env = os.environ.copy()
        cmd = [sys.executable, "-u", str(ROOT / "run_all.py")]
        if chosen:
            names = [n for _, n in chosen]
            bad = [n for n in names if not re.search(r"-B\d+-TM\d+$", n)]
            if bad or len(set(names)) != len(names):
                messagebox.showerror("Noms invalides",
                                     "Chaque fichier doit avoir un nom d'enregistreur different, de la forme "
                                     "S-B1-TM1 (se termine par -B<n>-TM<n>).")
                return
            cmd += ["--input", *[str(f) for f, _ in chosen], "--trip", *names]
        else:
            env["VORTEX_DATA"] = str(self.folder if (self.folder / "processed").exists() else self.folder.parent)
        self.run_btn.config(state="disabled")
        self.map_btn.config(state="disabled")
        self.status.config(text="Analyse en cours...")
        self.append("\n$ " + " ".join(cmd) + "\n")
        threading.Thread(target=self._worker, args=(cmd, env), daemon=True).start()
        self.after(100, self._poll)

    def _worker(self, cmd, env):
        """Thread de calcul : ne touche jamais a Tk, il depose les lignes dans une file."""
        self.proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace")
        for line in self.proc.stdout:
            self.q.put(("line", line))
        self.q.put(("done", self.proc.wait()))

    def _poll(self):
        """Thread principal : vide la file et met l'affichage a jour."""
        finished = False
        while True:
            try:
                kind, val = self.q.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                self.append(val)
            else:
                self._done(val)
                finished = True
        if not finished:
            self.after(100, self._poll)

    def _done(self, code):
        self.run_btn.config(state="normal")
        if code == 0:
            self.status.config(text="Termine.")
            self.map_btn.config(state="normal")
        else:
            self.status.config(text=f"Echec (code {code}) : voir le journal.")

    def open_map(self):
        p = ROOT / "app" / "vibration_map.html"
        if p.exists():
            webbrowser.open(p.as_uri())
        else:
            messagebox.showinfo("Carte", "La carte n'a pas ete trouvee.")


if __name__ == "__main__":
    App().mainloop()
