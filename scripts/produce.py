"""Render, remix, or preflight a football-highlights project."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess as sp
import sys

sys.dont_write_bytecode=True
import ambience, picture, soundtrack, speech

def verify_inputs(j, base):
    d=j['duration']
    if d<1 or not math.isfinite(d):
        raise ValueError('Provide a valid project duration in seconds')
    required=[j['music']['file']]
    if j.get('picture'):
        required.append(j['picture'])
    else:
        if not j.get('clips'):
            raise ValueError("Provide clips or an existing picture")
        required.extend(c['file'] for c in j['clips'])
        length=sum((c['end']-c['start'])/c.get('speed',1) for c in j['clips'])
        if abs(round(length*25)/25-d)>.001:
            raise ValueError(f"Set duration to the edit length, {round(length*25)/25:.2f}s")
        if not j.get('burned_in'):
            picture.overlays(j)
    if j.get('narration'):
        required.append(j['narration'])
    elif not j.get('lines'):
        raise ValueError('Provide lines or an isolated narration stem')
    else:
        end=0
        for r in j['lines']:
            if not end<=r['start']<r['end']<=d:
                raise ValueError(f"Check speech timing at {r['start']}")
            end=r['end']
            if r.get('wav'):
                required.append(r['wav'])
    if j.get('stadium'):
        required.append(j['stadium'])
    else:
        cfg=j.get('ambience') or {}
        required.extend(cfg[k] for k in ['bed','cheer_file'] if cfg.get(k))
        if not (cfg.get('bed') or cfg.get('cheers')):
            print('No live crowd source. Only selected effects will be added.',file=sys.stderr)
    prev=-1
    for g in j.get('goals',[]):
        if not prev<g['time']<d or g['time']<0:
            raise ValueError('Order the goals by seconds in the finished film')
        prev=g['time']
    paths={(base/k).resolve() for k in required}
    missing=[str(f) for f in paths if not f.is_file()]
    if missing:
        raise FileNotFoundError(', '.join(sorted(missing)[:6]))
    if j.get('picture') and abs(picture.probe(base/j['picture'])[0]-d)>.042:
        raise ValueError("Picture and stem timelines must be the same length")
    return paths

def video_hash(path):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:V:0',
           '-c:v','copy','-f','hash','-hash','sha256','-'],text=True).strip().split('=')[-1]

def quality(out,src,d,target):
    data=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,duration,width,height,nb_frames,sample_rate,channels,avg_frame_rate',
        '-of','json',str(out)]))
    v,a=data['streams']
    if (v['codec_type']!='video' or a['codec_name']!='aac' or a['sample_rate']!='48000'
        or a['channels']!=2 or max(abs(float(z['duration'])-d) for z in [a,v])>.045):
        raise ValueError('Verify streams and A/V sync')
    h=video_hash(out)
    if h!=video_hash(src):
        raise ValueError("Source and output video streams differ")
    proc=sp.run(['ffmpeg','-hide_banner','-nostats','-nostdin','-xerror','-i',str(out),
        '-map','0:v:0','-map','0:a:0','-af','ebur128=peak=true:framelog=verbose','-f','null','-'],
        stderr=sp.PIPE,text=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-900:])
    last=proc.stderr.split('Summary:')[-1]
    def measure(key):
        return float(re.search(key+r':\s+([-+\d.]+)',last).group(1))
    loud,peak=measure('I'),measure('Peak')
    if abs(loud-target)>.8 or peak>-.95:
        raise ValueError(f"Review master {loud} LUFS, {peak} dBTP; lower limiter or restore dynamics")
    data.update(video_sha256=h,integrated_lufs=loud,true_peak_dbtp=peak)
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path,help='JSON timeline')
    p.add_argument('--base',type=Path,help='Project media root (defaults to JSON parent)')
    p.add_argument('--work',type=Path,help='Dedicated render cache and stems')
    p.add_argument('-o','--output',type=Path,help='A new MP4 path')
    p.add_argument('--check',action='store_true',help='Check paths and timing only')
    for k in ['picture','narration','stadium']:
        p.add_argument('--'+k,help='Use a pre-edited '+k+' file instead of rebuilding this part')
    args=p.parse_args()
    base=(args.base or args.project.parent).resolve()
    j=json.loads(args.project.read_text(encoding='utf8'))
    for key in ('picture','narration','stadium'):
        if getattr(args,key):
            j[key]=getattr(args,key)
    sources=verify_inputs(j,base)
    if args.check:
        print(f"OK · {len(sources)} inputs · {j['duration']:.3f} s")
        return
    if not args.output or not args.work:
        p.error('Render requires --work and -o')
    work,out=args.work.resolve(),args.output.resolve()
    if out.exists() or out.suffix.lower()!='.mp4':
        p.error('Use a new .mp4 file')
    work.mkdir(parents=True,exist_ok=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    reserved={(work/name).resolve() for name in ('master.wav','music.wav','mix.wav','picture.tmp.mp4',
        'picture.ass','report.json','speech-timing.json','remix.json')}
    for key,name in [('picture','picture.mp4'),('narration','speech.wav'),('stadium','stadium.wav')]:
        if not j.get(key):
            reserved.add(work/name)
    if reserved & (sources|{out,args.project.resolve()}):
        p.error('Use a different working directory so inputs are preserved')
    vox=base/j['narration'] if j.get('narration') else speech.render(j,base,work)
    bed=base/j['stadium'] if j.get('stadium') else ambience.render(j,base,work)
    master,meters=soundtrack.render(j,base,work,vox,bed)
    pic=base/j['picture'] if j.get('picture') else picture.render(j,base,work)
    label=j.get('title','足球集锦')
    credit=j['music'].get('credit','')
    sp.run(['ffmpeg','-v','error','-n','-nostdin','-i',str(pic),'-i',str(master),'-map','0:V:0',
        '-map','1:a:0','-map_metadata','-1','-map_chapters','-1','-c:v','copy','-c:a','aac',
        '-b:a','256k','-ar','48000','-metadata:s:a:0','language=zho','-metadata','title='+label,
        '-metadata','comment='+j.get('comment','中文足球解说 | Music: '+credit),
        '-movflags','+faststart',str(out)],check=True)
    report=quality(out,pic,j['duration'],j.get('target_lufs',-14.65))
    report.update(mix=meters,version=j.get('version','1.0.0'),output=str(out))
    recipe={k:j[k] for k in ('duration','title','competition','version','music','goals','target_lufs',
           'stadium_db','stadium_lufs') if k in j}
    recipe['music']['file']=str(base/j['music']['file'])
    recipe.update(picture=str(out),narration=str(vox),stadium=str(bed))
    for name,obj in [('remix',recipe),('report',report)]:
        (work/(name+'.json')).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
