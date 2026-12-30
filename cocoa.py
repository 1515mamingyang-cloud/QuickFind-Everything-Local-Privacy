import ctypes as c,os,traceback
from functools import lru_cache
P=c.c_void_p
I=c.c_long
D=c.c_double
B=c.c_bool
class Rect(c.Structure):
    _fields_=[(x,D) for x in 'xywh']
appkit=c.CDLL('/System/Library/Frameworks/AppKit.framework/AppKit')
lib=c.CDLL('/usr/lib/libobjc.A.dylib')
def bind(lib,name,res,*args):
    f=getattr(lib,name)
    f.restype=res;f.argtypes=args
    return f
cls=bind(lib,'objc_getClass',P,c.c_char_p)
sel=bind(lib,'sel_registerName',P,c.c_char_p)
newclass=bind(lib,'objc_allocateClassPair',P,P,c.c_char_p,I)
register=bind(lib,'objc_registerClassPair',None,P)
method=bind(lib,'class_addMethod',B,P,P,P,c.c_char_p)
@lru_cache(None)
def S(name):return sel(name.encode())
@lru_cache(None)
def C(name):return cls(name.encode())
@lru_cache(None)
def invoke(ret,args):return c.CFUNCTYPE(ret,P,P,*args)(('objc_msgSend',lib))
def m(obj,action,*values,r=P):
    if isinstance(obj,str):obj=C(obj)
    args=tuple(type(v) if not isinstance(v,(int,type(None))) else P for v in values)
    return invoke(r,args)(obj,S(action),*values)
def v(*args):return m(*args,r=None)
def string(t):return m('NSString','stringWithUTF8String:',c.c_char_p(t.encode('utf-8','replace')))
def text(t):return (m(t,'UTF8String',r=c.c_char_p) or b'').decode('utf8','replace')
def obj(k):return m(m(k,'alloc'),'init')
def box(k,*a):return m(m(k,'alloc'),'initWithFrame:',Rect(*a))
keep=[]
def target(actions):
    base=newclass(C('NSObject'),b'QFDelegate',0)
    for name,fn,ret,types,encoding in actions:
        def call(me,selector,*args,f=fn,result=ret):
            try:return f(*args)
            except Exception:
                traceback.print_exc()
                if result:return 0
        handler=c.CFUNCTYPE(ret,P,P,*types)(call)
        keep.append(handler)
        assert method(base,S(name),handler,encoding)
    register(base)
    return obj('QFDelegate')
def hotkey(show):
    carbon=c.CDLL('/System/Library/Frameworks/Carbon.framework/Carbon')
    class Pair(c.Structure):
        _fields_=[('a',c.c_uint32),('b',c.c_uint32)]
    app=bind(carbon,'GetApplicationEventTarget',P)()
    cb=c.CFUNCTYPE(c.c_int,P,P,P)
    @cb
    def wake(a,b,d):
        show()
        return 0
    keep.append(wake)
    install=bind(carbon,'InstallEventHandler',c.c_int,P,cb,c.c_uint32,P,P,P)
    hot=bind(carbon,'RegisterEventHotKey',c.c_int,c.c_uint32,c.c_uint32,Pair,P,c.c_uint32,P)
    token=P()
    return install(app,wake,1,c.byref(Pair(0x6b657962,5)),None,None)==0 and hot(49,2048,Pair(0x51464e44,1),app,0,c.byref(token))==0

class Point(c.Structure):
    _fields_=[('x',D),('y',D)]

def bounds(view):
    if os.uname().machine=='x86_64':
        out=Rect()
        fn=c.CFUNCTYPE(None,c.POINTER(Rect),P,P)(('objc_msgSend_stret',lib))
        fn(c.byref(out),view,S('bounds'))
        return out
    return m(view,'bounds',r=Rect)
