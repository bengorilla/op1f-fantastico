"""Render and measure the actual Fantastico entry points on a native desktop."""
from array import array
import argparse
import ctypes as C
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import wave
from tables import generate, NAMES, ANCHORS

ROOT = Path(__file__).resolve().parents[1]
RATE = 44100
BLOCK = 64
PHRASE = (55,62,65,60)
CHORD = (50,57,60,65)
FACTORY_WORDS = json.loads((ROOT/'string-duet.json').read_text())['knobs']
DEFAULT = [w*(201 if i else 1535)>>16 for i,w in enumerate(FACTORY_WORDS)]

class Host:
    def __init__(self,tmp):
        generate(tmp/'waves.inc')
        command=['clang++','-std=c++11','-O2','-DPLEAT_DESKTOP','-I',tmp,ROOT/'tests/host.cpp']
        subprocess.run(command+['-shared','-o',tmp/'host.dylib'],check=True)
        self.lib=C.CDLL(str(tmp/'host.dylib'))
        self.lib.host_time.restype=C.c_double
        # A separate executable lets UBSan instrument the real callbacks and
        # link its own runtime normally on macOS.
        (tmp/'main.cpp').write_text(
            'extern "C" void host_checks(), host_ranges(), host_stress(double*);\n'
            'int main(){double stats[5];host_checks();host_ranges();host_stress(stats);return stats[2]!=0;}\n')
        subprocess.run(command+[tmp/'main.cpp','-fsanitize=undefined,bounds','-fno-sanitize-recover=all','-o',tmp/'checked'],check=True)
        subprocess.run([tmp/'checked'],check=True)
        self.lib.host_checks()

    def reset(self, registration, ensemble=0, phaser=0, **overrides):
        self.lib.host_reset()
        p=DEFAULT[:]
        p[0]=ANCHORS[registration]
        p[3]=ensemble
        p[7]=phaser
        for k,v in overrides.items():
            p[{'attack':1,'release':2,'rate':4,'depth':5,'feedback':6}[k]]=v
        self.params(p)
    def params(self,p):
        self.p=p[:]
        self.lib.host_params((C.c_int*8)(*p))
    def audio(self,blocks):
        buf=(C.c_int*(blocks*128))()
        self.lib.host_audio(buf,blocks)
        return array('h',(v>>16 for v in buf))
    def key(self,i,n,velocity=105):
        self.lib.host_key(i,n,velocity)
    def off(self,i):
        self.lib.host_off(i)

def db(v):
    return 10*math.log10(max(1e-20,v))
def measurements(audio):
    left, right=audio[::2],audio[1::2]
    ll=sum(s*s for s in left); rr=sum(s*s for s in right)
    lr=sum(a*b for a,b in zip(left,right))
    return dict(rms_db=round(db((ll+rr)/(len(audio)*32768**2)),2),
                peak_db=round(2*db(max(map(abs,audio))/32768),2),
                correlation=round(lr/max(1,math.sqrt(ll*rr)),3),
                mono_change_db=round(db((ll+rr+2*lr)/max(1,2*(ll+rr))),2))

def phrase(h, stop):
    return phrase_at(h,ANCHORS[stop])

def phrase_at(h,position):
    h.reset(0)
    p=h.p[:]; p[0]=position; h.params(p)
    part=array('h')
    for i,n in enumerate(PHRASE):
        h.key(i,n); part.extend(h.audio(206)); h.off(i); part.extend(h.audio(52))
    part.extend(h.audio(345))
    return part

def chord(h,ens,ph,held_blocks=3450):
    h.reset(1,ens,ph)
    for i,n in enumerate(CHORD): h.key(i,n)
    part=h.audio(held_blocks)
    for i in range(4): h.off(i)
    part.extend(h.audio(690))
    return part

def write_wav(path,audio):
    data=audio
    if sys.byteorder!='little':
        data=array('h',audio); data.byteswap()
    with wave.open(str(path),'wb') as wav:
        wav.setparams((2,2,RATE,0,'NONE','not compressed'))
        wav.writeframes(data.tobytes())

def render_audition(h,trace,out):
    # Keep the original ensemble chord and its actual encoder performance.
    h.reset(0,54)
    raw=FACTORY_WORDS[:]
    raw[0]=0
    h.lib.host_raw_params((C.c_int*8)(*raw))
    for i,n in enumerate(CHORD):
        h.key(i,n)
    total=h.audio(475)
    times={'Dm7, upward sweep':0.0}

    def clock():
        return round(len(total)/(2*RATE),3)

    for sign,word in trace:
        raw[0]=word
        h.lib.host_raw_params((C.c_int*8)(*raw))
        blocks=80 if sign>0 else 45
        logical=word*1535>>16
        if sign>0 and logical in (ANCHORS[6],ANCHORS[9],767):
            times['Hold '+NAMES[ANCHORS.index(logical)]]=clock()
            blocks+=700
        total.extend(h.audio(blocks))
    times['Return to violin']=clock()
    total.extend(h.audio(300))
    for i in range(4):
        h.off(i)
    total.extend(h.audio(650))

    # Resolve the Dm7 with two close-voiced chords on the factory string duet.
    h.lib.host_raw_params((C.c_int*8)(*FACTORY_WORDS))
    for name,notes,blocks in [('G7',(43,53,59,62),1900),
                              ('Cmaj7',(48,52,59,64),2150)]:
        times[name]=clock()
        for i,n in enumerate(notes):
            h.key(i,n)
        total.extend(h.audio(blocks))
        for i in range(len(notes)):
            h.off(i)
        total.extend(h.audio(85))

    remaining=30*RATE-len(total)//2
    assert remaining>0
    total.extend(h.audio((remaining+BLOCK-1)//BLOCK)[:remaining*2])
    write_wav(out,total)
    return times

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=ROOT/'dist')
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pleat-audio-') as tmp:
        h=Host(Path(tmp))
        from verify_panel import verify
        print(json.dumps(render_audition(h,verify(),args.out/'Fantastico WHAT.wav'),indent=2))

if __name__=='__main__':
    main()
