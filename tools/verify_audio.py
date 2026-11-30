"""Acceptance checks against rendered stereo PCM, plus preset-word round trips."""
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from ctypes import c_double
from tables import ANCHORS
from audition import ROOT, Host, DEFAULT, NAMES, PHRASE, RATE, chord, phrase, measurements

def power(samples):
    return sum(x*x for x in samples)/len(samples)

def read_knobs(words, params):
    # value_of() and ratio() in the pinned OpenField engine implementation.
    # The stock dsynth preset's eight words span 0..32767.
    assert all(p['high']==32767 for p in params)
    return [w*(201 if i else 1535)>>16 for i,w in enumerate(words)]

def check_recall(h,tmp):
    recipe=json.loads((ROOT/'recipe.json').read_text())
    params=recipe['card']['asks'][0]['params']
    sound=json.loads((ROOT/'string-duet.json').read_text())
    assert recipe['card']['input']=='pleat_input'
    assert sound['op1f_engine']=='fantastico' and read_knobs(sound['knobs'],params)==DEFAULT
    words=sound['knobs'][:]
    for shift in (False,True):
        for encoder in range(4):
            slot=encoder+4*shift
            before=read_knobs(words,params)
            words[slot]=(31673-2791*slot)
            after=read_knobs(words,params)
            assert [i for i in range(8) if before[i]!=after[i]]==[slot]
    def render(values):
        h.reset(0); h.params(values)
        for i,n in enumerate(PHRASE): h.key(i,n)
        return h.audio(420)
    preset=tmp/'saved.json'
    reference=render(after)
    preset.write_text(json.dumps(dict(sound,knobs=words)))
    h.reset(0)
    saved=json.loads(preset.read_text())
    assert saved['knobs']==words and saved['op1f_engine']=='fantastico'
    recalled=read_knobs(saved['knobs'],params)
    assert recalled==after and render(recalled)==reference
    return recalled

def snapshot(h,position,note=60):
    h.reset(0)
    p=h.p[:]; p[0]=position; h.params(p)
    h.key(0,note)
    h.audio(160)
    return h.audio(42)[::2]

def harmonic_energy(samples,freq):
    # Windowed Goertzel measurement at each of the first 64 divided harmonics.
    tapered=[x*(.5-.5*math.cos(2*math.pi*i/(len(samples)-1))) for i,x in enumerate(samples)]
    energies=[]
    for i in range(1,65):
        cc=2*math.cos(2*math.pi*freq*i/RATE)
        a=b=0.
        for x in tapered: a,b=x+cc*a-b,a
        energies.append(max(0,a*a+b*b-cc*a*b))
    return energies

def family_weights(sources,audio):
    def dot(a,b): return sum(x*y for x,y in zip(a,b))
    n=len(sources)
    m=[[dot(a,b) for b in sources]+[dot(a,audio)] for a in sources]
    for k in range(n):
        at=max(range(k,n),key=lambda j:abs(m[j][k]))
        m[k],m[at]=m[at],m[k]
        row=m[k]; divisor=row[k]; m[k]=[x/divisor for x in row]
        for j in range(n):
            if j!=k:
                factor=m[j][k]
                m[j]=[x-factor*y for x,y in zip(m[j],m[k])]
    gains=[row[-1] for row in m]
    predicted=[sum(g*x for g,x in zip(gains,t)) for t in zip(*sources)]
    error=math.sqrt(power([x-y for x,y in zip(predicted,audio)])/power(audio))
    assert error<.025, (error,gains)
    return gains

def pitch_motion(h,amount):
    # Track the phase of the played A3 partial in 50-ms Hann windows. Measure
    # a single output channel so stereo cancellation cannot hide modulation.
    import cmath
    frequency=220
    size=RATE//20
    basis=[cmath.exp(-2j*math.pi*frequency*i/RATE)*(.5-.5*math.cos(2*math.pi*i/(size-1)))
           for i in range(size)]
    h.reset(1,amount); h.key(0,57); h.audio(345)
    samples=h.audio(3100)[::2]
    phases=[sum(x*y for x,y in zip(samples[k:k+size],basis)) for k in range(0,len(samples)-size,size)]
    cents=[]
    for a,b in zip(phases,phases[1:]):
        deviation=cmath.phase(b*a.conjugate())*RATE/(2*math.pi*size)
        cents.append(abs(1200*math.log2((frequency+deviation)/frequency)))
    return round(max(cents),2)

def verify(h,tmp):
    recalled=check_recall(h,tmp)
    source_stops=tuple(NAMES.index(name) for name in ("Cello","Viola","Violin","Organ","Brass","Choir"))
    sources=[snapshot(h,ANCHORS[i]) for i in source_stops]
    cents={}
    for s,x in zip(source_stops,sources):
        energies=harmonic_energy(x,440*2**((60-69)/12)/2)
        cents[NAMES[s]]=round(sum(130.813*(i+1)*e for i,e in enumerate(energies))/sum(energies))
    assert cents['Cello']<cents['Viola']<cents['Violin']
    rms=[measurements(phrase(h,i))['rms_db'] for i in source_stops]
    assert max(rms)-min(rms)<2
    for i in range(6):
        for j in range(i):
            corr=sum(x*y for x,y in zip(sources[i],sources[j]))/len(sources[i])
            corr/=math.sqrt(power(sources[i])*power(sources[j]))
            assert abs(corr)<.94
    positions=sorted(set(ANCHORS+[(a+b)//2 for a,b in zip(ANCHORS,ANCHORS[1:])]))
    levels=[10*math.log10(power(snapshot(h,x))/32768**2) for x in positions]
    assert max(levels)-min(levels)<4
    modes={}
    for name,e,p in [('dry',0,0),('ensemble',54,0),('phaser',0,80),('both',54,80),('wobble',100,0)]:
        a=chord(h,e,p)
        modes[name]=measurements(a)
        if name=='dry': dry=a
        else: assert power([x-y for x,y in zip(a,dry)])/power(dry)>.015
    assert modes['phaser']['correlation']==1 and modes['ensemble']['correlation']<.96
    assert modes['ensemble']['mono_change_db']>-1.5
    pitch_cents={str(a):pitch_motion(h,a) for a in (0,54,100)}
    assert pitch_cents['54']<5 and pitch_cents['100']>pitch_cents['54']*2
    stats=(c_double*5)()
    h.lib.host_stress(stats); h.lib.host_ranges()
    assert stats[2]==0
    return dict(recalled_eight_values=recalled,dry_phrase_level_span_db=round(max(rms)-min(rms),2),
                harmonic_centroid_hz_on_C4=cents,centre_and_halfblend_range_db=round(max(levels)-min(levels),2),
                chord_modes=modes,peak_partial_motion_cents=pitch_cents,six_voice_mean_us_per_block=round(stats[0],3),
                six_voice_automated_mean_us_per_block=round(stats[1],3),
                stress_mix_or_output_clips=int(stats[2]),stress_final_peak_pcm16=int(stats[3]),
                peak_concurrent_voices=int(stats[4]),device_cpu_headroom=None)

if __name__=='__main__':
    with TemporaryDirectory(prefix='pleat-check-') as temp:
        tmp=Path(temp)
        print(json.dumps(verify(Host(tmp),tmp),indent=2))
