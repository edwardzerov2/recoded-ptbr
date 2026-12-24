import argparse,struct,json,hashlib,re
from pathlib import Path
ROOT=Path(__file__).parent

def u32(d,o=0):return struct.unpack_from('<I',d,o)[0]
def align(n,a=4):return (n+a-1)//a*a

def decompress(d):
 assert d[0]==0x11
 size=u32(d,0)>>8;i=4;out=bytearray()
 if not size: size=u32(d,4);i=8
 while len(out)<size:
  flags=d[i];i+=1
  for bit in range(7,-1,-1):
   if len(out)>=size:break
   if not flags&(1<<bit):out.append(d[i]);i+=1;continue
   a=d[i];i+=1;n=a>>4
   if n==0:
    c,e=d[i:i+2];i+=2;length=((a&15)<<4 | c>>4)+0x11;dist=((c&15)<<8|e)+1
   elif n==1:
    c,e,g=d[i:i+3];i+=3;length=((a&15)<<12|c<<4|e>>4)+0x111;dist=((e&15)<<8|g)+1
   else:
    c=d[i];i+=1;length=n+1;dist=((a&15)<<8|c)+1
   assert dist<=len(out)
   for _ in range(length):out.append(out[-dist])
 assert len(out)==size
 return bytes(out)
def pack(d):
 out=bytearray(struct.pack('<I',len(d)<<8|17))
 for i in range(0,len(d),8):out.append(0);out.extend(d[i:i+8])
 return bytes(out)
def p2parts(d):
 if d[:2]!=b'P2':return None
 n=struct.unpack_from('<H',d,2)[0]&32767;base=u32(d,12);sz=16+align(n*2)
 if not n or sz+4*n>base or base>len(d):return None
 parts=[]
 for i in range(n):
  a=base+struct.unpack_from('<H',d,16+2*i)[0]*512;s=u32(d,sz+4*i);length=s&0x7fffffff
  if a+length>len(d):return None
  parts.append((a,length,s&0x80000000))
 return base,sz,parts

def script_entries(d):
 if len(d)<16:return []
 base=u32(d)
 if not 4<base<=len(d) or base%4:return []
 pos=4;refs=[]
 while pos<base:
  if pos+4>base:return []
  n=struct.unpack_from('<H',d,pos+2)[0]
  if n<1 or pos+n*4>base:return []
  for j in range(pos+4,pos+n*4-4,8):
   if u32(d,j)==0x40:refs.append(u32(d,j+4))
  pos+=n*4
 found=[]
 for rel in sorted(set(refs)):
  a=base+rel
  if a<base or a+28>len(d) or u32(d,a+24)!=0xffffffff:continue
  values=struct.unpack_from('<7I',d,a);strings=[]
  try:
   for v in values[:6]:
    start=base+v
    if v%4 or not base<=start<len(d):raise ValueError()
    end=d.index(0,start);t=d[start:end].decode('utf8')
    if any(ord(c)<32 and c not in '\n\r\t\x01\x02\x03\x04\x05\x06\x07\x08' for c in t):raise ValueError()
    strings.append(t)
  except (ValueError,UnicodeError):continue
  found.append((a+20,strings[5]))
 return found

def all_script_tables(d):
 if len(d)<16:return []
 base=u32(d)
 if not 4<base<len(d) or base%4:return []
 out=[]
 for a in range(base,len(d)-27,4):
  vals=struct.unpack_from('<7I',d,a)
  if vals[6]!=0xffffffff:continue
  strings=[]
  try:
   for v in vals[:6]:
    start=base+v
    if v%4 or not base<=start<len(d):raise ValueError()
    end=d.index(0,start);text=d[start:end].replace(b'\x03\xff', '\ue0ff'.encode()).decode('utf8')
    if any(ord(c)<32 and c not in '\n\r\t\x01\x02\x03\x04\x05\x06\x07\x08' for c in text):raise ValueError()
    strings.append(text)
  except (ValueError,UnicodeError):continue
  out.append((a+20,strings[5]))
 return out

