"""Tracking launcher for the checked steady-state DIS subset."""
from datetime import datetime
import json,math,os,subprocess,tempfile,time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog,messagebox
from calibration import APP,PY,ROOT,require
from gpu_control import save


def launch(flow,seeds,dest,mode,porosity):
    require(flow and seeds and dest,'Specify a run, release file and output folder')
    flow=Path(flow).resolve()
    if flow.name.lower()=='model' and not (flow/'result.json').exists():flow=flow.parent
    require((flow/'result.json').is_file(),'Select a forward run folder containing result.json')
    seeds=Path(seeds).resolve()
    require(seeds.suffix.lower()=='.csv' and seeds.is_file(),'Select a CSV with x,y,z,time coordinates')
    require(math.isfinite(porosity) and 0<porosity<=1,'Effective porosity must be greater than 0 and at most 1')
    out=Path(dest).resolve()
    require(not out.is_relative_to(flow),'Select a folder outside the GWF run')
    out.mkdir(parents=True,exist_ok=True)
    d=Path(tempfile.mkdtemp(dir=out,prefix=datetime.now().strftime('%Y%m%d_%H%M%S_')+mode+'_'))
    save(d/'request.json',dict(flow=str(flow),seeds=str(seeds),porosity=porosity,mode=mode))
    with (d/'launcher.log').open('wb') as log:
        p=subprocess.Popen([PY,'-E','-s',APP/'particle_run.py'],cwd=d,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    return d,p


class Tracking(tk.Toplevel):
    def __init__(self,parent,flow=None):
        super().__init__(parent)
        self.title('Particle tracking   •   Pathlines')
        self.transient(parent)
        from ui_help import window_icon
        window_icon(self)
        self.grab_set()
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.flow=tk.StringVar(value=str(flow or ''))
        self.seeds=tk.StringVar()
        self.dest=tk.StringVar(value=str(ROOT/'track_runs'))
        self.mode=tk.StringVar(value='gpu')
        self.porosity=tk.StringVar(value='0.25')
        self.status=tk.StringVar(value='Select a forward run folder with result.json and a CSV of release points.')
        self.info=tk.StringVar()
        self.proc=self.folder=None
        self.stopping=False
        body=ttk.Frame(self,padding=(20,16))
        body.pack(fill='both',expand=True)
        body.columnconfigure(1,weight=1)
        ttk.Label(body,text='Particle tracking',font=('Segoe UI',15,'bold')).grid(row=0,column=0,columnspan=3,sticky='w')
        ttk.Label(body,wraplength=725,text='Steady confined DIS6, one step, no weak sinks. Requires a new forward run with GRB, HDS, CBC, SAVE_SATURATION, SAVE_FLOWS and SAVE_SPECIFIC_DISCHARGE.').grid(row=1,column=0,columnspan=3,sticky='w',pady=8)
        self.locked=[]
        for i,(title,v) in enumerate([('GWF run',self.flow),('Release CSV',self.seeds),('Results',self.dest)],2):
            ttk.Label(body,text=title).grid(row=i,column=0,sticky='w',padx=(0,10))
            entry=ttk.Entry(body,textvariable=v,width=60)
            entry.grid(row=i,column=1,sticky='ew',pady=3)
            btn=ttk.Button(body,text='Browse…',command=lambda var=v:self.pick(var))
            btn.grid(row=i,column=2,padx=(8,0))
            self.locked.extend((entry,btn))
        ttk.Label(body,text='CSV header x,y,z,time. Use model length and time units, decimal points and coordinates inside a cell. Each row defines one particle.',wraplength=725).grid(row=5,column=0,columnspan=3,sticky='w',pady=6)
        top=ttk.Frame(body)
        top.grid(row=6,column=0,columnspan=3,sticky='w',pady=6)
        ttk.Label(top,text='Effective porosity').pack(side='left')
        entry=ttk.Entry(top,width=7,textvariable=self.porosity)
        entry.pack(side='left',padx=(8,14))
        self.locked.append(entry)
        for text,mode in [('CPU · MF6 PRT','cpu'),('GPU · experimental','gpu')]:
            b=ttk.Radiobutton(top,text=text,variable=self.mode,value=mode)
            b.pack(side='left',padx=6)
            self.locked.append(b)
        ttk.Label(body,textvariable=self.status,wraplength=725,style='Title.TLabel').grid(row=7,column=0,columnspan=3,sticky='w',pady=5)
        ttk.Label(body,textvariable=self.info,wraplength=725).grid(row=8,column=0,columnspan=3,sticky='w',pady=6)
        action=ttk.Frame(body)
        action.grid(row=9,column=0,columnspan=3,sticky='ew',pady=(10,0))
        self.run=ttk.Button(action,text='Start tracking',command=self.start,style='Run.TButton')
        self.locked.append(self.run)
        self.stop=ttk.Button(action,text='Stop',state='disabled',command=self.halt)
        self.open=ttk.Button(action,text='Open results',state='disabled',command=lambda:os.startfile(self.folder))
        for w in [self.run,self.stop,self.open]:w.pack(side='left',padx=(0,7))
        ttk.Button(action,text='Close',command=self.close).pack(side='right')
        self.focus_set()

    def pick(self,var):
        if var is self.seeds:path=filedialog.askopenfilename(parent=self,filetypes=[('CSV','*.csv')])
        else:path=filedialog.askdirectory(parent=self)
        if path:var.set(path)

    def start(self):
        if self.proc:return
        try:
            self.started=time.perf_counter()
            self.folder,self.proc=launch(self.flow.get().strip(),self.seeds.get().strip(),self.dest.get().strip(),
                                         self.mode.get(),float(self.porosity.get().replace(',','.')))
        except Exception as exc:
            self.status.set(str(exc))
            return
        self.stopping=False
        self.info.set(str(self.folder))
        self.open.configure(state='normal')
        self.stop.configure(state='normal')
        for w in self.locked:w.configure(state='disabled')
        self.poll()

    def halt(self):
        if self.proc and self.proc.poll() is None:
            self.stopping=True
            self.proc.terminate()

    def poll(self):
        rc=self.proc.poll()
        try:s=json.loads((self.folder/('state.json' if rc is None else 'result.json')).read_text())
        except (ValueError,OSError):s={}
        if rc is None:
            self.status.set(f"{time.perf_counter()-self.started:.1f} s   ·   "+s.get('message','Preparing'))
            self.after(150,self.poll)
            return
        self.proc=None
        for w in self.locked:w.configure(state='normal')
        self.stop.configure(state='disabled')
        if self.stopping and s.get('status')!='done':
            s=dict(status='stopped',message='Tracking stopped. Intermediate files have not been checked.')
            save(self.folder/'result.json',s)
            save(self.folder/'state.json',s)
        self.status.set(s.get('message','Process failed. See launcher.log'))
        if s.get('status')=='done':
            v=s['metrics']
            extra=(f"CUDA kernel {v['kernel_s']*1000:.3f} ms   ·   transfers {(v['h2d_s']+v['d2h_s'])*1000:.2f} ms"
                   if 'kernel_s' in v else f"MF6 PRT {v['native_s']:.3f} s")
            self.info.set(f"Total {v['total_s']:.3f} s   ·   {extra}\n{self.folder/'pathlines.csv'}")

    def close(self):
        if self.proc:messagebox.showinfo('Track particles','Wait for tracking to finish or stop it.',parent=self)
        else:
            self.destroy()
            if isinstance(self.master,tk.Toplevel):self.master.grab_set()
