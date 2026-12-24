import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from calibration import *
from session_control import Session,confirm_stop
from gpu_control import control,pause_seconds
from tempfile import mkdtemp
from datetime import datetime
from ui_help import Tips, application_window, window_icon

root=application_window()
tips=Tips(root)
root.title('PEST GPU   •   MODFLOW 6   |   EN')
root.geometry(str(min(1080,root.winfo_screenwidth()-32))+'x'+str(min(770,root.winfo_screenheight()-95)))
root.minsize(900,620)
root.configure(bg='#eff3f8')
style=ttk.Style()
style.theme_use('clam')
style.configure('.',font=('Segoe UI',10),background='#eff3f8',foreground='#192f48')
style.configure('TButton',padding=(12,7),background='#dce6f3',borderwidth=0)
style.configure('Run.TButton',background='#006858',foreground='white',font=('Segoe UI',11,'bold'))
style.map('Run.TButton',background=[('disabled','#8195a9'),('active','#005548')])
style.configure('Title.TLabel',font=('Segoe UI',11,'bold'))
style.configure('TEntry',padding=5)
style.configure('TSpinbox',padding=5)
style.configure('Treeview',rowheight=30,background='white',fieldbackground='white')
style.configure('Treeview.Heading',font=('Segoe UI',10,'bold'),padding=5)
style.map('Treeview',background=[('selected','#d8eeff')],foreground=[('selected','#163a58')])
banner=tk.Frame(root,bg='#122942')
banner.pack(fill='x')
brand=tk.Frame(banner,bg='#122942')
brand.pack(side='left',padx=18,pady=3)
tk.Label(brand,text='PEST GPU',font=('Segoe UI',16,'bold'),fg='white',bg='#122942').pack()

def license_dialog():
    from tkinter.scrolledtext import ScrolledText
    window=tk.Toplevel(root)
    window.title('License · GPL-3.0-only')
    window.transient(root)
    window_icon(window)
    window.geometry(f'{min(root.winfo_screenwidth()-48,850)}x{min(root.winfo_screenheight()-100,670)}')
    window.bind('<Escape>',lambda _:window.destroy())
    book=ttk.Notebook(window)
    book.pack(fill='both',expand=True,padx=10,pady=10)
    pages=[('License notice',ROOT/'LICENSING.md'),('GNU GPL v3',ROOT/'LICENSE'),
           ('Third-party notices',ROOT/'docs/THIRD_PARTY.md')]
    for title,path in pages:
        frame=ttk.Frame(book)
        book.add(frame,text=title)
        body=ScrolledText(frame,wrap='word',font=('Segoe UI',11),padx=14,pady=12,relief='flat')
        body.pack(fill='both',expand=True)
        try:
            content=path.read_text(encoding='utf-8')
        except OSError as exc:
            content=str(exc)
        body.insert('1.0',content)
        body.configure(state='disabled')
    return window

license_button=tk.Button(brand,text='GPL-3.0-only',command=license_dialog,font=('Segoe UI',9,'underline'),
                         fg='#95edd9',bg='#122942',activebackground='#122942',activeforeground='white',
                         borderwidth=0,padx=0,pady=0,relief='flat',cursor='hand2')
