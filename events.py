"""Directory notifications. Run only on the index worker thread."""
import ctypes as c
import os
P=c.c_void_p
U=c.c_uint32
L=c.c_uint64
Callback=c.CFUNCTYPE(None,P,P,c.c_size_t,c.POINTER(c.c_char_p),c.POINTER(U),c.POINTER(L))

class Events:
    def __init__(self,root):
        self.paths=set()
        self.lost=False
        self.stream=None
        f=c.CDLL('/System/Library/Frameworks/CoreServices.framework/CoreServices')
        cf=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
        def bind(lib,name,result,*args):
            fn=getattr(lib,name)
            fn.restype=result
            fn.argtypes=args
            return fn
        string=bind(cf,'CFStringCreateWithFileSystemRepresentation',P,P,c.c_char_p)
        array=bind(cf,'CFArrayCreate',P,P,c.POINTER(P),c.c_long,P)
        release=bind(cf,'CFRelease',None,P)
        loop=bind(cf,'CFRunLoopGetCurrent',P)
        self.mode=P.in_dll(cf,'kCFRunLoopDefaultMode')
        self.run=bind(cf,'CFRunLoopRunInMode',c.c_int,P,c.c_double,c.c_ubyte)
        create=bind(f,'FSEventStreamCreate',P,P,Callback,P,P,L,c.c_double,U)
        schedule=bind(f,'FSEventStreamScheduleWithRunLoop',None,P,P,P)
        start=bind(f,'FSEventStreamStart',c.c_ubyte,P)
        self.stop=bind(f,'FSEventStreamStop',None,P)
        self.invalidate=bind(f,'FSEventStreamInvalidate',None,P)
        self.release=bind(f,'FSEventStreamRelease',None,P)
        @Callback
        def receive(stream,ctx,n,paths,flags,ids):
            for i in range(n):
                if flags[i]&0xEF: self.lost=True
                self.paths.add(os.path.normpath(os.fsdecode(paths[i])))
        self.receive=receive
        s=string(None,os.fsencode(root))
        if not s:return
        a=array(None,(P*1)(s),1,c.addressof(c.c_char.in_dll(cf,'kCFTypeArrayCallBacks')))
        if a:
            self.stream=create(None,receive,None,a,2**64-1,0.06,0x06)
            release(a)
        release(s)
        if self.stream:
            schedule(self.stream,loop(),self.mode)
            if not start(self.stream):
                self.invalidate(self.stream)
                self.release(self.stream)
                self.stream=None
    def close(self):
        if self.stream:
            self.stop(self.stream)
            self.invalidate(self.stream)
            self.release(self.stream)
            self.stream=None
    def wait(self,timeout=.22):
        self.run(self.mode,timeout,1)
        out=self.paths,self.lost
        self.paths=set()
        self.lost=False
        return out

import select
class KEvents:
    def __init__(self):
        self.k=select.kqueue()
        self.by_fd={}
        self.by_path={}
        self.partial=False
    def add(self,path):
        if path in self.by_path:return
        if len(self.by_fd)>=2048:
            self.partial=True
            return
        fd=None
        try:
            fd=os.open(path,os.O_EVTONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            flags=select.KQ_NOTE_WRITE|select.KQ_NOTE_DELETE|select.KQ_NOTE_RENAME|select.KQ_NOTE_REVOKE|select.KQ_NOTE_ATTRIB
            self.k.control([select.kevent(fd,filter=select.KQ_FILTER_VNODE,flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR,fflags=flags)],0,0)
            self.by_fd[fd]=path
            self.by_path[path]=fd
        except OSError:
            if fd is not None:os.close(fd)
            self.partial=True
    def remove(self,path):
        fd=self.by_path.pop(path,None)
        if fd is not None:
            del self.by_fd[fd]
            os.close(fd)
    def wait(self,timeout=.22):
        paths=set()
        for ev in self.k.control(None,512,timeout):
            p=self.by_fd.get(ev.ident)
            if p:
                paths.add(p)
                if ev.fflags & (select.KQ_NOTE_DELETE|select.KQ_NOTE_RENAME|select.KQ_NOTE_REVOKE):
                    self.remove(p)
                    paths.add(os.path.dirname(p))
        return paths,False
    def close(self):
        for p in list(self.by_path):self.remove(p)
        self.k.close()
