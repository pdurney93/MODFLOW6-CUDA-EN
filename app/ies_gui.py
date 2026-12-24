"""PEST++ IES is independent of the PEST_HP agent and Jacobian settings."""
import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from calibration import ROOT
from ies_case import EXAMPLES, find_exe, settings
from ies_run import launch


def read_state(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


class IES(tk.Toplevel):
    def __init__(self, parent, model, pst, dest):
        super().__init__(parent)
        self.title('PEST++ IES   •   MODFLOW 6 ensemble calibration')
        self.transient(parent)
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.proc = self.folder = None
        self.locked = []
        self.model = tk.StringVar(value=model)
        self.pst = tk.StringVar(value=pst)
        self.exe = tk.StringVar(value=find_exe())
        self.dest = tk.StringVar(value=dest or str(ROOT / 'runs'))
        self.status = tk.StringVar(value='Check files without starting PEST++, MODFLOW or CUDA.')
        self.progress = tk.StringVar()
        self.action = tk.StringVar(value='cpu')
        self.persistent = tk.BooleanVar(value=False)
        self.numbers = [tk.StringVar(value=v) for v in ('12', '3', '61224', '4')]
        body = ttk.Frame(self, padding=(18, 14))
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        samples = ttk.Frame(body)
        samples.grid(row=0, column=0, columnspan=3, sticky='ew', pady=(0, 9))
        ttk.Label(samples, text='DISV · 40,000 cells · 400 drains · daily recharge',
                  style='Title.TLabel').pack(side='left', padx=(0, 12))
        for n, title in [(60, '60-day example'), (10000, '10,000-day example')]:
            b = ttk.Button(samples, text=title, command=lambda n=n: self.example(n))
            b.pack(side='left', padx=3)
            self.locked.append(b)
        for i, (label, var, mask) in enumerate([
            ('Model', self.model, 'mfsim.nam'), ('Control file', self.pst, '*.pst'),
            ('PEST++ IES', self.exe, 'pestpp-ies.exe'), ('Results', self.dest, None)
        ], 1):
            ttk.Label(body, text=label).grid(row=i, column=0, sticky='w', padx=(0, 8))
            entry = ttk.Entry(body, textvariable=var, width=60)
            entry.grid(row=i, column=1, sticky='ew', pady=3)
            b = ttk.Button(body, text='Browse…', command=lambda v=var, m=mask: self.browse(v, m))
            b.grid(row=i, column=2, padx=(8, 0))
            self.locked.extend([entry, b])
        opts = ttk.Frame(body)
        opts.grid(row=5, column=0, columnspan=3, sticky='ew', pady=(10, 6))
        for i, (label, var) in enumerate(zip(('Members', 'Iterations', 'Seed', 'Subset'), self.numbers)):
            ttk.Label(opts, text=label).grid(row=0, column=2*i, sticky='w')
            entry = ttk.Entry(opts, textvariable=var, width=8)
            entry.grid(row=0, column=2*i+1, padx=(5, 12))
            self.locked.append(entry)
        ttk.Label(body, text='The PST defines starting values, bounds and weights. Set the ensemble options here.'
                  ).grid(row=6, column=0, columnspan=3, sticky='w')
        modes = ttk.Frame(body)
        modes.grid(row=7, column=0, columnspan=3, sticky='ew', pady=10)
        for key, label in [('cpu', 'CPU'), ('gpu', 'GPU'), ('compare', 'Compare CPU and GPU sequentially')]:
            b = ttk.Radiobutton(modes, text=label, variable=self.action, value=key)
            b.pack(side='left', padx=(0, 12))
            self.locked.append(b)
        reuse = ttk.Checkbutton(body, text='Reuse CUDA context between runs (experimental, may crash)',
                                variable=self.persistent)
        reuse.grid(row=8, column=0, columnspan=3, sticky='w')
        self.locked.append(reuse)
        row = ttk.Frame(body)
        row.grid(row=9, column=0, columnspan=3, sticky='ew', pady=(12, 8))
        check = ttk.Button(row, text='Check files', command=lambda: self.start('check'))
        start = ttk.Button(row, text='Run IES', style='Run.TButton', command=lambda: self.start(self.action.get()))
        self.locked.extend([check, start])
        self.stop_button = ttk.Button(row, text='Stop', command=self.stop, state='disabled')
        self.open_button = ttk.Button(row, text='Open results', state='disabled',
                                      command=lambda: os.startfile(self.folder))
        for button in (check, start, self.stop_button, self.open_button):
            button.pack(side='left', padx=(0, 8))
        ttk.Label(body, textvariable=self.status, wraplength=760, justify='left', style='Title.TLabel'
                  ).grid(row=10, column=0, columnspan=3, sticky='w')
        ttk.Label(body, textvariable=self.progress, wraplength=760).grid(row=11, column=0, columnspan=3, sticky='w')
        if not model and not pst:
            self.example(60)
        self.grab_set()

    def example(self, n):
        directory = EXAMPLES / f'ies_drn_{n}'
        if not (directory / 'mine.pst').is_file():
            self.status.set('First run tests/make_ies_examples.py as described in docs/IES.md.')
            return
        self.model.set(str(directory / 'mfsim.nam'))
        self.pst.set(str(directory / 'mine.pst'))
        self.status.set(f'Selected {n:,} days. Estimate a K multiplier and DRN conductance.'.replace(',', ' '))
        self.progress.set('Held-out forecast days ' + ('60.' if n == 60 else '9,000 and 10,000. '
                          'A full ensemble can take a long time.'))

    def browse(self, var, mask):
        path = (filedialog.askopenfilename(parent=self, filetypes=[(mask, mask)])
                if mask else filedialog.askdirectory(parent=self))
        if path:
            var.set(path)

    def start(self, action):
        if self.proc:
            return
        try:
            cfg = dict(action=action, source=self.model.get(), pst=self.pst.get(), exe=self.exe.get(),
                       settings=settings(*(v.get() for v in self.numbers)), persistent=self.persistent.get())
            self.folder, self.proc = launch(cfg, self.dest.get())
        except Exception as exc:
            messagebox.showerror('PEST++ IES', str(exc), parent=self)
            return
        for w in self.locked:
            w.configure(state='disabled')
        self.open_button.configure(state='normal')
        self.stop_button.configure(state='normal')
        self.status.set('Preparing input files…')
        self.progress.set(str(self.folder))
        self.after(200, self.poll)

    def poll(self):
        rc = self.proc.poll()
        state = read_state(self.folder / 'state.json')
        if state:
            self.status.set(state['message'])
        mode = state.get('mode')
        if rc is None:
            if mode:
                p = read_state(self.folder / mode / 'progress.json')
                if p:
                    self.progress.set(f"Completed MODFLOW runs on {mode.upper()} — {p['completed']}")
            self.after(400, self.poll)
            return
        self.proc = None
        self.stop_button.configure(state='disabled')
        for w in self.locked:
            w.configure(state='normal')
        if state.get('status') not in ('checked', 'stopped', 'done', 'error'):
            self.status.set('Process ended unexpectedly. See launcher.log.')
        self.progress.set(str(self.folder))

    def stop(self):
        if self.proc:
            (self.folder / 'stop.request').touch()
            self.stop_button.configure(state='disabled')

    def close(self):
        if self.proc:
            messagebox.showinfo('PEST++ IES', 'Stop the calculation or wait for it to finish.', parent=self)
        else:
            self.destroy()
