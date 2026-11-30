"""Compare the approved solo timbres, audit the new layer map, and render the actual engine."""
import ctypes as C
import json
import math
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import hashlib
from audition import ROOT, Host, NAMES, phrase, render_audition
from verify_audio import family_weights, snapshot
from verify_panel import verify as verify_panel
from tables import ANCHORS, FAMILIES

def instrument(source,tmp):
    # Identical passive meters in both builds, including the signals before
    # the original output knee and before either phaser fixed-point guard.
    shutil.copytree(source/'src',tmp/'src')
    shutil.copytree(source/'tests',tmp/'tests')
    runpy.run_path(str(source/'tools/tables.py'))['generate'](tmp/'src/waves.inc')
    fx=tmp/'src/effects.h'
    text=fx.read_text().replace('#pragma once','''#pragma once
static int prePeak, phaserClips, stagePeak[2];
static void stageMeter(int i,int l,int r) {
    for (int x=0;x<2;++x) {
        int v=x ? r : l;
        if (v<0) v=-v;
        if (v>stagePeak[i]) stagePeak[i]=v;
    }
}
static int observeGuard(int x,int low,int high);''')
    text=text.replace('struct Phaser {','''static int observeGuard(int x,int low,int high) {
        if (x<low || x>high) ++phaserClips;
        return limit(x,low,high);
    }
struct Phaser {''').replace('int x=limit(dry+','int x=observeGuard(dry+').replace('int y=limit(memory','int y=observeGuard(memory')
    fx.write_text(text)
    synth=tmp/'src/synth.cpp'
    synth.write_text(synth.read_text().replace('    int magnitude=sample<0', '    if (sample>prePeak) prePeak=sample;\n    if (-sample>prePeak) prePeak=-sample;\n    int magnitude=sample<0').replace('    if (word>=-402653184', '    int magnitude=(word>>14); if (magnitude<0) magnitude=-magnitude;\n    if (magnitude>prePeak) prePeak=magnitude;\n    if (word>=-402653184'))
    synth.write_text(synth.read_text().replace('ensemble.process(l,r);','stageMeter(0,l,r); ensemble.process(l,r); stageMeter(1,l,r);'))
    driver=tmp/'driver.cpp'
    driver.write_text('''#include "tests/host.cpp"
extern "C" int bench(int kind,int mode,double* stats) {
    const int notes[3][6]={{36,48,55,60,64,71},{72,79,83,86,91,96},{60,60,60,60,60,60}};
    int p[8]={0,0,100,mode ? 85 : 0,32,100,100,mode ? 90 : 0};
    int buf[128]; double peak=0;
    host_reset(); prePeak=phaserClips=stagePeak[0]=stagePeak[1]=0;
    for (int i=0;i<6;++i) host_key(i,notes[kind][i],127);
    for (int pos=0;pos<=767;++pos) {
        p[0]=pos; host_params(p);
        for (int k=0;k<32;++k) {
            int t=pos*32+k;
            if (t%198==92) for (int i=0;i<6;i+=2) host_off(i);
            if (t%198==138) for (int i=0;i<6;i+=2) host_key(i,notes[kind][i],127);
            host_audio(buf,1);
            for (int s:buf) peak=std::max(peak,std::abs((double)s));
        }
    }
    stats[0]=peak/2147483648.; stats[1]=prePeak/32768.;
    stats[2]=phaserClips; stats[3]=host_clips();
    stats[4]=stagePeak[0]/32768.; stats[5]=stagePeak[1]/32768.;
    return 0;
}''')
    lib=tmp/'host.dylib'
    subprocess.run(['clang++','-std=c++11','-O2','-shared','-DPLEAT_DESKTOP',driver,'-o',lib],check=True)
    h=object.__new__(Host); h.lib=C.CDLL(str(lib)); return h

def note(h,pos):
    h.reset(3,54,70); h.params([pos,20,39,54,32,58,26,70])
    for i,n in enumerate([48,55,60,64]): h.key(i,n)
    return h.audio(420)

