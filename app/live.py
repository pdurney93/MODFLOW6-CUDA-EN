from pathlib import Path
from forecast import forecast
from ui_help import application_window
import tkinter as tk
from tkinter import ttk,messagebox
from gpu_control import request,control,set_paused,pause_seconds
from session_control import confirm_stop
import subprocess,threading
import time,sys,json,re,os,ctypes
base=Path(__file__).resolve().parent.parent/'runs'
d=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else max((p.parent.parent for p in base.glob('*/manager/fit.rmr')),key=lambda p:p.name)
m=d/'manager'
settings=json.loads((d/'settings.json').read_text())
def read(path):
    try:return path.read_text(errors='replace')
    except OSError:return ''
def duration(s):
    h,r=divmod(int(s),3600)
    return f'{h:02}:{r//60:02}:{r%60:02}'
initial=control(d,settings)
n=initial['agents']
started=(d/'settings.json').stat().st_mtime
previous=json.loads(read(d/'previous.json') or '{}')
owner=None
if len(sys.argv)>2:
    import win32api,win32event
    try:owner=win32api.OpenProcess(0x100000,False,int(sys.argv[2]))
    except win32api.error:owner=False
root=application_window()
lanes=settings.get('batch_lanes',2 if settings.get('async_batches') else 1)
mode_name=f'   •   Async ×{lanes}' if lanes>1 else ''
root.title('PEST GPU   |   '+Path(settings['pst']).stem+mode_name+'   •   Calibration progress')
height=min(445+min(n,10)*42,root.winfo_screenheight()-95)
root.geometry(f'910x{height}')
root.configure(bg='#f0f5fa')
style=ttk.Style()
style.theme_use('clam')
style.configure('Horizontal.TProgressbar',background='#117f71',troughcolor='#dae6ef',borderwidth=0)
def label(parent,text='',size=11,bold=False,color='#19334a'):
    return tk.Label(parent,text=text,bg=parent['bg'],fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),anchor='w')
head=tk.Frame(root,bg='#102940')
head.pack(fill='x')
label(head,Path(settings['pst']).stem+'    /    PEST GPU'+mode_name,16,True,'white').pack(side='left',padx=22,pady=14)
memory=label(head,'GPU memory…',11,True,'#b7dbfa')
memory.pack(side='right',padx=22)
panel=tk.Frame(root,bg=root['bg'])
panel.pack(fill='both',expand=True,padx=22,pady=12)
tools=tk.Frame(panel,bg=panel['bg'])
tools.pack(fill='x',pady=(0,5))
label(tools,'GPU tasks' if settings.get('batch') else 'GPU processes',11,True).pack(side='left')
target_var=tk.StringVar(value=str(initial.get('resume_slots',initial['slots'])))
spin=ttk.Spinbox(tools,from_=1,to=float('inf'),width=6,textvariable=target_var,font=('Segoe UI',12))
spin.pack(side='left',padx=9)
def apply_limit():
    try:
        request(d,int(target_var.get()))
        feedback.config(text='Change accepted')
    except Exception as e:messagebox.showerror('GPU limit',str(e),parent=root)
button=ttk.Button(tools,text='Apply',command=apply_limit)
button.pack(side='left')
def halt():
    if confirm_stop(d,root):stopbtn.configure(state='disabled')
stopbtn=ttk.Button(tools,text='Stop',command=halt)
stopbtn.pack(side='right')
def toggle_pause():
    try:
        set_paused(d,control(d,settings)['slots']>0)
        pausebtn.configure(state='disabled')
    except Exception as e:messagebox.showerror('Pause',str(e),parent=root)
pausebtn=ttk.Button(tools,text='Pause',command=toggle_pause)
pausebtn.pack(side='right',padx=5)
feedback=label(tools,size=10,color='#155d70')
feedback.pack(side='left',padx=12)
mode=f'CUDA streams: {lanes}' if lanes>1 else 'Single batch'
hint=(f"One CUDA process. {mode}. Up to {settings.get('batch_size',5)} matrices per batch. The task limit includes queued jobs."
      if settings.get('batch') else 'Minimum 1. Lowering the limit lets active runs finish normally.')
label(panel,hint,10,color='#496277').pack(fill='x',pady=(0,8))
vram='Updating…'
def cpu_ticks():
    counters=[ctypes.c_ulonglong() for _ in range(3)]
    if ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(c) for c in counters)):
        idle,kernel,user=(c.value for c in counters)
        return idle,kernel+user
