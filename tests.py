import os,sys,tempfile,threading,time,queue
from pathlib import Path
sys.path.insert(0,os.path.abspath('.'))
import engine,indexer
from engine import find
from indexer import Catalog
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp).resolve()/'目录'
 sub=root/'a'/'b';sub.mkdir(parents=True)
 exts='doc docx docm xls xlsx xlsm ppt pptx pdf wps et dps pages numbers key txt md csv json xml py swift c zip rar 7z gz dmg pkg jpg png heic webp mp4 mov mp3 wav gguf safetensors db sqlite psd dwg xyz tar.gz'.split()
 for e in exts:(sub/('中文 🔍.'+e)).touch()
 for n in ['.hidden','LICENSE','data.tar.gz','~$temp.docx','旧名']:(sub/n).touch()
 for n in ['Foo.app','Foo.photoslibrary','.git']:
    (sub/n).mkdir();(sub/n/'inside').touch()
 def begin(h=False,a=False):
    global stop,cat,q,t
    stop=threading.Event();q=queue.Queue()
    cat=Catalog(str(root),lambda b,n:q.put(b),stop,tmp+'/db'+str(h)+str(a),hidden=h,packages=a)
    t=threading.Thread(target=cat.run,daemon=True);t.start()
    return q.get(timeout=5)
 def end():
    stop.set();t.join(3);assert not t.is_alive()
 data=begin()
 assert all(find(data,'中文 ext:'+e) for e in exts)
 assert len(find(data,'ext:tar.gz'))==2 and not find(data,'.hidden') and len(find(data,'inside'))==1
 assert find(data,'目录 中文',True) and find(data,'a/b/中文',True)
 (sub/'旧名').rename(sub/'新名')
 assert find(q.get(timeout=4),'新名')
 end()
 (sub/'新名').rename(sub/'离线')
 data=begin()
 assert find(data,'新名')
 for i in range(5):
    data=q.get(timeout=5)
    if find(data,'离线'):break
 assert find(data,'离线')
 end()
 data=begin(True,True)
 assert len(find(data,'inside'))==3 and find(data,'.hidden')
 end()
 class Lost:
    stream=True
    def __init__(self,r):self.first=True
    def wait(self,timeout):
        time.sleep(timeout)
        if self.first:self.first=False;return set(),True
        return set(),False
    def close(self):pass
 indexer.Events=Lost
 data=begin(False,True)
 (sub/'离线').rename(sub/'深层丢失')
 for i in range(5):
    data=q.get(timeout=4)
    if find(data,'深层丢失'):break
 assert find(data,'深层丢失') and not find(data,'离线')
 end()
 print('PASS',len(exts),'extensions, hidden, app bundle, rename, restart, lost notification')

from indexer import rows
from datetime import datetime
now=time.time()
data=[rows('/work',[('V10.pdf',False,2048,now,100),('V2.pdf',False,100,200,300),('draft.pdf',False,200,100,None)]),rows('/tmp',[('V2.pdf',False,70,500,600)])]
def names(q='',**kwargs):return [r[0] for r in find(data,q,**kwargs)]
assert names('V',column='name',descending=False)==['V2.pdf','V2.pdf','V10.pdf']
assert names('*.pdf !draft size:>1kb')==['V10.pdf']
assert names('dm:today')==['V10.pdf']
assert names(column='created',descending=False)[-1]=='draft.pdf'
assert names(column='size')[0]=='V10.pdf'
assert names('V',kind='图片')==[]
assert names('"V10.pdf"')==['V10.pdf']
c={}
find(data,'V',cachemap=c)
data[0]=rows('/work',[('V4.pdf',False,2048,now,100)])
assert [r[0] for r in find(data,'V',cachemap=c)]==['V4.pdf','V2.pdf']
print('sort, metadata, filters and incremental updates PASS')
