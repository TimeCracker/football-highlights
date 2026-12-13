"""48 kHz mix for the football highlight workflow. Inputs are always separate stems."""
from pathlib import Path
import math
import subprocess as sp

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.interpolate import CubicHermiteSpline

FS = 48000
def gain(db):
    return 10**(db*.05)

def meter(x):
    z = pyln.Meter(FS).integrated_loudness(x)
    if not math.isfinite(z):
        raise ValueError("Silent or invalid input. Check the selected source interval.")
    return float(z)

def curve(t, points):
    a = np.asarray(points, dtype=float)
    if a.ndim != 2 or a.shape[1]!=2 or not np.isfinite(a).all() or np.any(np.diff(a[:,0])<=0):
        raise ValueError("Automation points must be increasing [second, dB] pairs.")
    return gain(np.interp(t, *a.T).astype('f'))

def filt(x, hz, kind="bandpass", order=2):
    sos = signal.butter(order,hz,kind,fs=FS,output='sos')
    return signal.sosfilt(sos,x,axis=0).astype('f')

def decode(path, channels, seconds=None):
    # Preserve float WAV samples, including the v1 mono and stereo 24 kHz originals.
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() in ('.wav','.flac'):
        x, sr = sf.read(path,dtype='float32',always_2d=True)
        if channels==1:
            x = x.mean(1)
        elif x.shape[1]==1:
            x = np.repeat(x,2,axis=1)
        elif x.shape[1]!=2:
            raise ValueError("Provide a mono or stereo WAV.")
        if sr!=FS:
            g=math.gcd(sr,FS)
            x=signal.resample_poly(x,FS//g,sr//g,axis=0)
    else:
        op=['ffmpeg','-v','error','-nostdin','-i',str(path),'-vn','-ar',str(FS),'-ac',str(channels)]
        data=sp.check_output(op+['-f','f32le','-'])
        x=np.frombuffer(data,dtype='<f4').copy()
        if channels==2:
            x=x.reshape(-1,2)
    if seconds is not None:
        n=round(seconds*FS)
        if abs(len(x)-n)>round(.045*FS):
            raise ValueError(f"{path.name}: {len(x)/FS:.3f}s stem differs from {seconds:.3f}s picture")
        x=np.pad(x[:n],[(0,max(0,n-len(x)))]+[(0,0)]*(x.ndim-1))
    return x

def sample(x,pos):
    r=pos*FS
    if r.min()<-0.01 or r.max()>len(x)-0.5:
        raise ValueError("Music out of bounds. Adjust offset/grid or prepare a longer beat-matched edit.")
    r=np.clip(r,0,len(x)-1)
    i=np.floor(r).astype('i')
    f=(r-i).astype('f')[:,None]
    y0,y1,y2,y3=x[np.maximum(0,i-1)],x[i],x[np.minimum(i+1,len(x)-1)],x[np.minimum(i+2,len(x)-1)]
    return y1+.5*f*(y2-y0+f*((2*y0-5*y1+4*y2-y3)+f*(3*(y1-y2)+y3-y0)))

def arrangement(x,t,spec):
    # Each optional knot is [picture second, music second, local speed].
    if spec.get("grid"):
        a,b,c=np.array(spec['grid'],dtype=float).T
        if not np.isfinite([a,b,c]).all() or np.any(np.diff(b)<=0):
            raise ValueError("Music grid must advance in source time")
        u=CubicHermiteSpline(a,b,c)(t)
        # Preserve linear sections exactly and extend the last knot at constant speed.
        for j in range(len(a)-1):
            if c[j]==c[j+1] and abs((a[j+1]-a[j])*c[j]-(b[j+1]-b[j]))<1e-8:
                k=(t<a[j+1]) & ((t>=a[j]) | (j==0))
                u[k]=b[j]+(t[k]-a[j])*c[j]
        right=t>a[-1]
        u[right]=b[-1]+t[right]*c[-1]-a[-1]*c[-1]
        rates=np.diff(u[::480])*100
        if rates.min()<.94 or rates.max()>1.06:
            raise ValueError("Excessive music pitch change. Re-anchor to nearer beats or pre-edit sections.")
    else:
        u=t+float(spec.get("offset",0))
    m=np.empty((len(t),2),dtype='f')
    for i in range(0,len(m),10*FS):
        s=slice(i,i+10*FS)
        m[s]=sample(x,u[s])
    if spec.get("outro"):
        at,fade,shift=spec["outro"]
        if not 0<=at<at+fade<t[-1]:
            raise ValueError('Invalid outro crossfade')
        i=round(at*FS)
        end=sample(x,u[i:]+shift+spec.get("phase_trim",0))
        w=np.sin(np.clip((t[i:]-at)/fade,0,1)*np.pi/2).astype('f')[:,None]**2
        m[i:]=m[i:]*(1-w)+end*w
    return m

def render(job, base, work, speech, stadium):
    d=job['duration']
    n=round(d*FS)
    t=np.arange(n)/FS
    spec=job['music']
    voice=decode(speech,1,d)
    crowd=decode(stadium,2,d) if stadium else np.zeros((n,2),dtype='f')
    if job.get('stadium_db'):
        crowd*=curve(t,job['stadium_db'])[:,None]
    m=arrangement(decode(base/spec['file'],2),t,spec)
    m=filt(m,34,'highpass')
    frames=np.pad(voice,(0,(-n)%480)).reshape(-1,480)
    voiced=np.clip((10*np.log10(1e-10+np.mean(frames**2,axis=1))+43)/15,0,1)
    side=gaussian_filter1d(maximum_filter1d(voiced,size=13),sigma=5)
    presence=np.interp(t,np.arange(len(side))*.01,side).astype('f')
    m-=((.12+.28*presence)*filt(m.mean(1),[850,4300],order=1))[:,None]
    m+=.09*filt(m,[115,315],order=1)
    if spec.get('levels'):
        m*=curve(t,spec['levels'])[:,None]
    else:
        # Default lift is attached to actual scoring shots. Never reuse old match timestamps.
        bump=np.zeros(n,dtype='f')
        for ev in job.get('goals',[]):
            a=round(ev['time']*FS)
            j=slice(max(0,a-FS),min(n,a+FS))
            bump[j]=np.maximum(bump[j],1.1*np.exp(-((t[j]-ev['time'])/.42)**2))
        m*=gain(bump)[:,None]
        k=min(round(.45*FS),n//3)
        m[-k:]*=np.cos(np.linspace(0,np.pi/2,k))[:,None]**2
    m*=gain(1.75*(1-presence))[:,None]
    m[:550]*=np.linspace(0,1,550)[:,None]
    m[-3900:]*=np.linspace(1,0,3900)[:,None]
    vox=meter(np.repeat(voice[:,None],2,axis=1))
    # v1 level. Keep the accepted relative balance if the input narration is quieter.
    m*=gain(spec.get("lufs",vox-7.31)-meter(m))
    c_level=meter(crowd) if np.any(crowd) else None
    if c_level is not None and 'stadium_lufs' in job:
        crowd*=gain(job['stadium_lufs']-c_level)
        c_level=meter(crowd)
    whole=voice[:,None]+m+crowd
    delta=job.get("target_lufs",-14.65)-meter(whole)
    levels={"voice":vox,"music":meter(m),"stadium":c_level,"master_gain":float(delta),
            "mono_voice_minus_music":meter(voice)-meter(m.mean(axis=1))}
    sf.write(work/'music.wav',m,FS,subtype='FLOAT')
    sf.write(work/'mix.wav',whole*gain(delta),FS,subtype='FLOAT')
    master=work/'master.wav'
    sp.run(['ffmpeg','-y','-nostdin','-loglevel','error','-i',str(work/'mix.wav'),
            '-af','alimiter=limit=0.80:attack=5:release=82:level=0:latency=1',
            '-c:a','pcm_s24le',str(master)],check=True)
    return master,levels
