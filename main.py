import os,sys
sys.path.insert(0,os.path.dirname(os.path.realpath(__file__)))
from cocoa import *
from engine import Service,config,save,find,STORE
import time,subprocess,queue,fcntl
pool=obj('NSAutoreleasePool')
from marks import marked,spans,bg,yellow
def main():
    global app,window,field,table,status,scope,roots,hidden,packages,delegate,service,filterpath,dirs,menuBtn,scroll,tip
    app=m('NSApplication','sharedApplication')
    v(app,'setActivationPolicy:',I(0))
    service=Service()
    roots,hidden,packages=config() if '--smoke' not in sys.argv else ([],False,False)
    callbacks=[('control:textView:doCommandBySelector:',command,B,[P,P,P],b'B@:@@:'),('numberOfRowsInTableView:',lambda t:len(rows),I,[P],b'q@:@'),
        ('tableView:objectValueForTableColumn:row:',value,P,[P,P,I],b'@@:@@q'),
        ('applicationShouldHandleReopen:hasVisibleWindows:',lambda a,b:show() or True,B,[P,B],b'B@:@B'),
        ('applicationWillTerminate:',lambda a:service.stop.set(),None,[P],b'v@:@')]
    for name,fn in [('submit',submit),('tick',tick),('toggle',toggle),('changed',request),('controlTextDidChange',request),('openFile',openfile),('reveal',reveal),('copyPath',copy),('focusSearch',show),('quitApp',quitapp)]:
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
    menuBtn=label(21,476,463,'搜索范围   ·   本机全部可访问目录',10)
    v(menuBtn,'setToolTip:',string('从 / 开始，跳过虚拟设备、系统重复挂载和无权读取的目录。'))
    filterpath=button(503,473,93,'匹配路径','changed',9,True)
    dirs=button(601,473,94,'仅文件夹','changed',9,True)
    scope=button(698,473,100,'隐藏文件','toggle',9,True)
    tip=button(802,473,106,'应用包内部','toggle',9,True)
    v(scope,'setState:',I(hidden));v(tip,'setState:',I(packages))
    scroll=place(box('NSScrollView',0,55,920,407),18)
    v(scroll,'setHasVerticalScroller:',B(True));v(scroll,'setAutohidesScrollers:',B(True))
    table=box('NSTableView',0,0,920,407)
    for key,title,width in [('name','名称',440),('base','所在目录',456)]:
        col=m(m('NSTableColumn','alloc'),'initWithIdentifier:',string(key))
        v(col,'setTitle:',string(title));v(col,'setWidth:',D(width))
        v(col,'setMinWidth:',D(125));v(col,'setEditable:',B(False))
        v(m(col,'dataCell'),'setLineBreakMode:',I(5))
        v(table,'addTableColumn:',col)
    v(table,'setUsesAlternatingRowBackgroundColors:',B(True))
    v(table,'setColumnAutoresizingStyle:',I(1))
    v(table,'setRowHeight:',D(24))
    v(table,'setDataSource:',delegate)
    v(table,'setTarget:',delegate);v(table,'setDoubleAction:',S('openFile:'))
    v(scroll,'setDocumentView:',table)
    status=label(20,16,530,'正在读取本机索引…',34)
    button(552,11,97,'复制路径','copyPath',33)
    button(653,11,145,'在访达显示  ⌘R','reveal',33)
    button(804,11,99,'打开  ↩','openFile',33)
    v(window,'setInitialFirstResponder:',field)
    v(app,'setApplicationIconImage:',m(m('NSImage','alloc'),'initWithContentsOfFile:',string(os.path.join(os.path.dirname(__file__),'QuickFind.icns'))))
    v(app,'finishLaunching')
    try:active=hotkey(show)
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
    service.request(text(m(field,'stringValue')),m(filterpath,'state',r=I),m(dirs,'state',r=I))
def tick(*_):
    global rows,shown,visibleQuery,visiblePath
    dirty=False
    while True:
        try:event=service.events.get_nowait()
        except queue.Empty:break
        if event[0]=='data':
            _,e,p,blocks,n=event
            if e!=service.epoch:continue
            service.blocks[p]=blocks;service.notes[p]=n
            dirty=True
        elif event[1]==service.version:
            _,shown,rows,ms=event
            visibleQuery=text(m(field,"stringValue"))
            visiblePath=bool(m(filterpath,"state",r=I))
            v(table,'reloadData')
            if rows:
                v(table,'selectRowIndexes:byExtendingSelection:',m('NSIndexSet','indexSetWithIndex:',I(0)),B(False))
                v(table,'scrollRowToVisible:',I(0))
            setstatus(f'{len(rows):,} 项   ·   {ms:.0f} ms   ·   '+(' / '.join(dict.fromkeys(service.notes.values())) or '本机'))
    if dirty:request()
def value(t,col,i):
    if not 0<=i<len(rows):return string('')
    n,k,p,_,d=rows[i]
    isname=text(m(col,'identifier'))=='name'
    return marked((('▸   ' if d else '')+n) if isname else p,visibleQuery if isname or visiblePath else '',isname)
def current():
    i=m(table,'selectedRow',r=I)
    if 0<=i<len(rows):
        row=rows[i]
        return os.path.join(row[2],row[0])
def copy(*_):
    p=current()
    if p:
        pb=m('NSPasteboard','generalPasteboard')
        v(pb,'clearContents');v(pb,'setString:forType:',string(p),string('public.utf8-plain-text'))
def openfile(*_):launch(False)
def reveal(*_):launch(True)
def launch(reveal):
    if shown!=service.version:return
    p=current()
    if not p:return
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
