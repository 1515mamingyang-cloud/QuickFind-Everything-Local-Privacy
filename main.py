import os,sys
sys.path.insert(0,os.path.dirname(os.path.realpath(__file__)))
from cocoa import *
from engine import Service,config,save,find,STORE
import time,subprocess,queue,fcntl
pool=obj('NSAutoreleasePool')
from marks import marked,spans,bg,yellow
from engine import TYPES,COLUMNS
import json
labels={'name':'名称','base':'所在目录','size':'大小','type':'类型','modified':'最后修改日期','created':'创建日期'}
columns={}
settings=os.path.join(STORE,'sort.json')
order='modified';desc=True
if '--smoke' not in sys.argv:
    try:
        with open(settings) as f:key,direction=json.load(f)
        if key in labels:order,desc=key,bool(direction)
    except (ValueError,TypeError,OSError):pass
def headings():
    for k,col in columns.items():
        v(col,'setTitle:',string(labels[k]+((' ▼' if desc else ' ▲') if k==order else '')))
def sortby(t,col):
    global order,desc
    k=text(m(col,'identifier'))
    desc=not desc if order==k else k in ('modified','created','size')
    order=k;headings();request()
    if '--smoke' not in sys.argv:
        with open(settings,'w') as f:json.dump([order,desc],f)
def selected():
    a=m(table,'selectedRowIndexes')
    i=m(a,'firstIndex',r=I)
    while 0<=i<len(rows):
        yield i
        i=m(a,'indexGreaterThanIndex:',I(i),r=I)
def filename(i):return os.path.join(rows[i][2],rows[i][0])
def fileurl(i):return m('NSURL','fileURLWithPath:isDirectory:',string(filename(i)),B(rows[i][4]))
def actionRows(sender):
    if sender and m(sender,'isKindOfClass:',C('NSMenuItem'),r=B) and m(sender,'menu')==popup:
        i=m(table,'clickedRow',r=I)
        if 0<=i<len(rows) and not m(table,'isRowSelected:',I(i),r=B):return [i]
    return list(selected())
def copyfiles(sender=None):
    ids=actionRows(sender)
    if not ids:return
    a=m('NSMutableArray','array')
    for i in ids:v(a,'addObject:',fileurl(i))
    pb=m('NSPasteboard','generalPasteboard');v(pb,'clearContents');v(pb,'writeObjects:',a)
