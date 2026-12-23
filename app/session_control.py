"""Reconnect to an existing local PEST_GPU run without owning its lifetime."""
import json, subprocess, time
from pathlib import Path
import win32api,win32event,win32job

class Session:
    def __init__(self,d):
        self.d=Path(d)
        ep=json.loads((self.d/'endpoint.json').read_text())
        self.pid=int(ep['owner'])
        self.handle=win32api.OpenProcess(0x101000,False,self.pid)
        self.manager=win32api.OpenProcess(0x101000,False,int(ep['manager']))
        job=win32job.OpenJobObject(win32job.JOB_OBJECT_QUERY,False,f'PESTGPU_{self.pid}')
        try:
            if not all(win32job.IsProcessInJob(h,job) for h in (self.handle,self.manager)):
                raise RuntimeError('Processes do not belong to the specified run')
        finally:job.Close()
        if self.poll() is not None:raise RuntimeError('The run has finished')
    def poll(self):
        if win32event.WaitForSingleObject(self.handle,0)==win32event.WAIT_TIMEOUT:return None
        return 0 if (self.d/'result.json').exists() else 1

def confirm_stop(d,parent):
    from tkinter import messagebox
    try:
        session=Session(d)
        name=Path(json.loads((d/'settings.json').read_text())['pst']).stem
        if not messagebox.askyesno('Stop calibration?',f'Stop {name} and all agents for this run?\n\nNo new jobs will start. Unfinished jobs may need to be repeated. Files will remain in {d.name}.',parent=parent,default='no'):
            return False
        if session.poll() is not None or win32event.WaitForSingleObject(session.manager,0)!=win32event.WAIT_TIMEOUT:
            raise RuntimeError('Manager has already exited')
        marker=d/'stop.request'
        if marker.exists():return True
        exe=Path(__file__).resolve().parent.parent/'bin/pstopst.exe'
        marker.write_text(str(time.time()))
        try:
            subprocess.run([exe],cwd=d/'manager',stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=5,check=True)
        except Exception:
            marker.unlink(missing_ok=True)
            raise
        return True
    except Exception as exc:
        messagebox.showerror('Stop',str(exc),parent=parent)
        return False