license_button.pack()
main=ttk.Frame(root,padding=(22,10))
main.pack(fill='both',expand=True)
main.columnconfigure(1,weight=1)
main.rowconfigure(6,weight=1)
model,pst,dest=[tk.StringVar() for _ in range(3)]
dest.set(str(ROOT/'runs'))
trust=tk.BooleanVar()
batch=tk.BooleanVar()
batch_lanes=tk.StringVar(value='2')
compact_listing=tk.BooleanVar()
batch_size=tk.StringVar(value='5')
batch_wait=tk.StringVar(value='0.15')
vars_=[tk.StringVar(value=v) for v in ('1','6','6','0')]
status=tk.StringVar(value='Select mfsim.nam and a PEST control file (.pst)')
detail=tk.StringVar(value='Working copies will be created in a separate folder.')
source=tk.StringVar(value='PST parameters')
proc=None
folder=None
ctl=None
params=[]
cancelled=False
controls=[]
def error(e):messagebox.showerror('PEST GPU',str(e),parent=root)
def load(path):
    global ctl,params
    obj=Control(path)
    ctl=obj
    pst.set(str(path))
    trust.set(False)
    trial=re.search(r'UPTESTMIN\s*=\s*(\d+)',obj.lines[5],re.I)
    vars_[3].set(trial[1] if trial else '0')
    vars_[0].set(str(max(1,obj.iterations)))
    params=[[p[0],p[1].lower()!='fixed',*p[3:6]] for p in obj.params]
    source.set(f'{obj.mode}     Parameters: {len(params)}     Command: {obj.command[:60]}')
    tree.delete(*tree.get_children())
    for i in range(len(params)):refresh(i)
    if params:
        tree.selection_set('0')
        select()
    if (Path(path).parent/'mfsim.nam').exists():model.set(str(Path(path).parent/'mfsim.nam'))
    status.set('PST loaded. Review the parameters and start calibration.')
def choose(i):
    try:
        if i==2:
            path=filedialog.askdirectory()
            if path:dest.set(path)
        else:
            path=filedialog.askopenfilename(filetypes=[('MODFLOW 6','mfsim.nam')] if not i else [('PEST','*.pst')])
            if not path:return
            trust.set(False)
            if i:load(path)
            else:
                model.set(path)
                files=list(Path(path).parent.glob('*.pst'))
                if len(files)==1 and not pst.get():load(files[0])
    except Exception as e:error(e)
for i,(title,var) in enumerate(zip(['Model','PST file','Results'],[model,pst,dest])):
    label=ttk.Label(main,text=title,width=14)
    label.grid(row=i,column=0,sticky='w')
    entry=ttk.Entry(main,textvariable=var,state='readonly')
    entry.grid(row=i,column=1,sticky='ew',padx=(0,8))
    b=ttk.Button(main,text='Browse…',command=lambda i=i: choose(i))
    b.grid(row=i,column=2,sticky='ew',pady=2)
    tips.attach(('model','pst','output')[i],label,entry,b)
    controls.append(b)
settings=ttk.Frame(main)
settings.grid(row=3,column=0,columnspan=3,sticky='ew',pady=(9,5))
for i,(title,v) in enumerate(zip(['Max. iterations','PEST agents','GPU processes','Trials per step (0 = auto)'],vars_)):
    settings.columnconfigure(i,weight=1)
    label=ttk.Label(settings,text=title)
    label.grid(row=0,column=i,sticky='w')
    if i==2:gpu_label=label
    upper=(9999,float('inf'),float('inf'),16)[i]
    b=(ttk.Spinbox(settings,values=(0,*range(3,17)),textvariable=v,width=10) if i==3 else ttk.Spinbox(settings,from_=1,to=upper,textvariable=v,width=10))
    b.grid(row=1,column=i,sticky='ew',padx=(0,9))
    tips.attach(('iterations','agents',lambda:'slots' if batch.get() else 'processes','trials')[i],label,b)
    controls.append(b)
b=ttk.Checkbutton(main,text='I trust the local BAT/CMD in the PST and allow its commands to run in working copies',variable=trust)
b.grid(row=4,column=0,columnspan=3,sticky='w',pady=4)
tips.attach('trust',b)
controls.append(b)
b=ttk.Checkbutton(settings,text='Batch GPU (DIS6)',variable=batch)
b.grid(row=1,column=4,sticky='w')
tips.attach('batch',b)
controls.append(b)
lane_box=ttk.Frame(settings)
lane_box.grid(row=0,column=4,sticky='w')
lane_label=ttk.Label(lane_box,text='CUDA streams')
lane_label.pack(side='left')
async_box=ttk.Spinbox(lane_box,width=3,from_=1,to=10,textvariable=batch_lanes)
async_box.pack(side='left',padx=(5,0))
tips.attach('lanes',lane_label,async_box)
controls.append(async_box)
def lane_count():
    require(batch_lanes.get().isdecimal(),'Enter 1 to 10 CUDA streams')
    return streams(dict(batch_lanes=int(batch_lanes.get())))
