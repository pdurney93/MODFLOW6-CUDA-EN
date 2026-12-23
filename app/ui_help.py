"""Shared window icons and non-modal contextual help for the Windows GUI."""
from pathlib import Path
import ctypes
import sys
import tkinter as tk


def window_icon(window):
    if sys.platform == 'win32':
        window.iconbitmap(str(Path(__file__).with_name('msgeo.ico')))


def application_window():
    if sys.platform == 'win32':
        # Give pythonw-hosted windows a taskbar group of their own before Tk starts.
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                ctypes.c_wchar_p('MSGeo.MODFLOW6.CUDA'))
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    if sys.platform == 'win32':
        icon = str(Path(__file__).with_name('msgeo.ico'))
        root.iconbitmap(default=icon)
        window_icon(root)
    return root


def work_area(widget, x, y):
    if sys.platform == 'win32':
        from ctypes import wintypes as wt
        class MonitorInfo(ctypes.Structure):
            _fields_ = [('size', wt.DWORD), ('monitor', wt.RECT),
                        ('work', wt.RECT), ('flags', wt.DWORD)]
        user = ctypes.windll.user32
        monitor_at = user.MonitorFromPoint
        monitor_at.argtypes = [wt.POINT, wt.DWORD]
        monitor_at.restype = wt.HANDLE
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        handle = monitor_at(wt.POINT(x, y), 2)
        if handle and user.GetMonitorInfoW(wt.HANDLE(handle), ctypes.byref(info)):
            r = info.work
            return r.left, r.top, r.right, r.bottom
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


class Tips:
    """One pending timer and at most one visible hint per window."""
    def __init__(self, window):
        self.parent = window
        self.popup = self.timer = self.owner = None
        self.topics = {}
        for sequence in ('<Unmap>', '<Destroy>', '<FocusOut>', '<Escape>'):
            window.bind(sequence, self.hide, add='+')

    def attach(self, topic, *widgets):
        for widget in widgets:
            self.topics[widget] = topic
            widget.bind('<Enter>', self.schedule, add='+')
            widget.bind('<F1>', self.keyboard, add='+')
            for sequence in ('<Leave>', '<ButtonPress>', '<KeyPress>', '<Unmap>', '<Destroy>'):
                widget.bind(sequence, self.hide, add='+')

    def hide(self, event=None):
        if self.timer is not None:
            self.parent.after_cancel(self.timer)
            self.timer = None
        self.owner = None
        if self.popup is not None:
            tip, self.popup = self.popup, None
            tip.destroy()

    def schedule(self, event):
        self.hide()
        self.owner = event.widget
        self.timer = self.parent.after(450, self.show)

    def keyboard(self, event):
        self.hide()
        self.owner = event.widget
        self.show(keyboard=True)
        return 'break'

    def show(self, keyboard=False):
        self.timer = None
        w = self.owner
        if not w or not w.winfo_viewable():
            return
        if keyboard:
            x, y = w.winfo_rootx(), w.winfo_rooty()
        else:
            x, y = w.winfo_pointerxy()
            if w.winfo_containing(x, y) != w:
                return
        key = self.topics[w]
        title, message = HELP[key() if callable(key) else key]
        left, top, right, bottom = work_area(w, x, y)
        frame = tk.Toplevel(self.parent, bg='#91aab9', takefocus=0)
        self.popup = frame
        frame.withdraw()
        frame.overrideredirect(True)
        frame.attributes('-topmost', True)
        pane = tk.Frame(frame, bg='#ffffff', padx=12, pady=9)
        pane.pack(padx=1, pady=1)
        width = max(160, min(round(w.winfo_fpixels('255p')), right-left-54))
        for text, color, font in ((title, '#006858', ('Segoe UI', 10, 'bold')),
                                  (message, '#192f48', ('Segoe UI', 10))):
            tk.Label(pane, text=text, bg='#ffffff', fg=color, font=font,
                     justify='left', wraplength=width, anchor='w').pack(fill='x')
        frame.update_idletasks()
        if self.popup is not frame:
            return
        fw, fh = frame.winfo_reqwidth(), frame.winfo_reqheight()
        px = max(left+6, min(x+10, right-fw-6))
        py = w.winfo_rooty() + w.winfo_height() + 6
        if py + fh > bottom-6:
            py = max(top+6, w.winfo_rooty()-fh-6)
        frame.geometry(f'+{px}+{py}')
        frame.deiconify()


