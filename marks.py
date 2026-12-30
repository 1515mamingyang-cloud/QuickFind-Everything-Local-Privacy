from cocoa import *
from indexer import norm
import unicodedata
class Range(c.Structure):
    _fields_=[('start',c.c_ulong),('length',c.c_ulong)]
bg=P.in_dll(appkit,'NSBackgroundColorAttributeName')
fg=P.in_dll(appkit,'NSForegroundColorAttributeName')
yellow=m('NSColor','colorWithSRGBRed:green:blue:alpha:',D(1),D(.88),D(.21),D(1))
m(yellow,'retain')
black=m('NSColor','blackColor')
@lru_cache(64)
def tokens(q):
    words=norm(q).split()
    return tuple(dict.fromkeys(w for w in words if not w.startswith('ext:'))),tuple('.'+w[4:].lstrip('.') for w in words if w.startswith('ext:') and w[4:])
def spans(source,query,isname=True):
    words,extensions=tokens(query)
    line=norm(source)
    hits=[]
    for token in words:
        start=0
        while True:
            pos=line.find(token,start)
            if pos<0:break
            hits.append((pos,pos+len(token)))
            start=pos+1
    if isname:
        for ext in extensions:
            if line.endswith(ext):hits.append((len(line)-len(ext)+1,len(line)))
    if not hits:return []
    merged=[]
    for a,b in sorted(hits):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    if len(source)==len(line) and source.isascii():return [(a,b-a) for a,b in merged]
    # Translate normalized matches back to Cocoa's UTF-16 units.
    units=[0]
    for ch in source:units.append(units[-1]+1+(ord(ch)>65535))
    if len(source)==len(line) and unicodedata.is_normalized('NFC',source):
        return [(units[a],units[b]-units[a]) for a,b in merged]
    from bisect import bisect_left,bisect_right
    lengths=[len(norm(source[:i])) for i in range(len(source)+1)]
    result=[]
    for a,b in merged:
        start=bisect_right(lengths,a)-1
        end=bisect_left(lengths,b)
        if end<len(lengths) and lengths[end]==b:end=bisect_right(lengths,b)-1
        result.append((units[start],units[end]-units[start]))
    return result
def marked(source,query,isname):
    s=string(source)
    if not query:return s
    ranges=spans(source,query,isname)
    if not ranges:return s
    attr=m(m('NSMutableAttributedString','alloc'),'initWithString:',s)
    for pos,length in ranges:
        v(attr,'addAttribute:value:range:',bg,yellow,Range(pos,length))
        v(attr,'addAttribute:value:range:',fg,black,Range(pos,length))
    return m(attr,'autorelease')