def reserve_batches():
    if not batch_size.get().isdecimal() or int(batch_size.get()) < 1:
        return error('Enter a batch size of at least 1')
    try:simultaneous=int(batch_size.get())*lane_count()
    except ValueError as exc:return error(exc)
    target=2*simultaneous
    vars_[1].set(str(target))
    vars_[2].set(str(target))
    detail.set(f'Up to {simultaneous} active models and {simultaneous} on standby. '
               f'Requires {target} working copies and extra RAM.')
extra=ttk.Frame(settings)
extra.grid(row=2,column=0,columnspan=7,sticky='w',pady=(5,0))
reserve=ttk.Button(extra,text='Add standby agents',command=reserve_batches)
reserve.pack(side='left')
compact_box=ttk.Checkbutton(extra,text='Shorten LST if scripts and INS files do not read input tables',
                            variable=compact_listing)
compact_box.pack(side='left',padx=10)
tips.attach('standby',reserve)
tips.attach('compact',compact_box)
controls.extend([reserve,compact_box])
def sync_async_state(*_):
    for widget in (async_box,reserve,compact_box):
        widget.configure(state='normal' if batch.get() else 'disabled')
batch.trace_add('write',sync_async_state)
sync_async_state()
batch.trace_add('write',lambda *_:gpu_label.config(text='GPU task limit' if batch.get() else 'GPU processes'))
width_label=ttk.Label(settings,text='Batch size')
width_label.grid(row=0,column=5,sticky='w')
b=ttk.Spinbox(settings,from_=1,to=float('inf'),width=6,textvariable=batch_size)
b.grid(row=1,column=5,sticky='ew')
tips.attach('width',width_label,b)
controls.append(b)
wait_label=ttk.Label(settings,text='Wait, s')
wait_label.grid(row=0,column=6,sticky='w',padx=(7,0))
b=ttk.Entry(settings,width=6,textvariable=batch_wait)
b.grid(row=1,column=6,sticky='ew',padx=(7,0))
tips.attach('wait',wait_label,b)
controls.append(b)
ttk.Label(main,textvariable=source,style='Title.TLabel').grid(row=5,column=0,columnspan=3,sticky='w',pady=4)
grid=ttk.Frame(main)
grid.grid(row=6,column=0,columnspan=3,sticky='nsew')
tree=ttk.Treeview(grid,columns=('name','active','start','low','high'),show='headings',height=4,selectmode='browse')
scroll=ttk.Scrollbar(grid,command=tree.yview)
tree.configure(yscrollcommand=scroll.set)
scroll.pack(side='right',fill='y')
tree.pack(fill='both',expand=True)
for key,title in zip(tree['columns'],['Parameter','Adjust','Initial','Minimum','Maximum']):
    tree.column(key,width=120,anchor='center')
    tree.heading(key,text=title)
edit=ttk.Frame(main)
edit.grid(row=7,column=0,columnspan=3,sticky='ew',pady=6)
active=tk.BooleanVar()
fields=[tk.StringVar() for _ in range(3)]
def refresh(i):
    name,on,*rest=params[i]
    values=[name,'Yes' if on else 'Fixed',*rest]
    if tree.exists(str(i)):tree.item(str(i),values=values)
    else:tree.insert('','end',iid=str(i),values=values)
def update(*args):
    if not tree.selection():return
    i=int(tree.selection()[0])
    params[i][1:]=[active.get(),*[v.get().strip().replace(',','.') for v in fields]]
    refresh(i)
# Populate the editor without writing partially loaded values back into the table.
def select(event=None):
    if not tree.selection():return
    row=params[int(tree.selection()[0])].copy()
    active.set(row[1])
    for v,x in zip(fields,row[2:]):v.set(x)
tree.bind('<<TreeviewSelect>>',select)
b=ttk.Checkbutton(edit,text='Adjust',variable=active,command=update)
b.pack(side='left')
tips.attach('adjust',b)
controls.append(b)
for topic,title,v in zip(('start','min','max'),['Start','Min.','Max.'],fields):
    label=ttk.Label(edit,text=title)
    label.pack(side='left',padx=(12,5))
    b=ttk.Entry(edit,width=13,textvariable=v)
    b.pack(side='left',fill='x',expand=True)
    tips.attach(topic,label,b)
    controls.append(b)
    v.trace_add('write',update)