def sweep_levels(h):
    # Same four held pitches and phase window for each raw position, so local
    # beating cannot masquerade as a knob-induced level change.
    levels=[]
    buf=(C.c_int*(128*64))()
    for p in range(768):
        h.reset(3); h.params([p,0,39,0,32,58,26,0])
        for i,n in enumerate([50,57,60,65]): h.key(i,n)
        h.lib.host_audio(buf,64)
        h.lib.host_audio(buf,64)
        levels.append(10*math.log10(sum(float(x)*x for x in buf)/len(buf)/(2**31)**2))
    anchors=ANCHORS
    dips=[]; bumps=[]
    for a,b in zip(anchors,anchors[1:]):
        dips.append(min(levels[a],levels[b])-min(levels[a:b+1]))
        bumps.append(max(levels[a:b+1])-max(levels[a],levels[b]))
    return dict(interior_dips_db=[round(x,3) for x in dips], interior_bumps_db=[round(x,3) for x in bumps],largest_adjacent_step_db=round(max(abs(x-y) for x,y in zip(levels,levels[1:])),3),
                largest_interior_dip_db=round(max(dips),3),largest_interior_bump_db=round(max(bumps),3))

def check_layers(h):
    # Independent specification in cello, viola, violin, organ, brass, choir order.
    percents=[0,6,12,18,24,30,36,42,48,54,60,66,72,78,84,93,100]
    assert ANCHORS==[round(p*767/100) for p in percents]
    expected=["001000","011000","010000","110000","100000","100001","000001","000001",
              "000101","000100","000110","000010","100010","100110","100100","100101","100111"]
    heights=[1,.61,1,.61,1,.61,1,1,.61,1,.61,1,.61,.46,.61,.46,.38]
    solos=[ANCHORS[NAMES.index(family)] for family in FAMILIES]
    fits=[]; max_leak=0.
    for midi in (48,60,72):
        sources=[snapshot(h,p,midi) for p in solos]
        positions=range(768) if midi==60 else sorted(set(ANCHORS+[(a+b)//2 for a,b in zip(ANCHORS,ANCHORS[1:])]))
        weights={p:family_weights(sources,snapshot(h,p,midi)) for p in positions}
        for i,p in enumerate(ANCHORS):
            row=weights[p]
            for enabled,gain in zip(expected[i],row):
                assert abs(gain-(heights[i] if enabled=='1' else 0))<.012,(midi,i,row)
            if midi==60: fits.append([round(x,4) for x in row])
        for i,(a,b) in enumerate(zip(ANCHORS,ANCHORS[1:])):
            left,right=weights[a],weights[b]
            for p in range(a,b+1):
                if p not in weights: continue
                u=(p-a)/(b-a)
                for j,gain in enumerate(weights[p]):
                    # A linear rank fade should track the measured isolated
                    # endpoints, including families entering and leaving silence.
                    assert abs(gain-(left[j]+u*(right[j]-left[j])))<.012,(midi,p,j,gain)
                    if expected[i][j]==expected[i+1][j]=='0':
                        max_leak=max(max_leak,abs(gain))
                        assert abs(gain)<.012,(midi,p,FAMILIES[j],gain)
    return dict(family_order=FAMILIES,named_gains=fits,largest_abs_inactive_fit=round(max_leak,6))

def run():
    dest=ROOT/'dist/v6'; dest.mkdir(exist_ok=True)
    trace=verify_panel()
    with tempfile.TemporaryDirectory() as folder:
        t=Path(folder)
        metered=instrument(ROOT,t/'metered')
        clean=t/'clean'; clean.mkdir(); actual=Host(clean)
        reference=json.loads((ROOT/'tests/solo-phrases.sha256.json').read_text())
        for pos in [0,2,4,6,7,9,11]:
            wet=note(actual,ANCHORS[pos])
            assert wet==note(metered,ANCHORS[pos]),NAMES[pos]
            pcm=phrase(actual,pos).tobytes()+wet.tobytes()
            assert hashlib.sha256(pcm).hexdigest()==reference[NAMES[pos]],NAMES[pos]
        times=render_audition(actual,trace,dest/'Fantastico WHAT.wav')
        report=dict(audition_seconds=times,layers=check_layers(actual),held_chord_levels=sweep_levels(metered))
        assert report['held_chord_levels']['largest_adjacent_step_db']<.1
        cases={}
        for kind,chord in enumerate(['low','high','aligned']):
            for mode,effects in enumerate(['dry','both']):
                stats=(C.c_double*6)(); metered.lib.bench(kind,mode,stats)
                assert stats[2]==stats[3]==0
                keys=['output_dbfs','pre_knee_db','ensemble_in_db','ensemble_out_db']
                cases[chord+'_'+effects]=dict(zip(keys,[round(20*math.log10(stats[j]),4) for j in (0,1,4,5)]),
                                              phaser_guard_hits=int(stats[2]),hard_clips=int(stats[3]))
        report['stress']=cases
        (dest/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(times,indent=2)); print(report['stress'])
if __name__=='__main__': run()