HELP = {
    'model': ('Forward model',
        'Select mfsim.nam from the MODFLOW 6 simulation folder. For a run without PEST, use Forward simulation in the top bar.'),
    'pst': ('PEST control file',
        'The .pst file defines parameters, observations and the model command. Loading it fills the parameter table and resets permission to run scripts.'),
    'output': ('Calibration results',
        'Choose a folder outside the model directory. Each run creates a new folder with logs, results and working copies for the agents. Allow enough disk space for all copies.'),
    'iterations': ('Maximum iterations',
        'Upper limit on PEST_HP calibration iterations (NOPTMAX). Enter at least 1. One iteration may require many model runs. PEST_HP can stop earlier if it converges.'),
    'agents': ('PEST agents',
        'Each agent runs one model variant at a time in its own working copy. Enter at least 1. More agents require more RAM and disk space. The GPU limit controls how many can use the GPU at once.'),
    'processes': ('GPU processes',
        'Number of agents allowed to run separate GPU solves at once. Set a value from 1 to the number of PEST agents. Other agents wait for a free slot. Reduce this value if video memory is low.'),
    'slots': ('GPU task limit',
        'How many model runs can feed the shared CUDA solver at once. Set 1 to the number of PEST agents. Concurrent batch capacity is the number of streams times the batch size.'),
    'trials': ('Trial parameter sets',
        'PEST_HP tests alternative parameter updates when choosing a step. Use 0 for automatic selection or 3–16 for a fixed trial count. This setting does not set the number of Jacobian columns or agents.'),
    'trust': ('Run a local BAT or CMD',
        'Check this only after reviewing the script named in the PST. Its commands run in working copies with your Windows permissions and can affect other files. Leave unchecked for a direct mf6.exe command.'),
    'batch': ('Batch mode for DIS6',
        'A shared CUDA process groups linear systems from different agents into batches. Use this for structured DIS6 grids. Leave it off for DISV. Enables CUDA streams, batch size and wait time settings.'),
    'lanes': ('CUDA streams',
        'In DIS6 batch mode, 1–10 streams allow several batches to run concurrently. For example, 2 streams with 5 systems each can process up to 10 systems at once. More streams can use more video memory.'),
    'width': ('Matrices per batch',
        'Maximum number of linear systems in one batch on one CUDA stream. Enter at least 1. Larger batches need more memory. A batch can start before it fills when the wait time expires.'),
    'wait': ('Batch wait in seconds',
        'After the first task arrives, the solver waits for more tasks to fill this batch. A full batch starts immediately. Enter 0 to start without an extra wait, or a value below 60 seconds. The initial baseline has a separate wait.'),
    'standby': ('Add standby agents',
        'Sets both the agent count and the GPU task limit to twice the number of streams times the batch size. Extra agents can prepare the next batch. This increases RAM and disk use.'),
    'compact': ('Shorter listing files',
        'Reduces listing output during batched runs. Leave unchecked if a script or an INS file reads input tables from an LST file.'),
    'adjust': ('Adjust this parameter',
        'Select a row in the parameter table. Check to let PEST_HP vary this parameter within its bounds. Uncheck to keep its start value fixed. At least one parameter must be adjustable.'),
    'start': ('Initial value',
        'Value of the selected parameter for the baseline run, before PEST_HP changes it. Enter a value between the lower and upper bounds, including either bound. For a log parameter it must be positive.'),
    'min': ('Lower bound',
        'Lowest allowed value of this parameter. It must not exceed the start value and must be below the maximum for an adjustable parameter. Log parameters need a positive lower bound.'),
    'max': ('Upper bound',
        'Highest allowed value of this parameter. It must be at least the start value and greater than the minimum for an adjustable parameter.'),
    'system': ('System test',
        'Uses two temporary synthetic DIS6 grids to estimate a starting configuration for this computer. Check the result on the selected model before a long run.'),
    'model_test': ('Selected model',
        'Uses a temporary copy of the model and PST from the main window to compare short Jacobian runs. Choose both files before opening this window. No calibration iterations are performed.'),
    'count': ('Parameters per test',
        'Maximum number of adjustable parameters used for the short Jacobian in each test. Enter 2–48. For your model, the test uses at most the number selected in the table. More parameters generally mean more model runs.'),
    'minutes': ('Time limit in minutes',
        'Time budget for the entire tuning session, including repeat tests. Enter 1–60 minutes. If time runs out before enough tests finish, there may be no recommendation. This does not limit the calibration itself.'),
}
