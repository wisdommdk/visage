#!/usr/bin/env python3
"""Fotos realistas por servicio con Flux 1.1 Pro (Replicate, HTTP directo)."""
import json, os, time, urllib.request, sys
P='/opt/data/visage/ilustraciones'
ESTILO=('professional commercial photography, photorealistic, high resolution, 8k detail, natural skin texture, '
        'soft diffused daylight, shallow depth of field, editorial spa aesthetic, warm neutral tones, clean composition, '
        'no text, no letters, no watermark, no logo')
NEG='text, letters, words, watermark, logo, illustration, cartoon, drawing, painting, cgi, 3d render, plastic skin, distorted hands, extra fingers, deformed'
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
BASE='https://api.replicate.com/v1/models/black-forest-labs/flux-1.1-pro/predictions'
def gen(slug,escena):
    dest=os.path.join(P,slug+'.png')
    if os.path.exists(dest) and os.path.getsize(dest)>60000:
        print('SKIP',slug,flush=True); return dest
    prompt=ESTILO+', '+escena
    p=None
    for intento in range(5):
        try:
            p=_req(BASE,{'input':{'prompt':prompt,'aspect_ratio':'3:2','output_format':'png','safety_tolerance':2,'prompt_upsampling':False}})
            break
        except Exception as ex:
            print('retry',slug,intento,str(ex)[:160],flush=True); time.sleep(45)
    if not p: return None
    url=p['urls']['get']; t0=time.time()
    while p.get('status') in ('starting','processing') and time.time()-t0<420:
        time.sleep(3); p=_req(url)
    if p.get('status')!='succeeded':
        print('FALLO',slug,(p.get('error') or '')[:200],flush=True); return None
    out=p['output']; u=out[0] if isinstance(out,list) else out
    urllib.request.urlretrieve(u,dest)
    print('OK',slug,os.path.getsize(dest),flush=True); return dest
if __name__=='__main__':
    plan=json.load(open(P+'/plan.json',encoding='utf-8'))
    solo=sys.argv[1:] or None
    for it in plan:
        if solo and it['slug'] not in solo: continue
        gen(it['slug'],it['foto'])
        time.sleep(7)