def sample():
    global vram
    previous=cpu_ticks()
    while True:
        ticks=cpu_ticks()
        cpu=''
        if previous and ticks and ticks[1]>previous[1]:
            load=100*(1-(ticks[0]-previous[0])/(ticks[1]-previous[1]))
            cpu=f'CPU {load:.0f}%   •   '
        previous=ticks
        try:
            out=subprocess.check_output(['nvidia-smi','-i','0','--query-gpu=memory.free,memory.total,utilization.gpu','--format=csv,noheader,nounits'],creationflags=subprocess.CREATE_NO_WINDOW,timeout=4,text=True)
            free,capacity,load=out.strip().split(',')
            vram=cpu+f'GPU {load.strip()}%   •   {int(free)/1024:.2f} of {int(capacity)/1024:.2f} GiB free'.replace('.',',')
        except Exception:vram=cpu+'GPU memory unavailable'
        time.sleep(2)
threading.Thread(target=sample,daemon=True).start()
def refresh_memory():
    memory.config(text=vram)
    root.after(1000,refresh_memory)
refresh_memory()
overall=label(panel,size=14,bold=True,color='#116757')
overall.pack(fill='x')
overallbar=ttk.Progressbar(panel,maximum=100)
overallbar.pack(fill='x',pady=(6,10))
summary=label(panel,size=12,bold=True)
summary.pack(fill='x')
bar=ttk.Progressbar(panel)
bar.pack(fill='x',pady=8)
info=label(panel)
info.pack(fill='x')
eta=label(panel,color='#166b63')
eta.pack(fill='x',pady=4)
rows=[]
area=tk.Frame(panel,bg=panel['bg'])
canvas=tk.Canvas(area,highlightthickness=0,bg=panel['bg'])
scroll=ttk.Scrollbar(area,orient='vertical',command=canvas.yview)
scroll.pack(side='right',fill='y')
canvas.configure(yscrollcommand=scroll.set)
canvas.pack(side='left',fill='both',expand=True)
table=tk.Frame(canvas,bg=panel['bg'])
win=canvas.create_window(0,0,anchor='nw',window=table)
canvas.bind('<Configure>',lambda e:canvas.itemconfigure(win,width=e.width))
table.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
root.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'))
def add_row(i):
    row=tk.Frame(table,bg='white',height=36)
    row.pack(fill='x',pady=2)
    row.pack_propagate(False)
    label(row,f'Agent {i:02}',11,True).pack(side='left',padx=10)
    state=label(row)
    state.config(width=18)
    state.pack(side='left')
    cnt=label(row)
    cnt.config(width=14)
    cnt.pack(side='right')
    period=label(row)
    period.config(width=16)
    period.pack(side='right',padx=8)
    b=ttk.Progressbar(row,maximum=1)
    b.pack(side='left',fill='x',expand=True,padx=8)
    rows.append((d/f'agent_{i:02}',state,b,period,cnt))