bottom=ttk.Frame(main)
bottom.grid(row=8,column=0,columnspan=3,sticky='ew',pady=(6,6))
def start(check=False):
    global proc,folder,started,cancelled,checking
    try:
        require(ctl and model.get(),'Select a model and a PST file')
        n,a,g,t=[int(v.get()) for v in vars_]
        c=dict(model=model.get(),pst=pst.get(),iterations=n,agents=a,slots=g,trials=t,params=params,check=check,trusted=trust.get())
        c['batch']=batch.get()
        if c['batch']:
            c['batch_lanes']=lane_count()
            c['async_batches']=c['batch_lanes']>1
            c['compact_listing']=compact_listing.get()
            require(batch_size.get().isdecimal() and int(batch_size.get())>=1,'Enter at least one matrix per batch')
            c['batch_size']=int(batch_size.get())
            c['long_batch']=g > c['batch_lanes']*c['batch_size']
            c['batch_wait']=float(batch_wait.get().replace(',','.'))
            require(math.isfinite(c['batch_wait']) and 0<=c['batch_wait']<60,'Batch wait must be at least 0 and less than 60 seconds')
        ctl.render(c)
        require(not ctl.script or trust.get(),'Review the BAT/CMD first and select the trust checkbox.')
        out=Path(dest.get())
        require(not out.is_relative_to(Path(model.get()).parent),'Select an output folder outside the model directory')
        out.mkdir(parents=True,exist_ok=True)
        folder=Path(mkdtemp(dir=out,prefix=datetime.now().strftime('%Y%m%d_%H%M%S_')))
        (folder/'settings.json').write_text(json.dumps(c,indent=2))
        started=time.time()
        cancelled=False
        checking=check
        with (folder/'launcher.log').open('wb') as log:
            proc=subprocess.Popen([PY,'-E','-s',APP/'calibration.py'],cwd=folder,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        for w in controls:w.configure(state='disabled')
        stop.configure(state='normal')
        openbtn.configure(state='normal')
        monitorbtn.configure(state='disabled' if check else 'normal')
        poll()
    except Exception as e:error(e)
def halt():
    global cancelled
    if proc and proc.poll() is None and (folder/'endpoint.json').exists():
        if confirm_stop(folder,root):stop.configure(state='disabled')
        return
    if proc and proc.poll() is None and messagebox.askyesno('Stop','Stop this run and all its agents?'):
        cancelled=True
        proc.terminate()
def read(f):
    try:return f.read_text(encoding='utf-8',errors='replace')
    except OSError:return ''
def poll():
    global proc
    rc=proc.poll()
    m=folder/'manager'
    log=read(m/'fit.rmr')
    it=re.findall(r'OPTIMISATION ITERATION NO\.\s*(\d+)',log)
    total=sum(len(read(f).splitlines()) for f in folder.glob('*/history.jsonl'))
    states={f.parent:read(f).strip() for f in folder.glob('*/state.txt')}
    running=[f for f,state in states.items() if state=='running']
    queue=list(states.values()).count('queued')
    if batch.get():
        phases=[read(f/'batch_phase.txt').strip() for f in running]
        ready=phases.count('ready')
        preparing=phases.count('preparing')
        jobs=f'In batches {len(phases)-ready-preparing}   •   First solve {ready}   •   Preparing {preparing}'
    else:jobs=f'GPU {len(running)}'
    limits=control(folder,{})
    sec=max(0,int(time.time()-started-pause_seconds(folder,limits)))
    stage='Checking' if not log else 'Iteration '+(it[-1] if it else '0')
    if it:stage+=' / '+('Jacobian' if log.rfind('Calculating Jacobian')>log.rfind('Testing parameter upgrades') else 'Adjust')
    if log:
        rec=read(m/'fit.rec')
        phi=re.findall(r'Starting phi for this iteration:\s*([0-9.E+-]+)',rec)
        if phi:stage+='   Φ '+phi[-1]
    status.set(f'{stage}   •   {sec//60:02}:{sec%60:02}   •   Runs {total}   •   {jobs}   •   Queued {queue}')
    detail.set(str(folder))
    if rc is None:
        if limits.get('slots')==0:
            status.set('Paused. Open GPU monitor to resume.')
        if (folder/'stop.request').exists():
            stop.configure(state='disabled')
            status.set('Stopping calibration…')
        root.after(800,poll)
        return
    proc=None
    for w in controls:w.configure(state='normal')
    sync_async_state()
    stop.configure(state='disabled')
    monitorbtn.configure(state='disabled')
    if cancelled or (folder/'stop.request').exists():status.set('Stopped. Working files saved.')
    elif rc:
        status.set('Startup failed. See launcher.log and the agent folder.')
        error(read(folder/'failure.txt')[:950] or read(folder/'launcher.log')[-950:])
    elif checking:status.set('Checks passed. PESTCHEK and CUDA are available. The model has not run.')
    else:
        status.set(f'Finished in {sec//60} min {sec%60} s. Runs: {total}. Parameters saved in manager/fit.par')
        detail.set('   ·   '.join(' = '.join(l.split()[:2]) for l in read(m/'fit.par').splitlines()[1:5])[:110])
        if (folder/'excel_error.txt').exists():
            detail.set('Excel file not updated. Close the workbook and run Results.cmd. See excel_error.txt.')
def close():
    if ies_window is not None and ies_window.winfo_exists():
        ies_window.close()
        return
    if tracker is not None and tracker.winfo_exists():
        tracker.close()
        return
    if exporter is not None and exporter.winfo_exists():
        exporter.close()
        return
    if direct is not None and direct.winfo_exists():
        direct.close()
        return
    if tuner is not None and tuner.winfo_exists():
        tuner.close()
        return
    if proc and not isinstance(proc,Session):messagebox.showinfo('PEST GPU','Stop the run or wait for it to finish first.')
    else:root.destroy()
tuner=None
direct=None
exporter=None
tracker=None
ies_window=None
def ies_dialog():
    global ies_window
    if proc:return
    if ies_window is not None and ies_window.winfo_exists():
        ies_window.lift()
        return
    try:
        from ies_gui import IES
        ies_window=IES(root,model.get(),pst.get(),dest.get())
    except Exception as exc:error(exc)
def tracking_dialog():
    global tracker
    if proc:return
    try:
        from particle_gui import Tracking
        tracker=Tracking(root)
    except Exception as e:error(e)
def export_dialog():
    global exporter
    if proc:return
    try:
        from export_gui import Export
        exporter=Export(root,folder,model.get(),pst.get(),forward_dialog)
    except Exception as e:error(e)
def forward_dialog(selected=None):
    global direct
    if proc:return
    if direct is not None and direct.winfo_exists():
        direct.lift()
        return
    try:
        from forward_gui import Direct
        direct=Direct(root,selected or model.get())
    except Exception as e:error(e)
def apply_tuning(c,mode):
    if c['batch'] and model.get():
        require(grid_engine(Path(model.get()))=='torch-graph','A DIS6 profile cannot be used for DISV. Tune the selected model.')
    require(1<=c['slots']<=c['agents']<=48 and 1<=c['batch_size']<=8,'Invalid profile')
    n=streams(c)
    vars_[1].set(str(c['agents']))
    vars_[2].set(str(c['slots']))
    batch.set(c['batch'])
    if c['batch']:
        batch_lanes.set(str(n))
        batch_size.set(str(c['batch_size']))
        batch_wait.set(str(c['batch_wait']))
    status.set('Tuning settings applied. Calibration has not started.')
    detail.set('The system test gives an estimate. Refine settings on your model.' if mode=='system'
               else 'Short Jacobian profile. Check settings before calibration.')
def tune():
    global tuner
    if proc:return
    if tuner is not None and tuner.winfo_exists():
        tuner.lift()
        return
    try:
        from tune_gui import Tuner
        selected=None
        if ctl and model.get():
            selected=dict(model=model.get(),pst=pst.get(),params=[r[:] for r in params],
                          trusted=trust.get(),compact_listing=compact_listing.get())
        tuner=Tuner(root,selected,apply_tuning)
    except Exception as e:error(e)
autobutton=ttk.Button(banner,text='Auto-tune…',command=tune)
autobutton.pack(side='right',padx=(8,14))
controls.append(autobutton)
forward_btn=ttk.Button(banner,text='Forward simulation…',command=forward_dialog)
forward_btn.pack(side='right')
controls.append(forward_btn)
ies_btn=ttk.Button(banner,text='PEST++ IES…',command=ies_dialog)
ies_btn.pack(side='right',padx=(0,8))
controls.append(ies_btn)
export_btn=ttk.Button(banner,text='Export calibrated model',command=export_dialog)
export_btn.pack(side='right',padx=(0,8))
controls.append(export_btn)
tracking_btn=ttk.Button(banner,text='Particle tracking',command=tracking_dialog)
tracking_btn.pack(side='right')
controls.append(tracking_btn)
run=ttk.Button(bottom,text='Start calibration',style='Run.TButton',command=start)
checkbtn=ttk.Button(bottom,text='Check',command=lambda:start(True))
controls.extend([run,checkbtn])
stop=ttk.Button(bottom,text='Stop',state='disabled',command=halt)
openbtn=ttk.Button(bottom,text='Open results',state='disabled',command=lambda:os.startfile(folder))
def show_monitor():
    if proc and proc.poll() is None:
        subprocess.Popen([PY.with_name('pythonw.exe'),'-E','-s',APP/'live.py',folder,str(proc.pid)],cwd=folder)
monitorbtn=ttk.Button(bottom,text='GPU monitor',command=show_monitor,state='disabled')
for b in (run,checkbtn,stop,monitorbtn,openbtn):b.pack(side='left',padx=(0,8))
ttk.Label(main,textvariable=status,style='Title.TLabel',wraplength=780).grid(row=9,column=0,columnspan=3,sticky='w',pady=4)
ttk.Label(main,textvariable=detail,wraplength=780).grid(row=10,column=0,columnspan=3,sticky='w')
root.protocol('WM_DELETE_WINDOW',close)
def reconnect(d):
    global folder,proc,params,started,checking
    session=Session(d)
    c=json.loads((d/'settings.json').read_text())
    load(Path(c['pst']))
    params=c['params']
    for i in range(len(params)):refresh(i)
    select()
    model.set(c['model'])
    dest.set(str(d.parent))
    limits=json.loads(read(d/'gpu_limit.json') or '{}')
    if 'resume_slots' in limits:limits['slots']=limits['resume_slots']
    batch.set(c.get('batch',False))
    batch_lanes.set(str(streams(c)))
    compact_listing.set((d/'compact_listing.json').is_file() or c.get('compact_listing',False))
    batch_size.set(str(c.get('batch_size',5)))
    wait_cfg=json.loads(read(d/'batch_config.json') or '{}')
    batch_wait.set(str(wait_cfg.get('batch_wait',c.get('batch_wait',.15))))
    for var,k in zip(vars_,('iterations','agents','slots','trials')):var.set(limits.get(k,c[k]))
    trust.set(c['trusted'])
    folder,proc,started,checking=d,session,(d/'settings.json').stat().st_mtime,False
    for w in controls:w.configure(state='disabled')
    for w in (stop,openbtn,monitorbtn):w.configure(state='normal')
    poll()
if __name__=='__main__':
    if sys.argv[1:2]==['--attach']:
        try:reconnect(Path(sys.argv[2]).resolve())
        except Exception as e:error(e)
    elif len(sys.argv)>1:
        try:load(Path(sys.argv[1]).resolve())
        except Exception as e:error(e)
    else:
        for ep in sorted((ROOT/'runs').glob('*/endpoint.json'),key=lambda p:p.stat().st_mtime,reverse=True):
            try:reconnect(ep.parent)
            except Exception:continue
            break
    root.mainloop()
