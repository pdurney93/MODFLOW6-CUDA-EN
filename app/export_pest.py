"""Classic PEST parameter snapshots. Never execute model command lines."""
import hashlib, math, re, subprocess
from pathlib import Path
from calibration import require, BIN
from forward_inputs import local

TOOLS={'parrep':'3A41786907BC7FDCF380FBBE883112371EB07DDB8935EAC8B2F0D75EEE28ACCB',
       'tempchek':'B1D314899F329A7D292EE2C862831A17152AB8FA3EB7C0932F4505E839347E34',
       'plproc':'5123001E2E146CEF41E8E21DBDE0A73820C22F7A87B252B7E03764B13A4FC707'}


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def tool(name,args,cwd,logs):
    exe=BIN/(name+'.exe')
    require(sha(exe).upper()==TOOLS[name],'Unverified version '+name)
    p=subprocess.run([exe,*args],cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=300)
    msg=p.stdout.decode(errors='replace')
    logs.append(dict(tool=name,args=list(map(str,args)),output=msg))
    require(not p.returncode and ('written ok' in msg.lower() if name!='plproc' else
        'end of file: no more commands to process.' in msg.lower()),
        name+' — '+msg[-650:])
    return msg


def number(s):
    v=float(s.lower().replace('d','e'))
    require(math.isfinite(v),'Non-numeric parameter value')
    return v


def crlf(data):
    return b'\r\n'.join(data.removeprefix(b'\xef\xbb\xbf').splitlines())+b'\r\n'


class Pest:
    def __init__(self,file):
        self.path=file
        self.raw=file.read_text(encoding='utf-8-sig').splitlines()
        lines=[(i,x) for i,row in enumerate(self.raw) if (x:=row.partition('#')[0].strip())]
        ix,s=zip(*lines)
        require(s[0].lower()=='pcf' and s[1].lower()=='* control data','Classic text PST required')
        sec={' '.join(l.lower().split()):i for i,l in enumerate(s) if l.startswith('*')}
        self.nopt=int(s[8].split()[0])
        self.header=' '.join(s[4].lower().split()[2:4])
        self.nopt_line=ix[8]
        n=int(s[3].split()[0])
        nt,ni=map(int,s[4].split()[:2])
        self.rows={}
        i=sec['* parameter data']+1
        for j in range(i,i+n):
            r=s[j].split()
            key=r[0].lower()
            require(len(r)>=9 and key not in self.rows and re.fullmatch(r'[\w.-]+',key)
                    and r[1].lower() in ('log','none','fixed','tied'),'Parameter error '+key)
            self.rows[key]=dict(name=r[0],line=ix[j],transform=r[1].lower(),start=number(r[3]),
                low=number(r[4]),high=number(r[5]),scale=number(r[7]),offset=number(r[8]))
        self.ties={}
        for row in s[i+n:]:
            if row.startswith('*'):break
            a,b=row.lower().split()
            require(a not in self.ties and b in self.rows and self.rows[b]['transform'] in ('none','log'),
                    'Invalid tied dependency '+a)
            self.ties[a]=b
        require(set(self.ties)=={k for k,v in self.rows.items() if v['transform']=='tied'},'Missing tied dependencies')
        i=sec['* model command line']+1
        require(sec['* model input/output']==i+1,'One model command is required')
        self.command=s[i]
        self.command_line=ix[i]
        pairs=[]
        for line in s[i+2:i+2+nt+ni]:
            fields=re.findall(r'''"([^"]+)"|'([^']+)'|([^\s"']+)''',line)
            require(len(fields)==2,'Error in model input/output — '+line)
            pairs.append(tuple(local(''.join(a)) for a in fields))
        self.tpl=pairs[:nt]
        self.ins=pairs[nt:]
        require(nt and len(self.tpl)==nt and len({f for _,f in self.tpl})==nt and len(self.ins)==ni,
                'Check the number of TPL and INS files')


