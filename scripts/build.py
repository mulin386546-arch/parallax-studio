"""Produce an offline presentation from the job's story.json. Python >=3.8, standard library only."""
import argparse
from transparency import verify
import json
import math
import struct
import base64
from pathlib import Path

def check(condition, msg):
    if not condition:
        raise ValueError(msg)

def word(x,key):
    check(isinstance(x,str) and x.strip(),key+' 须为非空文字')
    return x

def scalar(x):
    return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)

def vec(value,n):
    return isinstance(value,list) and len(value)==n and all(scalar(a) for a in value)

def color(v):
    return isinstance(v,str) and len(v)==7 and v[0]=='#' and all(c in '0123456789abcdefABCDEF' for c in v[1:])

def rows(x,key,minrows,maxrows,sizes):
    a=x.get(key,[])
    check(isinstance(a,list) and minrows<=len(a)<=maxrows,key+' 需要 '+str(minrows)+' 到 '+str(maxrows)+' 组')
    for i,r in enumerate(a):
        check(isinstance(r,list) and len(r) in sizes and all(isinstance(t,str) or scalar(t) for t in r),key+' 第 '+str(i+1)+' 行格式有误')
    return a

def validate(data):
    check(isinstance(data,dict),'story.json 应为对象')
    for k in ('name','category'):
        word(data.get(k),k)
    check(color(data.get('accent','#ff742f')),'accent 需要 #RRGGBB')
    check('files' not in data,'files 由打包程序创建，请删除此字段')
    for x in ('hero','overview','insights','process','details','result','review','end'):
        s=data.get(x)
        check(isinstance(s,dict),'缺少章节 '+x)
        for field in ('title','kicker'):
            word(s.get(field),x+'.'+field)
    f=data['details']
    word(data['overview'].get('body'),'overview.body')
    rows(data['overview'],'facts',0,6,{2})
    for v in rows(data['insights'],'rows',1,3,{2}):
        if scalar(v[1]):check(0<=v[1]<=100,'洞察页数字按百分比处理，其他单位请改用字符串')
    rows(data['process'],'steps',1,4,{3})
    rows(f,'facts',0,4,{2,3})
    check(isinstance(f.get('items'),list) and 1<=len(f['items'])<=4,'details.items 需 1 到 4 项')
    for it in f['items']:
        for k in ('label','title','body'):
            word(it.get(k),'details.items.'+k)
        check(vec(it.get('turn',[0,0,0]),3),'turn 应为三维旋转角数组')
        check(scalar(it.get('zoom',1)) and scalar(it.get('size',0)),'zoom 和 size 需为数值')
    for r in rows(data['result'],'rows',1,4,{2,4}):
        if len(r)==4:check(all(scalar(v) and v>=0 for v in r[2:]),'对比图数值应为非负数')
    rows(data['review'],'items',1,3,{2})
    check(isinstance(data['end'].get('items'),list) and 1<=len(data['end']['items'])<=3,'end.items 需 1 到 3 条')
    for line in data['end']['items']:word(line,'end.items')
    u=data.get('product')
    check(isinstance(u,dict) and (u.get('image') or u.get('glb') or u.get('parts')),'请指定 product.image 或 product.glb 或 product.parts')
    check(not (u.get('glb') and u.get('parts')),'请在模型和概念几何中二选一')
    for k in ('scale','openScale','padding','aspect','layerScale'):
        check(scalar(u.get(k,1)) and u.get(k,1)>0,'product.'+k+' 应为正数')
    check(vec(u.get('rotation',[0,0,0]),3),'product.rotation 需要三个角度')
    check(isinstance(u.get('views',[]),list),'product.views 是图片文件名数组')
    check(isinstance(u.get('split',{}),dict) and all(vec(v,3) for v in u.get('split',{}).values()),'product.split 应为节点名与偏移数组的映射')
    check(len(u.get('parts',[]))<=150,'单个产品的部件建议合并至 150 组以内')
    for i,j in enumerate(u.get('parts',[])):
        prefix='部件 '+str(i+1)
        kind=j.get('shape')
        check(kind in ('cylinder','ellipsoid','ring','lathe','rounded','box','tube'),prefix+' 形状不支持')
        check(color(j.get('color','#999999')),prefix+' 颜色应为 #RRGGBB')
        for key in ('at','out','rotation'):
            check(vec(j.get(key,[0,0,0]),3),prefix+'.'+key+' 需要 3 个数值')
        if kind in ('tube','lathe'):
            check(len(j.get('path',[]))>=2 and all(vec(v,2 if kind=='lathe' else 3) for v in j['path']),prefix+' 路径格式不对')
        elif kind=='ring':check(vec(j.get('size'),2) or vec(j.get('size'),3),prefix+' 需要主半径和管半径')
        else:check(vec(j.get('size'),3),prefix+' 需要 3 个尺寸')
    for name,c in u.get('crops',{}).items():
        check(isinstance(c,list) and len(c)==5 and isinstance(c[0],str) and vec(c[1:],4),'crops 条目应为 [图片名,x,y,宽,高]')
        check(0<=c[1]<100 and 0<=c[2]<100 and 0<c[3]<=100.001-c[1] and 0<c[4]<=100.001-c[2],'crops 区域超出图片')
    for layer in u.get('layers',[]):
        check(isinstance(layer,dict) and layer.get('image'),'layer 需要 image')
        if 'mask' in layer:check(len(layer['mask'])>=3 and all(vec(pt,2) and all(0<=m<=100 for m in pt) for pt in layer['mask']),'mask 须为百分比点数组')

