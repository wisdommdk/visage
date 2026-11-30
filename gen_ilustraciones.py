#!/usr/bin/env python3
"""Genera las ilustraciones de servicio con Flux Schnell por HTTP directo (sin SDK)."""
import json, os, time, urllib.request, sys
P='/opt/data/visage/ilustraciones'
ESTILO=('editorial flat vector illustration, soft muted spa palette of sage green, cream, terracotta and mustard, '
        'elegant minimalist shapes, gentle grain texture, warm off-white background, centered single subject, '
        'no text, no letters, no words, no watermark, no logo, no frame, no border')
NEG='text, letters, words, writing, watermark, logo, photorealistic, 3d render, busy background, people, faces'
def clave():
    k=os.environ.get('REPLICATE_API_KEY','')
    if k: return k
    for l in open('/opt/data/.hermes/.env',encoding='utf-8'):
        if l.startswith('REPLICATE_API_KEY'): return l.split('=',1)[1].strip().strip(chr(34))
    raise SystemExit('sin clave')
K=clave()
def _req(url,payload=None):
    d=json.dumps(payload).encode() if payload else None
    r=urllib.request.Request(url,data=d,headers={'Authorization':'Bearer '+K,'Content-Type':'application/json','User-Agent':'curl/8.5.0'})
    return json.load(urllib.request.urlopen(r,timeout=120))
BASE='https://api.replicate.com/v1/models/black-forest-labs/flux-schnell/predictions'
def gen(slug,escena):
    dest=os.path.join(P,slug+'.png')
    if os.path.exists(dest) and os.path.getsize(dest)>20000:
        print('SKIP',slug,flush=True); return dest
    prompt=ESTILO+', '+escena
    for intento in range(5):
        try:
            p=_req(BASE,{'input':{'prompt':prompt,'negative_prompt':NEG,'num_outputs':1,'aspect_ratio':'3:2','output_format':'png','num_inference_steps':4}})
            break
        except Exception as ex:
            print('retry',slug,intento,ex,flush=True); time.sleep(60)
    else:
        return None
    url=p['urls']['get']; t0=time.time()
    while p.get('status') in ('starting','processing') and time.time()-t0<300:
        time.sleep(2); p=_req(url)
    if p.get('status')!='succeeded':
        print('FALLO',slug,p.get('error'),flush=True); return None
    out=p['output']; u=out[0] if isinstance(out,list) else out
    urllib.request.urlretrieve(u,dest)
    print('OK',slug,os.path.getsize(dest),flush=True); return dest
if __name__=='__main__':
    plan=json.load(open(P+'/plan.json',encoding='utf-8'))
    solo=sys.argv[1:] or None
    for it in plan:
        if solo and it['slug'] not in solo: continue
        gen(it['slug'],it['escena'])
        time.sleep(11)
