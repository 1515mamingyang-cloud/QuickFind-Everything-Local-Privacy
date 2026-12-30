import json,os,sqlite3,time,stat,unicodedata
from events import Events,KEvents

HOME=os.path.expanduser('~/Library/Application Support/QuickFind')
SKIP=('/dev','/System/Volumes','/Network','/net','/home','/cores','/private/var/run')
# arm64 Darwin statfs64, read f_flags only at the mounted volume boundary.
import ctypes as ct
_statfs=getattr(ct.CDLL(None),'statfs$INODE64',ct.CDLL(None).statfs)
_statfs.argtypes=[ct.c_char_p,ct.c_void_p]
def local_volume(p):
    info=ct.create_string_buffer(4096)
    return _statfs(os.fsencode(p),info)==0 and bool(int.from_bytes(info[64:68],'little') & 0x1000)
def excluded(p):
    return p==HOME or p.startswith(HOME+'/') or any(p==x or p.startswith(x+'/') for x in SKIP)
def norm(s):
    return unicodedata.normalize('NFC',s).casefold()
def connect(home):
    os.makedirs(home,mode=0o700,exist_ok=True)
    db=sqlite3.connect(os.path.join(home,'catalog.sqlite'))
    db.execute('CREATE TABLE IF NOT EXISTS config(root TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS dirs(path TEXT PRIMARY KEY,stamp TEXT,items TEXT)')
    return db
def previous(home=HOME):
    db=connect(home)
    try:
        row=db.execute('SELECT root FROM config').fetchone()
        return row[0] if row else ''
    finally: db.close()
def stamp(p):
    s=os.stat(p,follow_symlinks=False)
    if not stat.S_ISDIR(s.st_mode):raise NotADirectoryError(p)
    return f'{s.st_dev}:{s.st_ino}:{s.st_mtime_ns}:{s.st_ctime_ns}'
def metadata(e):
    try:
        s=e.stat(follow_symlinks=False)
        d=stat.S_ISDIR(s.st_mode)
        return (e.name,d,None if d else s.st_size,s.st_mtime,getattr(s,'st_birthtime',None))
    except OSError:return (e.name,False,None,None,None)
def rows(p,items):
    low=norm(p)
    return tuple((n,norm(n),p,low,d,*(meta or (None,None,None)), '文件夹' if d else os.path.splitext(n)[1][1:].upper() or '文件') for n,d,*meta in items)
def children(block,packages=False):
    return {os.path.join(p,n) for n,k,p,_,d,*_rest in block if d and (packages or not k.endswith('.app'))}

