"""Real-footage edit and libass overlays. All times in seconds."""
from pathlib import Path
from fractions import Fraction
import json
import subprocess as sp
import unicodedata

FPS = 25
HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
YCbCr Matrix: TV.709
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Noto Sans CJK SC,102,&H00FFFFFF,&H0000FFFF,&H00140E09,&H90130A07,-1,0,0,0,100,100,2,0,1,5,3.6,5,0,0,0,1
Style: Tag,Noto Sans CJK SC,50,&H00FFFFFF,&H0000FFFF,&H00000000,&H88000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""


def stamp(t):
    v = round(t * 100)
    return f'{v//360000}:{v//6000%60:02}:{v//100%60:02}.{v%100:02}'


def clean(s):
    return ' '.join(str(s).split()).translate(str.maketrans('{}','｛｝')).replace(chr(92), '＼')


def units(s):
    return sum(1 if unicodedata.east_asian_width(c) in 'WFA' else .58 for c in s)


def overlays(job):
    d = float(job['duration'])
    events = [HEADER]

    def put(a, b, body, layer=2):
        if 0 <= a < b <= d+.001 and stamp(a) != stamp(b):
            style = 'Main' if layer == 6 else 'Tag'
            events.append(f'Dialogue: {layer},{stamp(a)},{stamp(b)},{style},,0,0,0,,{body}')
        else:
            raise ValueError(f'Invalid overlay interval {a}..{b} for {d}s')

    def tag(a, b, left, right, x, y, align_right=False):
        left, right = clean(left), clean(right)
        if not right:
            return
        w1 = max(96, round(36 + 42*units(left))) if left else 0
        w2 = max(128, round(54 + 41*units(right)))
        if align_right:
            x -= w1 + w2
        if x < 0 or x+w1+w2 > 1909 or not 0 <= y <= 1012:
            raise ValueError('Shorten scoreboard labels or adjust tag_x/tag_y')
        for w, text, bg, fg in [(w1,left,'39E6FF','1D1510'),(w2,right,'1D1510','FFFFFF')]:
            if not w:
                continue
            put(a,b,rf'{{\an7\pos({x},{y})\1c&H{bg}&\p1\fad(80,70)}}m 9 0 l {w+9} 0 {w} 68 0 68{{\p0}}',1)
            put(a,b,rf'{{\pos({x+w//2+4},{y+31})\fs52\1c&H{fg}&\fad(80,70)}}'+text,3)
            x += w

    last = 0
    for c in job.get('captions',job.get('lines',[])):
        a,b = float(c['start']),float(c['end'])
        s = clean(c['text'])
        if a < last-.001 or not s.strip('*') or s.count('*')%2:
            raise ValueError(f'Check caption order and * pairs at {a}s')
        last = b
        x,y = int(c.get('x',960)),int(c.get('y',946))
        punch = c.get('punch',c.get('kind')=='goal')
        size = min(int(c.get('size',115 if punch else 102)), int((2*min(x,1920-x)-110)/max(1,units(s.replace('*','')))))
        if size < 52 or not 70 <= y <= 1010:
            raise ValueError(f'Split or move the caption at {a}s')
        body = ''.join((r'{\1c&H39E6FF&}'+w+r'{\1c&HFFFFFF&}') if k%2 else w for k,w in enumerate(s.split('*')))
        pop = r'\fscx94\fscy94\t(0,85,\fscx104\fscy104)\t(85,185,\fscx100\fscy100)' if punch else r'\fscx98\fscy98\t(0,85,\fscx100\fscy100)'
        put(a,b,rf'{{\pos({x},{y})\fs{size}\fad(24,35)\blur0.5{pop}}}'+body,6)
    if job.get('show_tags',True):
        goals = job.get('goals',[])
        first = float(goals[0].get('start',goals[0]['time'])) if goals else d
        until = min(float(job.get('title_end',5.5)),first,d)
        if job.get('title') and until > .04:
            tag(0,until,job.get('competition',''),job['title'],
                int(job.get('title_x',72)),int(job.get('title_y',64)))
        for i,g in enumerate(goals):
            a = float(g.get('start',g['time']))
            limit = float(goals[i+1].get('start',goals[i+1]['time'])) if i+1<len(goals) else d
            b = min(float(g.get('end',a+2.75)),limit)
            tag(a,b,g.get('minute',''),g.get('player',''),
                int(g.get('tag_x',1674)),int(g.get('tag_y',47)),True)
        for tr in job.get('tracks',[]):
            pts = tr['points']
            if len(pts)<2 or not all(0<=p[0]<q[0]<=d for p,q in zip(pts,pts[1:])):
                raise ValueError('Track timestamps must increase inside the final timeline')
            name = clean(tr['label'])
            width = round(36+36*units(name))
            for (t,x,y),(t2,x2,y2) in zip(pts,pts[1:]):
                for k in range(round(t*FPS),round(t2*FPS)):
                    a,b = k/FPS,(k+1)/FPS
                    u = max(0,(a-t)/(t2-t))
                    xx,yy = round(x+(x2-x)*u),round(y+(y2-y)*u)
                    tx = max(10,min(1910-width,xx-width//2))
                    below = (tr.get('below',False) or yy<224) and yy<960
                    ty = yy+62 if below else yy-212
                    if not 0<=xx<1920 or not 0<=yy<1080:
                        raise ValueError('Track point outside frame')
                    arrow = 'm 0 18 l 26 18 13 0' if below else 'm 0 0 l 26 0 13 18'
                    ay = ty-18 if below else ty+50
                    put(a,b,rf'{{\an7\pos({xx-13},{ay})\1c&H39E6FF&\p1}}'+arrow+r'{\p0}')
                    if not below:
                        put(a,b,rf'{{\an7\pos({xx-58},{yy-14})\bord3\3c&H39E6FF&\1c&H39E6FF&\1a&HCF&\p1}}m 0 14 b 0 -5 116 -5 116 14 b 116 33 0 33 0 14{{\p0}}')
                    put(a,b,rf'{{\an7\pos({tx},{ty})\1c&H39E6FF&\p1}}m 0 0 l {width} 0 {width} 50 0 50{{\p0}}')
                    put(a,b,rf'{{\pos({tx+width//2},{ty+23})\fs43\1c&H1D1510&}}'+name,3)
    return '\n'.join(events)+'\n'


def probe(file):
    info = json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','V:0',
        '-show_entries','stream=duration,avg_frame_rate,nb_frames:format=duration',
        '-of','json',str(file)]))
    if not info['streams']:
        raise ValueError(f'No video stream in {file}')
    stream = info['streams'][0]
    duration = float(stream.get('duration',info['format'].get('duration',0)))
    rate = stream.get('avg_frame_rate','0/0')
    return duration, float(Fraction(rate)) if rate != '0/0' else 0, int(stream.get('nb_frames',0))


