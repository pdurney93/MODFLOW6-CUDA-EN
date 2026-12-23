"""Recognise the restricted data preparation used by ModelMuse. No shell."""
from pathlib import Path
import re, shutil
from calibration import require
from forward_inputs import local
from export_pest import number,tool


def scripts(command,lookup):
    direct=r'(?i)@?"?mf6(?:\.exe)?"?'
    if re.fullmatch(direct,command):return []
    cmd=re.sub(r'(?i)^@?(?:call\s+)?','',command).strip('"')
    name=local(cmd+'.txt').with_suffix('')  # Only read this text. Never pass it to a shell.
    if name.suffix.lower()=='.script':return [name]
    require(name.suffix.lower() in ('.bat','.cmd'),'Unknown model command. Prepare a local PST with mf6.exe or a ModelMuse RunModel.bat.')
    result=[]
    solved=False
    for line in lookup(name).read_text(encoding='utf-8-sig').splitlines():
        line=line.strip()
        if not line or line.lower().startswith(('rem ','::')):continue
        if re.fullmatch(direct,line):
            require(not solved,'Repeated MF6 call in BAT')
            solved=True
            continue
        m=re.fullmatch(r'(?i)@?(?:call\s+)?"?plproc(?:\.exe)?"?\s+"?([\w .\\/-]+\.script)"?',line)
        if m and not solved:
            result.append(local(m[1]))
            continue
        if re.fullmatch(r'(?i)@?echo (?:on|off)|\)|for /F "tokens=1-4 delims=:\.," %%a in \("%time%"\) do \(|'
                        r'set /A "(?:start|end)=\([%\w\s()+*=.-]+"|set /A (?:elapsed|hh)=[%\w\s,()+*/=-]+|'
                        r'if %\w+% lss 10 set \w+=0%\w+%|echo elapsed time:[\s%\w.,:]+',line):continue
        m=re.fullmatch(r'(?i)if exist "([^"]+)" del "\1"',line)
        if m:
            local(m[1])
            continue
        if solved and re.fullmatch(r'(?i)call (?:RunZoneBudget|RunModpath)\.bat|"?Mf6ObsExtractor\.exe"? "?[\w.-]+\.Mf6ExtractValues"?',line):continue
        raise ValueError('Unknown BAT command. Execution blocked. Check the preparation step or use a simplified BAT copy with PLPROC and mf6.exe. Line — '+line[:90])
    require(solved,'Separate mf6.exe line not found')
    return result


ID=r'[A-Za-z_]\w*'
NUM=r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[dDeE][-+]?\d+)?'
SIMPLE=re.compile(rf'(?i)(?:{ID}\s*=\s*{NUM}|{ID}\.remove\(\)|'
                  rf'{ID}\s*=\s*new_plist\(\s*reference_clist\s*=\s*{ID}\s*,\s*value\s*=\s*{NUM}\s*\)|'
                  rf'{ID}\s*\(\s*select\s*=\s*\(\s*{ID}\s*==\s*\d+\s*\)\s*\)\s*=\s*{ID}(?:\s*\*\s*{ID})?)')
CALL=re.compile(rf'(?i)(?:{ID}\s*=\s*)?(read_mf6_grid_specs|read_list_file|write_column_data_file|{ID}\.krige_using_file)\(([^()]*)\)')
KEYS={'file','skiplines','dimensions','plist','column','id_type','slist_layer_idomain','layer',
      'plist_layer_bottom','plist_top','reference_clist','slist','header','delim','form','transform'}


def analyse(file):
    read=set()
    write=set()
    pending=''
    for raw in file.read_text(encoding='utf-8-sig').splitlines():
        line=raw.split('#',1)[0].strip()
        if not line:continue
        pending+=line
        if pending.endswith('&'):
            pending=pending[:-1]+' '
            continue
        text=pending.strip()
        pending=''
        if SIMPLE.fullmatch(text):continue
        match=CALL.fullmatch(text)
        require(match,'Unsupported PLPROC instruction — '+text[:110])
        op=match[1].lower()
        paths=[]
        for item in re.split('[;,]',match[2]):
            if not item.strip():continue
            k,eq,v=item.partition('=')
            key=k.strip().lower()
            value=v.strip()
            require(eq and key in KEYS,'Unknown PLPROC field — '+item)
            if key=='file':
                require(re.fullmatch(r'''(['"])[\w .\\/-]+\1''',value),'PLPROC requires an explicit local path — '+value)
                paths.append(local(value[1:-1]))
            else:
                require(re.fullmatch(r'''(?:[\w.-]+|['"][\w.-]+['"])''',value),'Unsupported PLPROC expression — '+item)
        require(len(paths)==1,'Expected one PLPROC file')
        path=paths[0]
        if op=='write_column_data_file':
            require(path not in write and path.suffix.lower() in ('.arrays','.dat','.txt','.arr'),
                    'Invalid PLPROC output — '+str(path))
            write.add(path)
        else:read.add(path)
    require(not pending and read and write and not read&write,'Incomplete or ambiguous PLPROC setup')
    return read,write


def prepare(file,folder,lookup,logs):
    read,write=analyse(file)
    folder.mkdir()
    (folder/'checked.script').write_bytes(file.read_bytes())
    for rel in sorted(read):
        require(rel!=Path('checked.script'),'Plan name conflict')
        target=folder/rel
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(lookup(rel),target)
    for rel in write:(folder/rel).parent.mkdir(exist_ok=True,parents=True)
    tool('plproc',['checked.script'],folder,logs)
    sizes={}
    for rel in write:
        p=folder/rel
        require(p.is_file() and p.stat().st_size,'PLPROC did not create '+str(rel))
        rows=0
        with p.open('r',encoding='ascii') as stream:
            for line in stream:
                if not line.strip():continue
                number(line.strip())
                rows+=1
        require(rows>0,'Empty array '+str(rel))
        sizes[str(rel)]=rows
    return read,write,sizes