def protect(d):
    u=d['product']
    cfg=d.setdefault('studio',{})
    cfg['verified']=False
    u['flat']=False
    check(not u.get('crops'),'请先按视角分别提取透明 PNG，禁止在展示区直接使用拼图裁切')
    check(not u.get('motion'),'悬浮区不接受无透明通道的 MP4，请使用独立透明分层素材')

    if u.get('parts') and u.get('conceptApproved') is not True:
        check(u.get('image') or u.get('glb'),'请提供产品主图或模型。概念建模须单独获得用户同意。')
        u.pop('parts')
        print('已忽略未批准的概念几何，保留真实素材')
    if u.get('image') and u.get('glb') and u.get('modelApproved') is not True:
        u.pop('glb')
        print('模型尚未确认，优先使用主图')
    if not u.get('glb') and not u.get('parts'):
        u.pop('split',None)
        u['views']=list(dict.fromkeys(x for x in u.get('views',[]) if x!=u.get('image')))
        for key,spec in u.get('crops',{}).items():
            check(len(spec)==5 and vec(spec[1:],4),'裁切格式错误 '+key)
            _,x,y,w,h=spec
            check(min(x,y)>=0 and min(w,h)>0 and x+w<=100 and y+h<=100,'裁切超出图片 '+key)
    if u.get('motion'):
        check(u.get('image') and not (u.get('parts') or u.get('glb')),'视频需搭配照片模式')
        check(not (u.get('exploded') or u.get('layers')),'视频与分层或爆炸图请选择一种')
        check(u.get('motionApproved') is True,'请先确认视频外观与原图一致')
    if not (u.get('layers') or u.get('exploded') or u.get('parts') or u.get('split') or u.get('motion')):
        cfg['split']=False
    cfg['medium']='GLB 模型' if u.get('glb') else '概念几何' if u.get('parts') else '原图与视频' if u.get('motion') else '多视角图片' if u.get('views') else '单图视差'

def assets(d):
    u=d['product']
    return list(dict.fromkeys(u.get('crops',{}).get(v,[v])[0] for v in [u.get('reference'),u.get('motion'),u.get('image'),u.get('glb'),u.get('exploded'),*u.get('views',[]),*[i.get('image') for i in u.get('layers',[])],*[i.get('image') for i in d['details']['items']]] if v))