def preview(sender=None):
    ids=actionRows(sender)
    if ids:subprocess.Popen(['/usr/bin/qlmanage','-p',filename(ids[0])],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def hide(*_):v(window,'orderOut:',None)
def switch():
    if m(window,'isKeyWindow',r=B):hide()
    else:show()
def login(*_):
    subprocess.Popen(['/usr/bin/open','x-apple.systempreferences:com.apple.LoginItems-Settings.extension'])
def controls():
    global popup,statusitem
    popup=obj('NSMenu')
    for title,key in [('打开','openFile:'),('快速预览','preview:'),('在访达显示','reveal:'),('复制文件','copyFiles:'),('复制路径','copyPath:')]:
        it=m(popup,'addItemWithTitle:action:keyEquivalent:',string(title),S(key),string(''))
        v(it,'setTarget:',delegate)
    v(table,'setMenu:',popup)
    v(table,'setAllowsMultipleSelection:',B(True))
    v(table,'setDraggingSourceOperationMask:forLocal:',I(1),B(False))
    v(table,'setDelegate:',delegate)
    v(table,'setAutosaveName:',string('QuickFindColumns06'))
    v(table,'setAutosaveTableColumns:',B(True))
    if '--smoke' in sys.argv:return
    statusitem=m(m('NSStatusBar','systemStatusBar'),'statusItemWithLength:',D(-1))
    m(statusitem,'retain')
    btn=m(statusitem,'button')
    v(btn,'setTitle:',string('快找'))
    menu=obj('NSMenu')
    for title,key in [('显示快找','focusSearch:'),('登录时打开…（系统设置）','login:'),('退出快找','quitApp:')]:
        it=m(menu,'addItemWithTitle:action:keyEquivalent:',string(title),S(key),string(''))
        v(it,'setTarget:',delegate)
    v(statusitem,'setMenu:',menu)
def keydown(me,cmd,event):
    code=m(event,'keyCode',r=c.c_ushort)
    if code==49:preview()
    elif code==53:hide()
    elif code in (36,76):openfile()
    elif code==8 and m(event,'modifierFlags',r=I)&(1<<20):copyfiles()
    else:defaultkey(me,cmd,event)
def maketable():
    global defaultkey
    parent=C('NSTableView')
    cls6=newclass(parent,b'QuickFindTable',0)
    proto=c.CFUNCTYPE(None,P,P,P)
    defaultkey=proto(bind(lib,'class_getMethodImplementation',P,P,P)(parent,S('keyDown:')))
    callback=proto(keydown);keep.append(callback)
    assert method(cls6,S('keyDown:'),callback,b'v@:@')
    register(cls6)
    return box('QuickFindTable',0,0,920,407)
def sizefmt(n):
    if n is None:return '—'
    for unit in ['B','KB','MB','GB','TB']:
        if n<1024 or unit=='TB':return f'{n:.0f} B' if unit=='B' else f'{n:.1f} {unit}'
        n/=1024

def main():
    global kind
    global app,window,field,table,status,scope,roots,hidden,packages,delegate,service,filterpath,dirs,menuBtn,scroll,tip
    app=m('NSApplication','sharedApplication')
    v(app,'setActivationPolicy:',I(0))
    service=Service()
    roots,hidden,packages=config() if '--smoke' not in sys.argv else ([],False,False)
    callbacks=[('tableView:didClickTableColumn:',sortby,None,[P,P],b'v@:@@'),
        ('tableView:pasteboardWriterForRow:',lambda t,i:fileurl(i),P,[P,I],b'@@:@q'),('control:textView:doCommandBySelector:',command,B,[P,P,P],b'B@:@@:'),('numberOfRowsInTableView:',lambda t:len(rows),I,[P],b'q@:@'),
        ('tableView:objectValueForTableColumn:row:',value,P,[P,P,I],b'@@:@@q'),
        ('applicationShouldHandleReopen:hasVisibleWindows:',lambda a,b:show() or True,B,[P,B],b'B@:@B'),
        ('applicationWillTerminate:',lambda a:service.stop.set(),None,[P],b'v@:@')]
    for name,fn in [('login',login),('preview',preview),('copyFiles',copyfiles),('submit',submit),('tick',tick),('toggle',toggle),('changed',request),('controlTextDidChange',request),('openFile',openfile),('reveal',reveal),('copyPath',copy),('focusSearch',show),('quitApp',quitapp)]:
        callbacks.append((name+':',fn,None,[P],b'v@:@'))
    delegate=target(callbacks)
    v(app,'setDelegate:',delegate)
    bar=obj('NSMenu')
    for label,entries in [('QuickFind',[('显示快找','focusSearch:','f'),('关闭窗口','performClose:','w'),('退出快找','quitApp:','q')]),('编辑',[('剪切','cut:','x'),('拷贝','copy:','c'),('粘贴','paste:','v'),('全选','selectAll:','a')]),('文件',[('打开','openFile:','o'),('在访达显示','reveal:','r'),('复制路径','copyPath:','l')])]:
        mi=obj('NSMenuItem')
        sub=m(m('NSMenu','alloc'),'initWithTitle:',string(label))
        v(bar,'addItem:',mi);v(mi,'setSubmenu:',sub)
        for title,action,key in entries:
            if action=='openFile:':key='\r'
            item=m(sub,'addItemWithTitle:action:keyEquivalent:',string(title),S(action),string(key))
            if action not in ('performClose:','cut:','copy:','paste:','selectAll:'):v(item,'setTarget:',delegate)
    v(app,'setMainMenu:',bar)
    window=m(m('NSWindow','alloc'),'initWithContentRect:styleMask:backing:defer:',Rect(0,0,920,570),I(15),I(2),B(False))
    v(window,'setReleasedWhenClosed:',B(False))
    v(window,'setTitle:',string('快找   ·   QuickFind'))
    v(window,'setMinSize:',Size(825,390))
    v(window,'center')
    m(window,'setFrameAutosaveName:',string('QuickFind03'),r=B)
    content=m(window,'contentView')
    def place(widget,mask):
        v(widget,'setAutoresizingMask:',I(mask));v(content,'addSubview:',widget)
        return widget
    def label(x,y,w,t,mask):
        l=m('NSTextField','labelWithString:',string(t))
        v(l,'setFrame:',Rect(x,y,w,21))
        v(l,'setTextColor:',m('NSColor','secondaryLabelColor'))
        v(l,'setLineBreakMode:',I(5))
        return place(l,mask)
    def button(x,y,w,title,action,mask,check=False):
        b=m('NSButton','checkboxWithTitle:target:action:' if check else 'buttonWithTitle:target:action:',string(title),delegate,S(action+':'))
        v(b,'setFrame:',Rect(x,y,w,30))
        return place(b,mask)
    field=place(box('NSSearchField',20,516,880,34),10)
    v(field,'setControlSize:',I(3))
    v(field,'setFont:',m('NSFont','systemFontOfSize:',D(18)))
    v(field,'setPlaceholderString:',string('搜索文件名    例如   智能体  试点  ext:docx'))
    v(field,'setDelegate:',delegate)
    v(field,'setTarget:',delegate);v(field,'setAction:',S('submit:'))
    v(field,'setSendsSearchStringImmediately:',B(False))
    v(field,'setSendsWholeSearchString:',B(True))
    button(15,473,102,'复制路径','copyPath',12)
    button(120,473,143,'在访达显示  ⌘R','reveal',12)
    button(265,473,75,'预览','preview',12)
    kind=place(m(m('NSPopUpButton','alloc'),'initWithFrame:pullsDown:',Rect(341,473,145,30),B(False)),10)
    for name in TYPES:v(kind,'addItemWithTitle:',string(name))
    v(kind,'setTarget:',delegate);v(kind,'setAction:',S('changed:'))
    menuBtn=kind
    v(menuBtn,'setToolTip:',string('从 / 开始，跳过虚拟设备、系统重复挂载和无权读取的目录。'))
    filterpath=button(503,473,93,'匹配路径','changed',9,True)
    dirs=button(601,473,94,'仅文件夹','changed',9,True)
    scope=button(698,473,100,'隐藏文件','toggle',9,True)
    tip=button(802,473,106,'应用包内部','toggle',9,True)
    v(scope,'setState:',I(hidden));v(tip,'setState:',I(packages))
    scroll=place(box('NSScrollView',0,55,920,407),18)
    v(scroll,'setHasHorizontalScroller:',B(True))
    v(scroll,'setHasVerticalScroller:',B(True));v(scroll,'setAutohidesScrollers:',B(True))
    table=maketable()
    for key,title,width in [('name','名称',246),('base','所在目录',174),('type','类型',64),('size','大小',78),('modified','最后修改日期',148),('created','创建日期',148)]:
        col=m(m('NSTableColumn','alloc'),'initWithIdentifier:',string(key))
        v(col,'setTitle:',string(title));v(col,'setWidth:',D(width))
        v(col,'setMinWidth:',D(144 if key in ('modified','created') else 54));v(col,'setEditable:',B(False))
        v(m(col,'dataCell'),'setLineBreakMode:',I(5))
        columns[key]=col
        v(table,'addTableColumn:',col)
    headings();controls()
    v(table,'setUsesAlternatingRowBackgroundColors:',B(True))
    v(table,'setColumnAutoresizingStyle:',I(1))
    v(table,'setRowHeight:',D(24))
    v(table,'setDataSource:',delegate)
    v(table,'setTarget:',delegate);v(table,'setDoubleAction:',S('openFile:'))
    v(scroll,'setDocumentView:',table)
    status=label(20,16,750,'正在读取本机索引…',34)
    button(804,11,99,'打开  ↩','openFile',33)
    v(window,'setInitialFirstResponder:',field)
    v(app,'setApplicationIconImage:',m(m('NSImage','alloc'),'initWithContentsOfFile:',string(os.path.join(os.path.dirname(__file__),'QuickFind.icns'))))
    v(app,'finishLaunching')
    try:active=hotkey(switch)
    except Exception:active=False
    if active:v(window,'setTitle:',string('快找   ·   QuickFind      ⌥ Space'))
    else:v(window,'setTitle:',string('快找   ·   QuickFind      ⌘ F'))
    timer=m('NSTimer','scheduledTimerWithTimeInterval:target:selector:userInfo:repeats:',D(.1),delegate,S('tick:'),None,B(True))
    v(timer,'setTolerance:',D(.03))
    reload()
    show()
    if '--smoke' in sys.argv:
        assert all((window,field,table,delegate,app,scroll,menuBtn,status))
        from indexer import rows as buildrows
        service.blocks['demo']=(buildrows('/tmp',[('快找.docx',False),('快找.txt',False)]),)
        v(field,'setStringValue:',string('快找 ext:docx'))
        request()
        for _ in range(100):
            time.sleep(.01)
            tick()
            if current():break
        assert current()=='/tmp/快找.docx',current()
        assert m(table,'numberOfRows',r=I)==1
        sample='🔎AI驱动的安全研究 安全.PpTx'
        service.blocks['demo']=(buildrows('/tmp/安全',[(sample,False)]),)
        v(field,'setStringValue:',string('AI 安全 PPT'))
        request()
        for _ in range(100):
            time.sleep(.01);tick()
            if shown==service.version:break
        assert len(rows)==1 and rows[0][0]==sample
        col=m(m(table,'tableColumns'),'objectAtIndex:',I(0))
        cell=m(table,'preparedCellAtColumn:row:',I(0),I(0))
        attr=m(cell,'attributedStringValue')
        assert text(m(attr,'string'))==sample
        hits=spans(sample,'AI 安全 PPT')
        assert len(hits)==4 and hits[0]==(2,2)
        for pos,length in hits:
            color=m(attr,'attribute:atIndex:effectiveRange:',bg,I(pos),None)
            assert color and m(color,'isEqual:',yellow,r=B),(pos,color)
        assert not m(attr,'attribute:atIndex:effectiveRange:',bg,I(4),None)
        assert spans('café.txt','CAFÉ')==[(0,5)]
        print('Yellow keyword highlight OK',hits)
        sample=list(buildrows('/tmp',[(str(i),False) for i in range(400)]))
        present(sample,True)
        v(table,'scrollRowToVisible:',I(210))
        v(table,'selectRowIndexes:byExtendingSelection:',m('NSIndexSet','indexSetWithIndex:',I(205)),B(False))
        clip=m(scroll,'contentView')
        y=bounds(clip).y
        step=m(table,'rowHeight',r=D)+m(table,'intercellSpacing',r=Size).h
        present([sample[-1]]+sample[:-1],False)
        assert current()=='/tmp/205'
        assert abs(bounds(clip).y-y-step)<1,(y,bounds(clip).y,step)
        assert dates(time.time(),0)[0]!='—'
        before=bounds(clip).y
        top=int(before/step)
        batch=list(rows)
        gone=batch.pop(top)
        present(batch,False)
        assert abs(bounds(clip).y-before+step)<1
        batch=list(rows)
        batch.insert(0,batch.pop(int(bounds(clip).y/step)))
        present(batch,False)
        assert abs(bounds(clip).y-before+step)<1
        assert current()=='/tmp/205'
        print('scroll PASS',y,bounds(clip).y)
        sortby(table,columns['name'])
        assert order=='name' and not desc
        sortby(table,columns['name'])
        assert desc
        print('window + table + search ready, hotkey',active,flush=True);return
    v(app,'run')
class Size(c.Structure):
    _fields_=[('w',D),('h',D)]
rows=[]
shown=-1
visibleQuery=""
visiblePath=False
def show(*_):
    service.check()
    v(app,'activateIgnoringOtherApps:',B(True));v(window,'makeKeyAndOrderFront:',None)
    v(window,'makeFirstResponder:',field);v(field,'selectText:',None)
def quitapp(*_):v(app,'terminate:',None)
def setstatus(s):
    v(status,'setStringValue:',string(s))
    v(status,'setToolTip:',string(s+'\n'+'\n'.join(f'{p}  {n}' for p,n in service.notes.items())))
def reload():
    global rows
    rows=[]
    v(table,'reloadData')
    service.load(roots,hidden,packages)
    setstatus('正在载入本机索引…')
def change():
    save(roots,hidden,packages)
    reload()
def toggle(*_):
    global hidden,packages
    hidden=bool(m(scope,'state',r=I));packages=bool(m(tip,'state',r=I))
    change()
def command(control,editor,action):
    if action==S('cancelOperation:'):hide();return True
    if action==S('moveDown:') and rows:
        v(window,'makeFirstResponder:',table)
        return True
    if action==S('insertNewline:'):
        openfile()
        return True
    return False
def submit(*_):
    ev=m(app,'currentEvent')
    if m(ev,'type',r=I)==10 and m(ev,'keyCode',r=c.c_ushort) in (36,76):openfile()
def request(*_):
    if _:service.check()
    service.request(*query())
lastQuery=None
pending=False
nextSync=0
def query():
    return text(m(field,'stringValue')),bool(m(filterpath,'state',r=I)),bool(m(dirs,'state',r=I)),text(m(kind,'titleOfSelectedItem')),order,desc

def present(new,reset):
    global rows
    clip=m(scroll,'contentView')
    rect=bounds(clip)
    step=m(table,'rowHeight',r=D)+m(table,'intercellSpacing',r=Size).h
    first=max(0,int(rect.y/step))
    ids=[] if reset else list(selected())
    def locate(old,fallback):
        if not 0<=old<len(rows):return fallback
        return slots.get((rows[old][2],rows[old][0]),fallback)
    if not reset and len(rows)==len(new) and all(a is b for a,b in zip(rows,new)):
        v(table,'setNeedsDisplay:',B(True))
        return
    wanted={(rows[i][2],rows[i][0]) for i in ids}
    visible=range(first,min(len(rows),first+max(1,int(rect.h/step)))) if not reset else ()
    for i in visible:wanted.add((rows[i][2],rows[i][0]))
    slots={}
    if wanted:
        for i,r in enumerate(new):
            if (r[2],r[0]) in wanted:slots[(r[2],r[0])]=i
            if len(slots)==len(wanted):break
    targets=[0] if reset else [locate(i,-1) for i in ids]
    shifts=sorted(locate(i,-1)-i for i in visible if locate(i,-1)>=0)
    anchor=first+(shifts[len(shifts)//2] if shifts else 0)
    rows=new
    v(table,'reloadData')
    indexes=m('NSMutableIndexSet','indexSet')
    for i in targets:
        if 0<=i<len(rows):v(indexes,'addIndex:',I(i))
    v(table,'selectRowIndexes:byExtendingSelection:',indexes,B(False))
    if reset:
        if rows:v(table,'scrollRowToVisible:',I(0))
    else:
        v(clip,'scrollToPoint:',Point(rect.x,rect.y+(anchor-first)*step))
        v(scroll,'reflectScrolledClipView:',clip)

@lru_cache(512)
def dates(mt,bt):
    def fmt(t):
        if not t:return '—'
        try:return time.strftime('%Y-%m-%d %H:%M',time.localtime(t))
        except (OSError,ValueError,OverflowError):return '—'
    return fmt(mt),fmt(bt)

held=None
lastXY=None
quietUntil=0
def tick(*_):
    global held,lastXY,quietUntil
    global rows,shown,visibleQuery,visiblePath
    global lastQuery,pending,nextSync
    while True:
        try:event=service.events.get_nowait()
        except queue.Empty:break
        if event[0]=='data':
            _,e,p,blocks,n=event
            if e!=service.epoch:continue
            service.blocks[p]=blocks;service.notes[p]=n
            pending=True
        elif event[1]==service.version:
            held=event
    now=time.monotonic()
    pos=bounds(m(scroll,'contentView'))
    xy=(pos.x,pos.y)
    if xy!=lastXY:
        lastXY=xy
        quietUntil=now+.45
    if held and held[1]!=service.version:held=None
    if held and (query()!=lastQuery or now>=quietUntil):
        _,shown,new,ms=held
        held=None
        key=query()
        visibleQuery,visiblePath=key[:2]
        dates.cache_clear()
        present(new,key!=lastQuery)
        lastQuery=key
        setstatus(f'{len(rows):,} 项   ·   {ms:.0f} ms   ·   '+(' / '.join(dict.fromkeys(service.notes.values())) or '本机'))
    if pending and time.monotonic()>=nextSync and (shown==service.version or not rows):
        pending=False
        nextSync=time.monotonic()+1
        request()
def value(t,col,i):
    if not 0<=i<len(rows):return string('')
    n,k,p,_,d,size,mt,bt,typ=rows[i]
    key=text(m(col,'identifier'))
    if key=='type':return string(typ)
    if key=='size':return string(sizefmt(size))
    if key in ('modified','created'):
        return string(dates(mt,bt)[key=='created'])
    isname=key=='name'
    return marked((('▸   ' if d else '')+n) if isname else p,visibleQuery if isname or visiblePath else '',isname)
def current():
    i=m(table,'selectedRow',r=I)
    if 0<=i<len(rows):
        row=rows[i]
        return os.path.join(row[2],row[0])
def copy(sender=None):
    p='\n'.join(filename(i) for i in actionRows(sender))
    if p:
        pb=m('NSPasteboard','generalPasteboard')
        v(pb,'clearContents');v(pb,'setString:forType:',string(p),string('public.utf8-plain-text'))
def openfile(sender=None):launch(False,sender)
def reveal(sender=None):launch(True,sender)
def launch(reveal,sender):
    if query()!=lastQuery:return
    ids=actionRows(sender)
    if not ids:return
    p=filename(ids[0])
    if not os.path.lexists(p):setstatus('文件已移动或暂时不可访问');return
    real=os.path.realpath(p)
    inside=any(os.path.commonpath([r,real])==r for r in roots)
    safe=('.doc','.docx','.xls','.xlsx','.ppt','.pptx','.pdf','.txt','.jpg','.jpeg','.png','.md','.csv','.heic','.mov','.mp4','.mp3','.webp')
    if not inside or os.path.islink(p) or not (p.lower().endswith(safe) or (os.path.isdir(p) and not p.lower().endswith(('.app','.pkg','.bundle','.workflow','.plugin')))):reveal=True
    subprocess.Popen(['/usr/bin/open']+(['-R'] if reveal else [])+[p])
if __name__=='__main__':
    if '--check' in sys.argv:
        assert text(string('测试'))=='测试'
        print('QuickFind runtime ready')
    else:main()