def movie_entries(d):
 if len(d)<16:return []
 base=u32(d);pos=4;lang=None;end=0;out=[]
 if not 4<base<=len(d) or base%4:return []
 while pos<base:
  op,n=struct.unpack_from('<HH',d,pos)
  if not n or pos+n*4>base:return []
  if pos>=end:lang=None
  if op==0x500 and n==3:
   rel=u32(d,pos+4);expr=d[base+rel:base+rel+24]
   if len(expr)==24 and expr[:16]==bytes.fromhex('000004000000021a0300000001000000') and expr[20:]==bytes.fromhex('07000f00'):
    lang=u32(expr,16);end=u32(d,pos+8)+4
  if lang==5 and op==0x103 and n==3 and u32(d,pos+4)==2:
   a=base+u32(d,pos+8)
   if not base<=a<len(d):raise ValueError('Ponteiro de legenda invalido')
   text=d[a:d.index(0,a)].decode('utf8');out.append((pos+8,text))
  pos+=n*4
 return out

def visible(s):
 return ''.join(f'<U+{ord(c):04X}>' if (ord(c)<32 and c!='\n') or 0x3300<=ord(c)<=0x33ff or ord(c)==0xe0ff else c for c in s)
def unvisible(s):return re.sub(r'<U\+([0-9A-Fa-f]{4,6})>',lambda m:chr(int(m[1],16)),s)
def validate(src,dst,key):
 tokens=lambda s:re.findall(r'<U\+[0-9A-Fa-f]{4,6}>|%(?:\d+\$)?[ds]|%%',s)
 if tokens(src)!=tokens(dst):raise ValueError('Controles/variaveis alterados: '+key)
 if '\0' in dst:raise ValueError('NUL nao permitido: '+key)

def walk(d,path,entries,changes=None,depth=0):
 if depth>8:return d
 if len(d)>4 and d[0]==17 and 0<u32(d)>>8<16000000:
  try:raw=decompress(d)
  except (AssertionError,IndexError,ValueError):raw=None
  if raw is not None:
   new=walk(raw,path+'!lz',entries,changes,depth+1)
   return pack(new) if new!=raw else d
 p=p2parts(d)
 if p:
  base,sz,parts=p;out=bytearray(d[:base]);changed=False
  for i,(a,length,flag) in enumerate(parts):
   old=d[a:a+length];new=walk(old,path+f'!p2:{i}',entries,changes,depth+1);changed|=new!=old
   off=(len(out)-base)//512
   if off>65535:raise ValueError('P2 excede limite de setores')
   struct.pack_into('<H',out,16+i*2,off);struct.pack_into('<I',out,sz+4*i,len(new)|flag)
   out+=new;out+=bytes(align(len(out),512)-len(out))
  return bytes(out) if changed else d
 if (('/es/' in path or '_es.s.z' in path) and '.s.z' in path and path.endswith('!lz')) or path.startswith('ui/btl/str_es.p2!p2:'):
  pos=u32(d);count=u32(d,4);out=bytearray(d[:pos])
  for i in range(count):
   size=u32(d,pos);raw=d[pos+4:pos+size];assert raw[-2:]==b'\0\0';s=raw[:-2].decode('utf-16le');key=path+f'!text:{i}'
   entries.append(dict(id=key,es=visible(s),pt_BR=''))
   t=changes.get(key,'') if changes else '';t=unvisible(t) if t else s
   raw=t.encode('utf-16le')+b'\0\0';out+=struct.pack('<I',len(raw)+4)+raw;pos+=size
  assert pos==len(d)
  return bytes(out)
 if path.startswith('db/es.p2!p2:'):
  part=int(path.split('!p2:')[1].split('!')[0])
  def translated(text,key):
   entries.append(dict(id=key,es=visible(text),pt_BR=''))
   t=changes.get(key,'') if changes else ''
   return unvisible(t) if t else text
  if part in (0,1,2,7):
   ranges=[(4,u32(d)),(u32(d),len(d))] if part in (0,1) else [(40,len(d))]
   pools=[]
   for pool,(a,z) in enumerate(ranges):
    strings=d[a:z].decode('utf-16le').split('\0')
    for i,text in enumerate(strings):
     if text:strings[i]=translated(text,path+f'!pool:{pool}:{i}')
    pools.append('\0'.join(strings).encode('utf-16le'))
   return struct.pack('<I',4+len(pools[0]))+b''.join(pools) if part in (0,1) else d[:40]+pools[0]
  if part in (3,4,5,6):
   count=u32(d)//4;out=bytearray(count*4)
   for i in range(count):
    a=u32(d,i*4);z=a
    while d[z:z+2]!=b'\0\0':z+=2
    text=d[a:z].decode('utf-16le')
    t=translated(text,path+f'!pointer:{i}') if text else text
    struct.pack_into('<I',out,i*4,len(out));out+=t.encode('utf-16le')+b'\0\0'
   return bytes(out) if changes and any(k.startswith(path+'!') for k in changes) else d
 found=movie_entries(d) if path.startswith('mv/') else (all_script_tables(d) if path.startswith('ev/') else script_entries(d));out=bytearray(d)
 for ptr,s in found:
  key=path+f'!dialog:{ptr}';entries.append(dict(id=key,es=visible(s),pt_BR=''))
  t=changes.get(key,'') if changes else ''
  if t:
   out+=bytes(align(len(out))-len(out));struct.pack_into('<I',out,ptr,len(out)-u32(d));out+=unvisible(t).encode('utf8').replace('\ue0ff'.encode(),b'\x03\xff')+b'\0'
 return bytes(out)

