import os,threading,queue,json,time,hashlib
from indexer import HOME,Catalog,norm
STORE=os.path.join(HOME,'Desktop03')
CONFIG=os.path.join(STORE,'settings.json')
def cache(root,h,a):
    return os.path.join(STORE,hashlib.sha256(b'v04'+os.fsencode(root)+bytes((h,a))).hexdigest())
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
def find(blocks,query,path=False,folders=False,cancel=lambda:False):
    terms=norm(query).split()
    suffix=tuple('.'+w[4:].lstrip('.') for w in terms if w.startswith('ext:') and w[4:])
    words=[w for w in terms if not w.startswith('ext:')]
    groups=[[],[],[]]
    if not terms and not folders:
        return [row for block in blocks for row in block]
    for i,block in enumerate(blocks):
        if i%256==0 and cancel():return None
        if not block:continue
        need=words
        if path:
            parent=block[0][3]+'/'
            need=[w for w in words if w not in parent]
        first=need[0] if need else ''
        rest=need[1:]
        for row in block:
            name,key,base,low,d=row
            if folders and not d:continue
            if suffix and (d or not key.endswith(suffix)):continue
            target=parent+key if path and '/' in first else key
            if first and first not in target:continue
            if rest and not all(w in (parent+key if path and '/' in w else key) for w in rest):continue
            score=2
            if first and key.startswith(first):
                score=0 if key==first or key.rpartition('.')[0]==first else 1
            groups[score].append(row)
    return groups[0]+groups[1]+groups[2]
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
        while True:
            v,parts,args=self.query.get()
            if v!=self.version:continue
            t=time.perf_counter()
            out=find((b for part in parts for b in part),*args,cancel=lambda:v!=self.version)
            if out is not None and v==self.version:
                self.events.put(('result',v,out,(time.perf_counter()-t)*1000))
