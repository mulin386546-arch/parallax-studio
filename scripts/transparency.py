"""Validate actual alpha on an isolated RGBA product, including its perimeter."""
import struct,zlib

def verify(b,key):
    def reject():
        raise ValueError(key+' 未通过透明主体检查。请先去背景，四周留透明边距，导出非交错 RGBA 8 位 PNG。')
    if len(b)<33 or b[:8]!=b'\x89PNG\r\n\x1a\n' or b[24:29]!=bytes([8,6,0,0,0]):reject()
    w,h=struct.unpack('>II',b[16:24])
    if min(w,h)<8 or w*h>25000000:reject()
    i=8; buf=bytearray()
    while i+12<=len(b):
        n=int.from_bytes(b[i:i+4],'big')
        kind=b[i+4:i+8]
        if kind==b'acTL':reject()
        if kind==b'IDAT':buf.extend(b[i+8:i+8+n])
        i+=12+n
    size=h*(4*w+1)
    try:
        dec=zlib.decompressobj()
        pixels=dec.decompress(buf,size+1)
    except zlib.error:reject()
    if len(pixels)!=size or not dec.eof:reject()
    up=bytearray(w);clear=solid=edge=0
    for y in range(h):
        pos=y*(4*w+1);f=pixels[pos]
        if f>4:reject()
        row=bytearray(pixels[pos+4:pos+4*w+1:4])
        if f:
            a=c=0
            for x,v in enumerate(row):
                t=up[x]
                if f==4:
                    l=abs(t-c);m=abs(a-c);r=abs(a+t-2*c)
                    pred=a if l<=m and l<=r else t if m<=r else c
                else:pred=a if f==1 else t if f==2 else (a+t)//2
                a=row[x]=(v+pred)&255;c=t
        clear+=row.count(0);solid+=sum(v>100 for v in row)
        edge+=sum(v>16 for v in (row if y in (0,h-1) else row[::w-1]))
        up=row
    if clear<w*h*.04 or solid<w*h*.001 or edge>.02*(w+h):reject()
