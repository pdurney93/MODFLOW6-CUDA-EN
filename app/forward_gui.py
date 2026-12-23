"""Direct simulation dialog. No PEST settings are read or written here."""
from datetime import datetime
import json, os, subprocess, tempfile, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from calibration import APP, PY, ROOT, require
from forward_inputs import simulation
from gpu_control import save


def launch(source,dest,mode):
    src=simulation(source)
    require(dest.strip(),'Select an output folder')
    out=Path(dest).resolve()
    require(not out.is_relative_to(src.parent),'Choose an output folder outside the source model')
    require(mode in ('cpu','gpu'),'Select CPU or GPU')
    out.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(dir=out,prefix=datetime.now().strftime('%Y%m%d_%H%M%S_')+mode+'_'))
    save(folder/'request.json',dict(source=str(src),mode=mode))
    with (folder/'launcher.log').open('wb') as log:
        p=subprocess.Popen([PY,'-E','-s',APP/'forward.py'],cwd=folder,stdin=subprocess.DEVNULL,
                           stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    return folder,p


class Direct(tk.Toplevel):
    def __init__(self,parent,model=''):
        super().__init__(parent)
        self.title('MODFLOW 6   •   Forward simulation')
        self.transient(parent)
        from ui_help import window_icon
        window_icon(self)
        self.geometry('870x'+str(min(590,self.winfo_screenheight()-95)))
        self.minsize(745,510)
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.proc=self.folder=None
        self.source=tk.StringVar(value=model)
        self.dest=tk.StringVar(value=str(ROOT/'forward_runs'))
        self.mode=tk.StringVar(value='gpu')
        self.status=tk.StringVar(value='Select mfsim.nam or a complete simulation folder.')
        self.note=tk.StringVar()
        self.metrics=tk.StringVar(value='Runtime and system load will appear here.')
        self.path=tk.StringVar()
        self.locked=[]
        frame=ttk.Frame(self,padding=(20,14))
        frame.pack(fill='both',expand=True)
        frame.columnconfigure(1,weight=1)
        frame.rowconfigure(9,weight=1)
        def line(row,var,**extra):
            w=ttk.Label(frame,textvariable=var,wraplength=790,anchor='w',justify='left',**extra)
            w.grid(row=row,column=0,columnspan=4,sticky='ew',pady=4)
            w.bind('<Configure>',lambda e:w.configure(wraplength=max(240,e.width-5)))
        ttk.Label(frame,text='MODFLOW 6 forward simulation',font=('Segoe UI',15,'bold')).grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,10))
        for row,(title,var) in enumerate((('Simulation',self.source),('Results',self.dest)),1):
            ttk.Label(frame,text=title).grid(row=row,column=0,sticky='w',padx=(0,10))
            entry=ttk.Entry(frame,textvariable=var)
            entry.grid(row=row,column=1,sticky='ew',pady=4)
            self.locked.append(entry)
        for row,col,title,how in [(1,2,'File…','nam'),(1,3,'Folder…','dir'),(2,2,'Browse…','out')]:
            button=ttk.Button(frame,text=title,command=lambda h=how:self.pick(h))
            button.grid(row=row,column=col,columnspan=2 if row==2 else 1,sticky='ew',padx=(6,0))
            self.locked.append(button)
        modes=ttk.Frame(frame)
        modes.grid(row=3,column=0,columnspan=4,sticky='w',pady=(8,3))
        for key,name in [('cpu','CPU   /   native IMS'),('gpu','GPU   /   CUDA FP64')]:
            w=ttk.Radiobutton(modes,text=name,value=key,variable=self.mode,command=self.explain)
            w.pack(side='left',padx=(0,24))
            self.locked.append(w)
        line(4,self.note)
        self.explain()
        line(5,self.status,style='Title.TLabel')
        self.bar=ttk.Progressbar(frame,maximum=100)
        self.bar.grid(row=6,column=0,columnspan=4,sticky='ew',pady=4)
        line(7,self.metrics)
        line(8,self.path)
        panel=ttk.Frame(frame)
        panel.grid(row=9,column=0,columnspan=4,sticky='nsew',pady=5)
        self.details=tk.Text(panel,wrap='word',height=5,width=52,relief='flat',padx=10,pady=8,
                             font=('Segoe UI',10),foreground='#192f48',state='disabled')
        sc=ttk.Scrollbar(panel,command=self.details.yview)
        sc.pack(side='right',fill='y')
        self.details.configure(yscrollcommand=sc.set)
        self.details.pack(fill='both',expand=True)
        self.show('Each run creates a new folder. OC settings control heads, concentrations and budgets. Source files stay unchanged.')
        controls=ttk.Frame(frame)
        controls.grid(row=10,column=0,columnspan=4,sticky='ew',pady=(8,0))
        self.run=ttk.Button(controls,text='Run simulation',style='Run.TButton',command=self.start)
        self.locked.append(self.run)
        self.cancel=ttk.Button(controls,text='Stop',state='disabled',command=self.stop)
        self.openbtn=ttk.Button(controls,text='Open results',state='disabled',command=self.open_folder)
        self.tracking=ttk.Button(controls,text='Track particles',state='disabled',command=self.track)
        for w in (self.run,self.cancel,self.openbtn,self.tracking):w.pack(side='left',padx=(0,7))
        ttk.Button(controls,text='Close',command=self.close).pack(side='right')
        self.grab_set()
        self.focus_set()

    def explain(self):
        self.note.set('GWF with DIS6 or DISV. For GWF + GWT on DIS6, CUDA is verified separately for each model. PRT is unsupported.'
                      if self.mode.get()=='gpu' else 'Native mf6.exe 6.8.2. One GWF model or a GWF + GWT pair with separate IMS6 solvers. DIS6 and DISV6 are supported.')

    def pick(self,how):
        if how=='nam':
            path=filedialog.askopenfilename(parent=self,filetypes=[('MODFLOW 6','mfsim.nam')])
        else:path=filedialog.askdirectory(parent=self)
        if path:(self.dest if how=='out' else self.source).set(path)

    def show(self,text):
        self.details.configure(state='normal')
        self.details.delete('1.0','end')
        self.details.insert('1.0',text)
        self.details.configure(state='disabled')

    def start(self):
        if self.proc:return
        try:self.folder,self.proc=launch(self.source.get().strip().strip('"'),self.dest.get(),self.mode.get())
        except Exception as exc:
            messagebox.showerror('Forward simulation',str(exc),parent=self)
            return
        self.started=time.monotonic()
        self.tracking.configure(state='disabled')
        self.path.set(str(self.folder))
        for w in self.locked:w.configure(state='disabled')
        for w in (self.cancel,self.openbtn):w.configure(state='normal')
        self.status.set('Preparing simulation')
        self.metrics.set('')
        self.show('Checking model structure and local references.')
        self.bar.configure(mode='indeterminate')
        self.bar.start(20)
        self.poll()

    def poll(self):
        rc=self.proc.poll()
        try:s=json.loads((self.folder/('state.json' if rc is None else 'result.json')).read_text())
        except (OSError,ValueError):s={}
        v=s.get('resources',s.get('sample',{}))
        def pct(k):return '—' if v.get(k) is None else f'{v[k]:.1f}%'
        def gb(k):return '—' if v.get(k) is None else f'{v[k]/1024:.2f} GiB'
        t=s.get('wall_seconds',time.monotonic()-self.started)
        self.metrics.set(f"{t:.3f} s    ·    CPU {pct('cpu')}    ·    GPU {pct('gpu')}    ·    RAM {gb('ram')}    ·    VRAM {gb('vram')}")
        if rc is None:
            tag=''
            step=s.get('step')
            if step:
                tag=f"   ·   step {step['step']}"
                if 'period' in step:tag+=f"   ·   period {step['period']}"
                if step.get('end',0)>0:
                    self.bar.stop()
                    self.bar.configure(mode='determinate',value=min(100,100*step['time']/step['end']))
            if self.cancel.instate(['!disabled']):self.status.set(s.get('message','Preparing')+tag)
            if s.get('models'):
                self.show('\n'.join(f"{m['name']}   ·   {m['kind']}   ·   {m['grid']}" for m in s['models']))
            self.after(200,self.poll)
            return
        self.proc=None
        self.bar.stop()
        ok=s.get('status') in ('done','warning')
        if s.get('tracking_inputs'):self.tracking.configure(state='normal')
        self.bar.configure(mode='determinate',value=100 if ok else 0)
        for w in self.locked:w.configure(state='normal')
        self.cancel.configure(state='disabled')
        msg=s.get('message','Could not start the controller. See launcher.log.')
        self.status.set(msg if len(msg)<146 else 'Review this run. See details below.')
        lines=[] if ok else [msg]
        for name,b in s.get('balances',{}).items():
            value=b['max_abs_pct']
            title='Water balance' if b['kind']=='GWF6' else 'Mass balance'
            lines.append(f"{title} {name}   ·   "+(f"maximum discrepancy {value:.5g} %" if value is not None else 'no OC data'))
        for name,g in s.get('cuda',{}).get('systems',{}).items():
            methods=', '.join(f'{k.upper()} × {n}' for k,n in g['methods'].items())
            lines.append(f"CUDA {name}   ·   solves {g['solves']}   ·   {methods}   ·   max residual {g['max_residual']:.3g}")
        if s.get('ims_csv_disabled'):lines.append('IMS iteration CSVs disabled only in the GPU working copy.')
        if s.get('hardware',{}).get('monitor_note'):lines.append('GPU telemetry unavailable. See result.json.')
        if ok:lines.append('Simulation files are in model. Average system utilization and sampled memory peaks are shown.')
        self.show('\n'.join(lines))

    def track(self):
        from particle_gui import Tracking
        self.tracker=Tracking(self,self.folder)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            (self.folder/'stop.request').touch()
            self.status.set('Stopping the current simulation…')
            self.cancel.configure(state='disabled')

    def close(self):
        if self.proc:messagebox.showinfo('MODFLOW 6','Wait for it to finish or click Stop.',parent=self)
        else:self.destroy()

    def open_folder(self):
        if self.folder and self.folder.is_dir():os.startfile(self.folder)
