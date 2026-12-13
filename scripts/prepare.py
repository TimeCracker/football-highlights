"""Prepare only selected sources. No media is uploaded and existing files are never replaced."""
from pathlib import Path
from urllib.parse import urlparse
import argparse
import hashlib
import json
import subprocess as sp
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
SONG='https://freestylefiles.bandcamp.com/track/we-are-electric'
TRACK_SHA='9ab417f7a1c695e6391072a1dc7643e2cffda8469a0cd17eeef7fa5563123bdf'
CDN='https://publish.realmadrid.com/content/dam/portals/realmadrid-com/es-es/news/generic/2026/12/'
CLUB={
 'match':('09/(fut)-arsenal-rm-j6-ucl/videos/RESUMEN-UEFA%20RM-ARSENAL_20261209-233000.mp4',
          '1e2f895a0bddd74627dd6f4dc7845ef9154ef88f8051a3eb00864d3e369c1e26'),
 'extra':('10/videos/101226_DIARIES_VS_ARSENAL_16X9_RMTV.mp4',
          '2a64133ba04d082f5c8fad7a58d6eaa00680e5fda1c37d74d1db76c1e3fce7a2')}

def verify(f,expected):
    with f.open('rb') as stream:
        h=hashlib.file_digest(stream,'sha256').hexdigest()
    if h!=expected:
        raise ValueError(f"{f.name}: source changed. Verify the recording and realign its timeline.")

def fetch(url,dest,sha):
    import requests
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():
        verify(dest,sha)
        return
    with TemporaryDirectory(dir=dest.parent) as tmp:
        f=Path(tmp)/dest.name
        try:
            with requests.get(url,stream=True,timeout=(12,60)) as r:
                r.raise_for_status()
                with f.open('wb') as out:
                    for block in r.iter_content(262144):
                        out.write(block)
        except requests.RequestException as exc:
            raise RuntimeError(f"Cannot retrieve {dest.name} ({type(exc).__name__}). Use an available local source.") from None
        verify(f,sha)
        f.rename(dest)

def song(base):
    f=base/'music/we/band0.mp3'
    if f.exists():
        return verify(f,TRACK_SHA)
    import requests
    from bs4 import BeautifulSoup
    page=requests.get(SONG,timeout=25)
    page.raise_for_status()
    node=BeautifulSoup(page.content,'html.parser').find(attrs={'data-tralbum':True})
    if not node:
        raise RuntimeError("No public player. Supply a local track and verify timing.")
    track=json.loads(node['data-tralbum'])['trackinfo'][0]
    url=(track.get('file') or {}).get('mp3-128','')
    if not ('we are electric' in track['title'].lower() and urlparse(url).scheme=='https'
            and (urlparse(url).hostname or '').endswith(('.bcbits.com','.bandcamp.com'))):
        raise RuntimeError("No matching public audio. Supply a local track and verify its cues.")
    fetch(url,f,TRACK_SHA)

def wav(src,dest,mono=False,trim=None):
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():
        return
    with TemporaryDirectory(dir=dest.parent) as tmp:
        f=Path(tmp)/dest.name
        cmd=['ffmpeg','-loglevel','error','-nostdin','-i',str(src),'-vn','-ar','24000','-ac','1' if mono else '2']
        if trim is not None:
            cmd+=['-t',str(trim)]
        sp.run(cmd+['-c:a','pcm_s16le',str(f)],check=True)
        f.rename(dest)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--electric',action='store_true',help='Get the verified music if available from the public player')
    p.add_argument('--takes',action='store_true',help='Decode the approved 36 spoken lines for the reference match only')
    p.add_argument('--club',action='store_true',help='Obtain the two official reference videos and extract their audio')
    args=p.parse_args()
    if not any((args.electric,args.takes,args.club)):
        p.error('choose --electric, --takes or --club')
    base=args.directory.resolve()
    if args.takes:
        for i in range(36):
            wav(ROOT/'assets/voice-v1'/f'{i:02}.mp3',base/'takes-v1'/f'{i:02}.wav',mono=True)
    if args.electric:
        song(base)
    if args.club:
        for name,(uri,sha) in CLUB.items():
            f=base/'club'/(name+'.mp4')
            fetch(CDN+uri,f,sha)
            wav(f,base/'src'/(name+'.wav'),trim=115 if name=='match' else None)

if __name__=='__main__':
    main()