footer=label(panel,size=10)
footer.pack(side='bottom',anchor='w')
ttk.Button(panel,text='Open run folder',command=lambda:os.startfile(d)).pack(anchor='w',pady=8)
area.pack(fill='both',expand=True)
def tick():
    cfg=control(d,settings)
    settings['agents']=cfg['agents']
    while len(rows)<cfg['agents']:add_row(len(rows)+1)

    log=read(m/'fit.rmr')
    current=log.split('OPTIMISATION ITERATION NO.')[-1]
    iterations=re.findall(r'OPTIMISATION ITERATION NO\.\s*(\d+)',log)
    iteration=iterations[-1] if iterations else '0'
    match=re.search(r'Calculating Jacobian matrix: running model\s+(\d+)',current)
    target=int(match[1]) if match else 1
    done=len(re.findall('completed by agent',current.split('Testing parameter upgrades')[0]))
    stage='Jacobian' if match else 'Initial run'
    if not log:stage='Preparing and checking'
    if 'Testing parameter upgrades' in current:stage='Parameter updates'
    complete=(d/'result.json').exists()
    failed=(d/'failure.txt').exists() or 'Error condition prevents' in log
    stopped=owner is False or (owner is not None and win32event.WaitForSingleObject(owner,0)==0)
    if complete:stage='Completed'
    elif failed:stage='Error — check the logs'
    elif stopped:stage='Stopped'
    stopping=(d/'stop.request').exists()
    if stopping:stage='Stopped' if stopped else 'Stopping…'
    finished=stopped if stopping else complete or failed or stopped
    paused=cfg['slots']==0 and not (finished or stopping)
    stopbtn.configure(state='disabled' if finished or stopping or not (d/'endpoint.json').exists() else 'normal')
    prior=previous.get('jacobian',0)
    if iteration=='1':done+=prior
    now=time.time()
    elapsed=max(0,now-started)
    combined=log
    if prior:
        combined='completed by agent\n'+log.replace('Calculating Jacobian matrix:', 'completed by agent\n'*prior+'Calculating Jacobian matrix:',1)
        elapsed=max(0,now-(d/'endpoint.json').stat().st_mtime)+previous['elapsed']
    elapsed=max(0,elapsed-pause_seconds(d,cfg))
    accepted,plan,pct,remaining=forecast(settings,combined,elapsed,complete)
    if paused:remaining=None
    overallbar.configure(value=pct)
    caption=f'Calibration   {pct:.2f}%    •    {accepted} of about {plan} runs'
    if finished:caption=f'{stage}    •    Accepted runs: {accepted}'
    elif remaining is not None:caption+=f'    •    About {duration(round(remaining))} left'
    elif accepted:caption+='    •    Updating estimate'
    else:caption+='    •    Collecting data'
    overall.config(text=caption)
    bar.configure(maximum=target,value=min(done,target))
    summary.config(text=f'{stage}     •     {done} / {target}     ({100*done/target:.2f} %)' if stage=='Jacobian' else stage)
    total=prior+1 if prior else 0
    live=ready=preparing=0
    for folder,state,b,period,cnt in rows:
        count=len(read(folder/'history.jsonl').splitlines())
        total+=count
        status=read(folder/'state.txt').strip()
        active=status=='running' and not finished
        live+=int(active)
        phase=read(folder/'batch_phase.txt').strip() if active and settings.get('batch') else ''
        ready+=int(phase=='ready')
        preparing+=int(phase=='preparing')
        data=read(folder/'mfsim.lst')
        numbers=re.findall(r'STRESS PERIOD NO\.\s*(\d+)',data)
        k=int(numbers[-1]) if numbers else 0
        nper=re.search(r'\bNPER\s*=\s*(\d+)',data,re.I)
        limit=int(nper[1]) if nper else 0
        b.configure(maximum=limit or 1,value=k if limit else 0)
        period.config(text=(f'Period {k}' + (f' / {limit}' if limit else '')) if k else '—')
        cnt.config(text=f'Done: {count}')
        running={'preparing':'CPU setup','ready':'First solve','active':'In batch'}.get(phase,'CUDA solve')
        state.config(text='Completed' if complete else 'Stopped' if finished else running if active else 'Queued' if status=='queued' else 'Waiting',fg='#007864' if active else '#637485')
    pending=(d/'expand.json').exists() or (d/'expanding.json').exists()
    problem=read(d/'limit_error.txt')
    busy=finished or stopping or pending or not log
    pausebtn.configure(text='Resume' if paused else 'Pause',
                       state='disabled' if busy or not (d/'endpoint.json').exists() else 'normal')
    for w in [button,spin]:w.configure(state='disabled' if busy or paused else 'normal')
    hint=f"Agents: {len(rows)}   •   Limit: {cfg['slots']}"
    if paused:
        hint=f"Agents: {len(rows)}"
        overall.config(text=('Pausing after active runs' if live else 'Paused')+f'    •    Accepted {accepted} of about {plan}')
    elif pending:hint+='   •   Connecting agents…'
    elif live>cfg['slots']:hint+='   •   Waiting for active runs'
    feedback.config(text=problem[:72] or hint,fg='#aa3517' if problem else '#155d70')
    jobs=(f'Preparing {preparing}   •   First solve {ready}   •   In batches {live-ready-preparing}'
          if settings.get('batch') else f'GPU tasks {live}')
    info.config(text=f"Iteration {iteration} of {settings['iterations']}   •   Runs {total}   •   {jobs}   •   {duration(elapsed)}")
    msg='Estimate updates as runs finish'
    if remaining is not None:
        msg=time.strftime('Expected finish around %Y-%m-%d at %H:%M',time.localtime(now+remaining))
        if not settings['trials']:msg+='   •   PEST_HP selects the trial count'
    if previous.get('unconfirmed') and not finished:
        retry=previous['unconfirmed']
        if not re.search(rf'model run {retry} completed by agent',log):
            msg+=f'   •   Request {retry} unconfirmed'
    if finished:msg='Final parameters in manager/fit.par' if complete and not stopping else 'Working files saved'
    elif stopping:msg='Stop request sent to PEST_HP'
    elif paused:msg='PEST is still running. Click Resume to continue.'
    eta.config(text=msg)
    footer.config(text=time.strftime('%H:%M:%S')+'    •    Closing this window does not stop the run')
    if not finished:
        root.after(2000,tick)
    elif not failed and (complete or (stopping and stopped)):
        root.after(1500,root.destroy)
tick()
root.mainloop()
