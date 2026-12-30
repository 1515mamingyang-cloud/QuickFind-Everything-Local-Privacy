import os,threading,queue,json,time,hashlib
from indexer import HOME,Catalog,norm
STORE=os.path.join(HOME,'Desktop03')
CONFIG=os.path.join(STORE,'settings.json')
def cache(root,h,a):
    return os.path.join(STORE,hashlib.sha256(b'v06'+os.fsencode(root)+bytes((h,a))).hexdigest())
def config():
    os.makedirs(STORE,mode=0o700,exist_ok=True)
    try:
        with open(CONFIG) as f:
            d=json.load(f)
        return ['/'],bool(d['hidden']),bool(d['packages'])
    except (OSError,ValueError,KeyError,TypeError):return ['/'],False,False
def save(roots,h,a):
    temp=CONFIG+'.'+str(os.getpid())
    with open(temp,'x') as f:json.dump(dict(roots=roots,hidden=h,packages=a),f)
    os.replace(temp,CONFIG)
import re,shlex,fnmatch
from datetime import date,timedelta,datetime
from operator import itemgetter
COLUMNS={'name':1,'base':3,'size':5,'modified':6,'created':7,'type':8}
TYPES={'全部类型':None,'文档':set('DOC DOCX TXT MD RTF PDF XLS XLSX PPT PPTX PAGES KEY NUMBERS WPS CSV'.split()),'图片':set('PNG JPG JPEG GIF WEBP TIFF BMP HEIC SVG'.split()),'音视频':set('MP4 MOV AVI MKV WEBM MP3 WAV AAC M4A FLAC'.split()),'压缩包':set('ZIP TAR GZ RAR 7Z XZ BZ2'.split())}
def period(w):
    d=date.today()
    if w=='thisweek':start=d-timedelta(days=d.weekday());end=start+timedelta(days=7)
    elif w=='thismonth':start=d.replace(day=1);end=(start+timedelta(days=32)).replace(day=1)
    else:
        start=d if w=='today' else d-timedelta(days=1) if w=='yesterday' else date.fromisoformat(w)
        end=start+timedelta(days=1)
    return tuple(datetime.combine(x,datetime.min.time()).timestamp() for x in (start,end))
def find(blocks,query,path=False,folders=False,kind='全部类型',column='modified',descending=True,cancel=lambda:False,cachemap=None):
    try:terms=shlex.split(norm(query))
    except ValueError:terms=norm(query).split()
    words=[];exclude=[];globs=[];suffix=[];filters=[];onlyfiles=False
    for w in terms:
        if w=='file:':onlyfiles=True
        elif w=='folder:':folders=True
        elif w.startswith('ext:') and len(w)>4:suffix.append('.'+w[4:].lstrip('.'))
        elif w.startswith('!') and len(w)>1:exclude.append(w[1:])
        elif w.startswith(('dm:','dc:')):
            try:
                a,b=period(w[3:]);idx=6 if w.startswith('dm') else 7
                filters.append(lambda r,i=idx,a=a,b=b:r[i]!=None and a<=r[i]<b)
            except (ValueError,OverflowError,OSError):return []
        elif w.startswith('size:'):
            mat=re.fullmatch(r'size:(>=|<=|>|<|=)?([0-9]+(?:[.][0-9]+)?)([kmgt]?)(?:i?b)?',w)
            if not mat:return []
            import operator
            op={'>':operator.gt,'<':operator.lt,'>=':operator.ge,'<=':operator.le,'=':operator.eq}[mat[1] or '=']
            limit=float(mat[2])*1024**(' kmgt'.index(mat[3]) if mat[3] else 0)
            filters.append(lambda r,op=op,n=limit:r[5]!=None and op(r[5],n))
        elif '*' in w or '?' in w:globs.append(re.compile(fnmatch.translate(w)).match)
        else:words.append(w)
    suffix=tuple(suffix);types=TYPES.get(kind)
    matches=[];fresh={}
    for i,block in enumerate(blocks):
        if not block:continue
        if i%128==0 and cancel():return None
        base=block[0][2]
        if cachemap is not None and base in cachemap and cachemap[base][0] is block:
            fresh[base]=cachemap[base];matches.extend(fresh[base][1]);continue
        hits=[]
        parent=block[0][3].rstrip('/')+'/' if path else ''
        if not terms and not folders and not types:hits=block
        else:
            first=words[0] if words else ''
            rest=words[1:]
            for r in block:
                k=r[1];d=r[4]
                if (folders and not d) or (onlyfiles and d) or (types and r[8] not in types):continue
                if suffix and (d or not k.endswith(suffix)):continue
                target=parent+k if path else k
                if first and first not in target:continue
                if rest and not all(x in target for x in rest):continue
                if exclude and any(x in target for x in exclude):continue
                if globs and not all(f(target) for f in globs):continue
                if filters and not all(f(r) for f in filters):continue
                hits.append(r)
        if cachemap is not None:fresh[base]=(block,hits)
        matches.extend(hits)
    if cachemap is not None:cachemap.clear();cachemap.update(fresh)
    if cancel():return None
    idx=COLUMNS[column]
    if idx in (5,6,7):
        matches.sort(key=itemgetter(idx) if all(x[idx]!=None for x in matches) else lambda x:x[idx] if x[idx]!=None else (-float('inf') if descending else float('inf')),reverse=descending)
    elif idx in (1,3):
        matches.sort(key=lambda x:re.sub(r'[0-9]+',lambda a:a[0].lstrip('0').zfill(24),x[idx]),reverse=descending)
    else:matches.sort(key=itemgetter(idx),reverse=descending)
    return matches
class Service:
    def __init__(self):
        self.events=queue.Queue()
        self.stop=threading.Event()
        self.cats=[]
        self.epoch=0
        self.version=0
        self.query=queue.Queue()
        self.blocks={}
        self.notes={}
        threading.Thread(target=self.search,daemon=True).start()
    def load(self,roots,h,a):
        self.epoch+=1
        self.version+=1
        self.stop.set()
        self.stop=stop=threading.Event()
        self.blocks={}
        self.notes={r:'正在加载' for r in roots}
        epoch=self.epoch
        self.cats=cats=[]
        def worker(r):
            def emit(blocks,n):
                if not stop.is_set():self.events.put(('data',epoch,r,blocks,n))
            try:
                cat=Catalog(r,emit,stop,cache(r,h,a),hidden=h,packages=a)
                cats.append(cat)
                cat.run()
            except Exception as exc:emit((), '索引异常 '+type(exc).__name__)
        for r in roots:threading.Thread(target=worker,args=(r,),daemon=True).start()
    def check(self):
        for cat in self.cats:cat.urgent=True
    def request(self,*args):
        self.version+=1
        self.query.put((self.version,tuple(self.blocks.values()),args))
    def search(self):
        previous=None
        cachemap={}
        while True:
            v,parts,args=self.query.get()
            if v!=self.version:continue
            t=time.perf_counter()
            q,path,folders,kind,column,descending=args
            querykey=(q,path,folders,kind,date.today())
            if previous!=querykey:cachemap={}
            previous=querykey
            out=find((b for part in parts for b in part),q,path,folders,kind,column,descending,lambda:v!=self.version,cachemap)
            if out is not None and v==self.version:
                self.events.put(('result',v,out,(time.perf_counter()-t)*1000))