class Catalog:
    def __init__(self,root,emit,stop,home=HOME,interval=1800,hidden=False,packages=False):
        self.interval=interval
        self.hidden=hidden
        self.packages=packages
        self.passes=0
        self.checking=False
        self.urgent=False
        self.unstable=False
        self.root=os.path.realpath(root)
        self.emit=emit
        self.stop=stop
        self.home=os.path.realpath(home)
        self.data={}
        self.times={}
        self.errors=set()
        self.reads=0
        self.preview=0
        self.k=None
        self.watcher=None
        self.changed=False
    def snapshot(self,msg):
        self.emit(tuple(self.data.values()),msg+(' · 无法访问 '+str(len(self.errors))+' 个目录' if self.errors else ''))
        self.changed=False
    def drop(self,p):
        stack=[p]
        while stack:
            d=stack.pop()
            stack.extend(children(self.data.pop(d,()),self.packages))
            self.times.pop(d,None)
            self.errors.discard(d)
            if self.k:self.k.remove(d)
            self.db.execute('DELETE FROM dirs WHERE path=?',(d,))
            self.changed=True
    def update(self,paths,deep=False):
        pending=list(paths)
        seen=set()
        while pending:
            if self.stop.is_set():return
            p=pending.pop()
            if p in seen or p==self.home or excluded(p):continue
            if os.path.dirname(p)=='/Volumes' and not local_volume(p):
                self.drop(p);continue
            seen.add(p)
            if self.k and not self.k.partial:self.k.add(p)
            try:
                before=stamp(p)
                self.reads+=1
                with os.scandir(p) as entries:
                    items=[metadata(e) for e in entries
                           if (self.hidden or not e.name.startswith('.')) and e.path!=self.home and e.path!=HOME and e.path not in SKIP
                           and (p!='/Volumes' or (not e.is_symlink() and local_volume(e.path)))]
                after=stamp(p)
            except (FileNotFoundError,NotADirectoryError):
                self.drop(p)
                continue
            except OSError:
                if p in self.errors:continue
                self.drop(p)
                self.errors.add(p)
                continue
            self.errors.discard(p)
            if before!=after:self.unstable=True
            prior=self.data.get(p)
            if prior is not None and self.times[p]==after and before==after and len(items)==len(prior) and all(a[0]==r[0] and a[1:]==r[4:8] for a,r in zip(items,prior)):
                if deep:pending.extend(children(prior,self.packages))
                continue
            old=children(self.data.get(p,()),self.packages)
            block=rows(p,items)
            new=children(block,self.packages)
            for gone in old-new:self.drop(gone)
            incoming=new if deep else (new-old)
            if p in ('/','/Users',os.path.expanduser('~')):
                incoming=sorted(incoming,key=lambda x:x in ('/Users',os.path.expanduser('~'),os.path.expanduser('~/Desktop')))
            pending.extend(incoming)
            self.data[p]=block
            self.times[p]=after if before==after else ''
            self.db.execute('INSERT OR REPLACE INTO dirs VALUES (?,?,?)',(p,self.times[p],json.dumps(items,ensure_ascii=False)))
            self.changed=True
            if self.root=='/' and not self.passes and not self.checking and self.reads%1024==0 and time.monotonic()-self.preview>2:
                self.snapshot('首次建立索引 · 结果持续增加')
                self.preview=time.monotonic()
    def verify(self):
        dirty=set(self.errors)
        if self.root not in self.times:dirty.add(self.root)
        for p,t in self.times.items():
            if self.stop.is_set():return
            if self.k and not self.k.partial:self.k.add(p)
            try:
                if stamp(p)==t:continue
            except OSError:pass
            dirty.add(p)
        self.update(dirty)
    def save(self):
        if self.stop.is_set():return
        self.db.commit()
        if self.changed or self.label!=self.last:
            self.last=self.label
            self.snapshot(self.label)
    @property
    def label(self):
        if self.root not in self.data:return '目录不可用 · 等待恢复'
        if self.checking:return '后台全量核对中'
        if self.k and self.k.partial:return '备用监听 · 30 秒核对'
        return '自动同步中' if self.watcher else '定时核对中'
    def run(self):
        self.last=''
        import fcntl
        os.makedirs(self.home,mode=0o700,exist_ok=True)
        guard=open(os.path.join(self.home,'worker.lock'),'a')
        while not self.stop.is_set():
            try:
                fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                self.snapshot('等待另一窗口释放索引')
                self.stop.wait(.5)
        if self.stop.is_set():
            guard.close()
            return
        self.db=connect(self.home)
        self.db.execute('PRAGMA secure_delete=ON')
        try:
            match=self.db.execute('SELECT root FROM config').fetchone()==(self.root,)
            if match:
                for p,t,raw in self.db.execute('SELECT path,stamp,items FROM dirs'):
                    if self.stop.is_set():return
                    if excluded(p):continue
                    if os.path.commonpath([p,self.root])!=self.root or os.path.normpath(p)!=p:continue
                    if any(not isinstance(n,str) or n in ('.','..','') or '/' in n or chr(0) in n for n,d,*meta in json.loads(raw)):continue
                    self.times[p]=t
                    self.data[p]=rows(p,json.loads(raw))
                if self.data:self.snapshot('已载入缓存 · 正在核对')
            else:
                self.db.execute('DELETE FROM config')
                self.db.execute('DELETE FROM dirs')
                self.db.execute('INSERT INTO config VALUES (?)',(self.root,))
            try:
                ev=Events(self.root)
                if ev.stream:self.watcher=ev
            except (AttributeError,OSError):pass
            if not self.watcher:
                try:self.k=self.watcher=KEvents()
                except OSError:pass
            if not self.data:
                self.update([self.root],True)
                self.passes+=1
                self.save()
                due=time.monotonic()+self.interval
            else:due=0
            audit=[]
            last=time.monotonic()
            while not self.stop.is_set():
                if time.monotonic()>=due and not self.checking:
                    self.checking=True
                    audit=list(self.data)
                    if self.root not in self.data:audit.append(self.root)
                    self.save()
                if self.checking:
                    deadline=time.monotonic()+.065
                    while audit and time.monotonic()<deadline:
                        p=audit.pop()
                        if p in self.data or p==self.root:self.update([p])
                        if self.stop.is_set():return
                    if not audit:
                        self.checking=False
                        self.passes+=1
                        due=time.monotonic()+self.interval
                        last=time.monotonic()
                    self.save()
                if self.watcher:
                    paths,lost=self.watcher.wait(.001 if self.checking else .65)
                else:
                    self.stop.wait(.001 if self.checking else 1)
                    paths,lost=set(),False
                if self.stop.is_set():return
                if lost:
                    due=0
                    self.checking=False
                elif paths:
                    dirty=set()
                    for path in paths:
                        if excluded(path) or path==self.home or path.startswith(self.home+'/'):continue
                        if not os.path.isabs(path):continue
                        while path not in self.data and path!=self.root and path!='/':
                            path=os.path.dirname(path)
                        if path in self.data or path==self.root:dirty.add(path)
                        if path!=self.root and not os.path.isdir(path):dirty.add(os.path.dirname(path))
                    self.update(dirty)
                period=30 if not self.watcher or self.root not in self.data or (self.k and self.k.partial) else 180
                if self.urgent and period==30:period=5
                if (not self.checking and time.monotonic()-last>=period) or self.unstable:
                    self.urgent=False
                    self.unstable=False
                    self.verify()
                    last=time.monotonic()
                self.save()
        finally:
            if self.watcher:self.watcher.close()
            self.db.close()
            guard.close()