def filetype(b,model):
    if model:
        check(b[:4]==b'glTF' and struct.unpack_from('<I',b,4)[0]==2,'模型须为 GLB 2.0')
        size=struct.unpack_from('<I',b,12)[0]
        obj=json.loads(b[20:20+size].decode('utf-8'))
        for x in obj.get('images',[])+obj.get('buffers',[]):
            check(not x.get('uri') or x['uri'].startswith('data:'),'请把纹理和几何全部内嵌进 GLB 文件')
        check(not set(obj.get('extensionsRequired',[])) & {'KHR_draco_mesh_compression','EXT_meshopt_compression','KHR_texture_basisu'},'请另存为无 Draco、Meshopt、KTX2 压缩的普通 GLB')
        return 'model/gltf-binary'
    if b[:8]==b'\x89PNG\r\n\x1a\n':return 'image/png'
    if b[:3]==b'\xff\xd8\xff':return 'image/jpeg'
    if b[:4]==b'RIFF' and b[8:12]==b'WEBP':return 'image/webp'
    raise ValueError('图片只支持 PNG / JPEG / WebP，请先转换格式')

def wrap(tmpl,v):
    p=Path(__file__).resolve().parents[1]
    shell=(p/"assets/studio.html").read_text()
    return shell.replace("__BASE__",json.dumps(tmpl,ensure_ascii=False).replace("<",r"\u003c")).replace("__DATA__",v,1)
def build(src,out,check_only=False):
    data=json.loads(src.read_text(encoding='utf-8-sig'))
    protect(data)
    validate(data)
    base=src.resolve().parent
    data['files']={}
    base_product=data['product']
    ref=base_product.pop('reference',None)
    shown=set(assets(data))
    if ref:base_product['reference']=ref
    for key in assets(data):
        word(key,'图片或模型文件名')
        p=(base/key).resolve()
        check(not Path(key).is_absolute() and base in p.parents and p.is_file(),'找不到相对路径或文件超出工作目录 '+key)
        content=p.read_bytes()
        if key in shown and key!=base_product.get('glb'):
            verify(content,key)
        if key==data['product'].get('motion'):
            check(content[4:8]==b'ftyp' and p.suffix.lower()=='.mp4','视频须为 MP4')
            mime='video/mp4'
        else:
            mime=filetype(content,key==data['product'].get('glb'))
        data['files'][key]='data:'+mime+';base64,'+base64.b64encode(content).decode('ascii')
    u=data['product']
    if u.get('image'):
        ref=u.get('reference') or u['image']
        key=u.get('crops',{}).get(ref,[ref])[0]
        data['files']['@original']=data['files'][key]
        if key not in shown:del data['files'][key]
        u['reference']='@original'
    tmpl=(Path(__file__).resolve().parents[1]/'assets'/'stage.html').read_text(encoding='utf-8')
    check(tmpl.count('__STORY_PAYLOAD__')==1,'请使用随包提供的 stage.html')
    v=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    if not check_only:
        check(out and out.suffix.lower()=='.html','输出文件名应以 .html 结尾')
        with out.open('x',encoding='utf-8') as file:
            file.write(wrap(tmpl,v))
    print('结构检查通过 · 8 幕 ·',len(data['files']),'份内嵌素材 ·',('仅检查' if check_only else out.name))
    u=data['product']
    if u.get('glb') and not u.get('split'):print('模型未指定分组，第四幕只能做整机展示。')
    if (u.get('glb') or u.get('parts')) and not u.get('image'):print('无备用产品图，三维呈现需要浏览器支持 WebGL。')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('story',type=Path)
    parser.add_argument('output',nargs='?',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:build(args.story,args.output,args.check)
    except (OSError,ValueError,TypeError,KeyError,struct.error,AttributeError) as ex:
        parser.exit(1,'未生成文件。'+str(ex)+'\n')