def render(job, base, work):
    """Stream normalized cuts into a single encode. All temporary files stay in work."""
    work = Path(work).resolve()
    work.mkdir(parents=True,exist_ok=True)
    final = work/'picture.mp4'
    tmp = work/'picture.tmp.mp4'
    n = round(float(job['duration'])*FPS)
    timeline = []
    meta = {}
    elapsed = 0.
    for i,c in enumerate(job['clips']):
        src = (Path(base)/c['file']).resolve()
        if src in (tmp,final):
            raise ValueError('Input file would be overwritten. Use another work directory.')
        if src not in meta:
            meta[src] = probe(src)
        duration, rate, _ = meta[src]
        a,b,speed = float(c['start']), float(c['end']), float(c.get('speed',1))
        if not 0<=a<b<=duration+.001 or speed not in (.5,1):
            raise ValueError(f'Invalid clip {i} ({src.name}, available {duration}s)')
        start = round(elapsed*FPS)
        elapsed += (b-a)/speed
        frames = round(elapsed*FPS)-start
        if frames<=0:
            raise ValueError(f'Clip {i} is shorter than one frame')
        timeline.append((src,a,b,speed,frames,rate))
    if not timeline or round(elapsed*FPS)!=n:
        raise ValueError(f'Cuts total {elapsed:.4f}s, expected {n/FPS:.4f}s')
    effect = []
    if not job.get('burned_in',False):
        (work/'picture.ass').write_text(overlays(job),encoding='utf8')
        effect = ['-vf','ass=picture.ass']
    ff = ['ffmpeg','-nostdin','-v','error','-xerror','-y','-threads','3','-filter_threads','2']
    enc = ff+['-f','rawvideo','-pix_fmt','yuv420p','-s','1920x1080','-r','25','-i','-',
              '-an',*effect,'-c:v','libx264','-threads','4','-crf','17','-preset','veryfast',
              '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
              '-movflags','+faststart',str(tmp)]
    with sp.Popen(enc,cwd=work,stdin=sp.PIPE) as sink:
        for src,a,b,speed,count,rate in timeline:
            motion = speed==.5 and rate<49 and job.get('interpolate',True)
            frame_filter = ('minterpolate=fps=25:mi_mode=mci:search_param=8:vsbmc=1'
                            if motion else 'fps=25')
            vf = (f'settb=AVTB,setpts=(PTS-STARTPTS)/{speed},tpad=stop_mode=clone:stop=3,'
                  f'{frame_filter},trim=end_frame={count},'
                  "scale=w='trunc(min(1920,1080*dar)/2)*2':h='trunc(min(1080,1920/dar)/2)*2',"
                  'setsar=1,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p')
            cmd = ff+['-ss',str(a),'-t',str(b-a),'-i',str(src),'-map','0:V:0',
                      '-an','-vf',vf,'-fps_mode','passthrough','-f','rawvideo','-']
            size = 0
            with sp.Popen(cmd,stdout=sp.PIPE) as cut:
                for block in iter(lambda:cut.stdout.read(1024*1024),b''):
                    size += len(block)
                    sink.stdin.write(block)
                if cut.wait() or size!=count*1920*1080*3//2:
                    raise RuntimeError(f'{src.name} {a}..{b}s failed to supply {count} frames')
        sink.stdin.close()
        if sink.wait():
            raise RuntimeError('Picture encode failed')
    duration, rate, frames = probe(tmp)
    if rate!=FPS or frames!=n or abs(duration-n/FPS)>.001:
        raise RuntimeError(f'Output check failed ({frames} frames at {rate} fps for {duration}s)')
    return tmp.replace(final)