def crc16(d):
 c=65535
 for byte in d:
  c^=byte
  for _ in range(8):c=(c>>1)^(0xa001 if c&1 else 0)
 return c

def main():
 if not __debug__:raise SystemExit('Execute o patcher sem a opção -O do Python.')
 ap=argparse.ArgumentParser();ap.add_argument('action',choices=['export','apply','check']);ap.add_argument('--rom',type=Path,required=True);ap.add_argument('--patch',type=Path,default=ROOT/'portugues.json');ap.add_argument('--output',type=Path,default=ROOT/'Re-coded traducao.nds');args=ap.parse_args()
 source={'sha256': '44e8420cffac48382a49fbfa2b6bbf2c0318a29cd446ee75dd67a28a17deab09'};b=args.rom.read_bytes();assert hashlib.sha256(b).hexdigest()==source['sha256'],'Use o dump original correto'
 manifest=json.loads((ROOT/'manifest.json').read_text());entries=[]
 for r in manifest:walk(b[r['offset']:r['offset']+r['size']],r['path'],entries)
 assert len({x['id'] for x in entries})==len(entries)
 if args.action=='export':
  if args.patch.exists():raise ValueError('Arquivo ja existe; escolha outro --patch para preservar suas traducoes')
  args.patch.write_text(json.dumps(dict(format='recoded-translation-v1',source_sha256=source['sha256'],entries=entries),ensure_ascii=False,indent=2));print('Exportadas',len(entries),'entradas para',args.patch);return
 patch=json.loads(args.patch.read_text());assert patch['source_sha256']==source['sha256'];known={e['id']:e['es'] for e in entries};changes={}
 for e in patch['entries']:
  key=e['id'];assert key in known and e['es']==known[key],f'Origem/ID alterado: {key}'
  if e['pt_BR']:validate(e['es'],e['pt_BR'],key);changes[key]=e['pt_BR']
 assert len(patch['entries'])==len(known) and len({e['id'] for e in patch['entries']})==len(known),'Entradas ausentes/duplicadas'
 if args.action=='check':print('Patch valido:',len(changes),'traducoes /',len(known));return
 assert args.output.resolve()!=args.rom.resolve(),'Nao sobrescreva o original'
 if args.output.exists():raise ValueError('Saida ja existe; use --output com outro nome')
 rom=bytearray(b);fat=u32(b,72);cursor=align(max(u32(b,128),max(r['offset']+r['size'] for r in manifest)),512);replaced=[]
 for r in manifest:
  raw=b[r['offset']:r['offset']+r['size']];new=walk(raw,r['path'],[],changes)
  if new==raw:continue
  check=[];walk(new,r['path'],check)
  actual={e['id']:e['es'] for e in check}
  for key,value in changes.items():
   if key.startswith(r['path']+'!'):assert actual.get(key)==value,('Falha na releitura',key)
  end=cursor+len(new);assert end<=len(rom),'Sem espaco livre na ROM'
  rom[cursor:end]=new;struct.pack_into('<II',rom,fat+r['id']*8,cursor,end);cursor=align(end,512);replaced.append(r['path'])
 struct.pack_into('<I',rom,128,cursor);struct.pack_into('<H',rom,350,crc16(rom[:350]))
 with args.output.open('xb') as output:output.write(rom)
 print('ROM criada:',args.output,';',len(replaced),'arquivos alterados')
if __name__=='__main__':main()