def values(pst,par):
    lines=[s.strip() for s in par.read_text(encoding='utf-8-sig').splitlines() if s.strip()]
    require(' '.join(lines[0].lower().split())==pst.header,'PAR PRECIS/DPOINT format differs from PST')
    found={}
    for line in lines[1:]:
        a=line.split()
        key=a[0].lower()
        require(len(a)==4 and key in pst.rows and key not in found,'Unexpected or duplicate PAR parameter — '+key)
        v,sc,off=map(number,a[1:])
        r=pst.rows[key]
        require(math.isclose(sc,r['scale'],rel_tol=6e-7) and math.isclose(off,r['offset'],rel_tol=6e-7),
                'Scale or offset differs from PST — '+key)
        found[key]=v
    for key,r in pst.rows.items():
        if r['transform']=='fixed':
            require(math.isclose(found.get(key,r['start']),r['start'],rel_tol=6e-7),'Fixed parameter changed '+key)
            found[key]=r['start']
        if r['transform']=='tied':
            parent=pst.ties[key]
            require(parent in found and pst.rows[parent]['start']!=0,'Undefined tied ratio '+key)
            v=found[parent]*r['start']/pst.rows[parent]['start']
            require(math.isclose(found.get(key,v),v,rel_tol=2e-6,abs_tol=1e-14),'Inconsistent tied ratio '+key)
            found[key]=v
        require(key in found,'Missing PAR parameter — '+key)
        v=found[key]
        require(r['low']<=v<=r['high'] and (r['transform']!='log' or v>0),'Value outside PST bounds — '+key)
        r.update(value=v,model=v*r['scale']+r['offset'])
        require(math.isfinite(r['model']),'SCALE/OFFSET overflow — '+key)
    return pst.header+'\n'+''.join(f"{v['name']} {v['value']:.17g} {v['scale']:.17g} {v['offset']:.17g}\n"
                                    for v in pst.rows.values())


def replace(pst,par,work,logs):
    (work/'input.pst').write_bytes(crlf(pst.path.read_bytes()))
    (work/'values.par').write_text(values(pst,par),encoding='ascii')
    tool('parrep',['values.par','input.pst','new.pst'],work,logs)
    out=Pest(work/'new.pst')
    require(out.rows.keys()==pst.rows.keys() and out.ties==pst.ties and out.tpl==pst.tpl,'PARREP changed the PST structure')
    for key,r in pst.rows.items():
        q=out.rows[key]
        require(math.isclose(q['start'],r['value'],rel_tol=1e-6) and q['transform']==r['transform']
                and (q['scale'],q['offset'])==(r['scale'],r['offset']),'PARREP validation failed — '+key)
        # PARREP 18.8 can round the start to seven digits. Preserve the original PAR precision.
        j=q['line']
        out.raw[j]=re.sub(r'^(\s*\S+\s+\S+\s+\S+\s+)\S+',lambda m:m[1]+format(r['value'],'.17g'),out.raw[j])
    path=work/'calibrated.pst'
    path.write_text('\n'.join(out.raw)+'\n',encoding='utf-8')
    exact=Pest(path)
    require(all(r['start']==pst.rows[k]['value'] for k,r in exact.rows.items()),'Loss of parameter precision')
    return path


def render(pst,src,target,work,logs):
    tpl=crlf(src.read_bytes())
    lines=tpl.splitlines()
    marker=lines[0].split()
    require(len(marker)==2 and marker[0].lower() in (b'ptf',b'jtf') and len(marker[1])==1,
            'Invalid template header '+src.name)
    sep=re.escape(marker[1])
    pattern=re.compile(sep+b'([^'+sep+b']*)'+sep)
    (work/'template.tpl').write_bytes(tpl)
    rendered=work/'rendered.dat'
    rendered.unlink(missing_ok=True)
    tool('tempchek',['template.tpl','rendered.dat','values.par'],work,logs)
    outputs=rendered.read_bytes().splitlines()
    require(len(outputs)==len(lines)-1 and outputs,'Incomplete TEMPCHEK output — '+src.name)
    keys=set()
    for row,new in zip(lines[1:],outputs):
        for match in pattern.finditer(row):
            key=match[1].decode('ascii').strip().lower()
            require(key in pst.rows,'Template parameter missing from PST — '+key)
            x=number(new[match.start():match.end()].decode().strip())
            wanted=pst.rows[key]['model']
            require(math.isclose(x,wanted,rel_tol=1e-5,abs_tol=0.),'Increase template field width for '+key)
            keys.add(key)
    require(keys,'No parameters in template '+src.name)
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as f:f.write(rendered.read_bytes())
    return keys
