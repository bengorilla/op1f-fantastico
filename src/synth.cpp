#include "abi.h"
#include "waves.inc"
#include "effects.h"
#include "knobs.h"

// The host gates each of its six voices; the stage clock runs through silent
// blocks too. A phase is measured in cycles of the lowest sounding rank.
struct Voice {
    unsigned phase, vocalPhase, previousStep;
    int note, envelope, active, gate, lastDry, lastChoir, position, band, drop;
};
static Voice voices[6];
static Ensemble ensemble;
static Vowel vowel;
static Phaser phaser;
static unsigned sampleClock, claimed, previousSlot, running, vocalBus, vocalTail;
static int targets[5], smoothed[5];
static bool transportEncoded, sounding;
static unsigned quietBlocks;
static volatile unsigned stageAvailable;

extern "C" void pleat_stage_available(unsigned value) OP1F_NAMED("pleat_stage_available");
void pleat_stage_available(unsigned value) { stageAvailable=value; }

static int noteFor(unsigned step) {
    int low=0, high=127;
    while (low<high) {
        int mid=(low+high)>>1;
        unsigned boundary=pitch[mid]+((pitch[mid+1]-pitch[mid])>>1);
        if (step>boundary) low=mid+1;
        else high=mid;
    }
    return low;
}
static inline int readWave(const short* table,unsigned phase) {
    unsigned i=phase>>24;
    return table[i]+(((table[i+1]-table[i])*(int)((phase>>16)&255))>>8);
}
static int nextEnvelope(Voice& v,const int* values) {
    if (v.gate) return limit(v.envelope+(int)attackBlocks[values[1]],0,1<<24);
    int coefficient=(int)releaseCoeff[values[2]];
    int product=(v.envelope>>11)*coefficient + (((v.envelope&2047)*coefficient)>>11);
    int fall=(product+511)>>9;
    return v.envelope-fall<512 ? 0 : v.envelope-fall;
}
static inline int pcm(int sample) {
    return (int)((unsigned)limit(sample,-32768,32767)<<16);
}
// Use two guard bits on the way through the host mixer. A phase-locked unison
// can sum six voltage peaks coherently. Restore nominal gain after the effects.
static int outputWord(int sample) {
    int magnitude=sample<0 ? -sample : sample;
    if (magnitude<=24576) return pcm(sample);
    int over=limit(magnitude-24576,0,131071);
    int i=over>>8;
    int peak=peakCurve[i]+(((peakCurve[i+1]-peakCurve[i])*(over&255))>>8);
    return pcm(sample<0 ? -peak : peak);
}
static int dryMakeup(int word) {
    if (word>=-402653184 && word<=402653184) return word*4;
    return outputWord(word>>14);
}
static void silence(int* out,unsigned frames) {
    for (unsigned i=0;i<2*frames;++i) out[i]=0;
}
static void clearBus() {
    // The validity count makes old delay samples unreachable without a buffer clear.
    ensemble.valid=0;
    for (int j=0;j<3;++j) vowel.low[j]=vowel.band[j]=0;
    for (int c=0;c<2;++c) {
        phaser.feedbackSample[c]=0;
        for (int s=0;s<4;++s) phaser.memory[c][s]=0;
    }
    vocalTail=0;
}

extern "C" void fantastico_render(const Op1fVoiceBlock* b) {
    if (b->bytes<52 || b->frames!=128 || b->rate!=88200 || b->voice>=6 || !b->values) {
        silence(b->out,b->frames);
        return;
    }
    // The card receives native snapshot words. Restore the original musical
    // ranges before any envelope, wavetable or modulation lookup.
    int p[8];
    for (unsigned i=0;i<8;++i) p[i]=heardValue(i,b->values[i]);
    if (!claimed || previousSlot!=b->slot || !stageAvailable) {
        if (running && previousSlot!=b->slot) { clearBus(); running=0; }
        previousSlot=b->slot;
        transportEncoded=stageAvailable!=0;
        for (int i=0;i<5;++i) targets[i]=p[i+3];
        claimed=1;
    }
    Voice& v=voices[b->voice];
    bool begins=b->events & OP1F_VOICE_BEGINS;
    if (b->events & OP1F_VOICE_FRESH) {
        v.active=0;
        v.lastDry=v.lastChoir=0;
    }
    if (!v.active && !begins) { silence(b->out,128); return; }

    sounding=true;
    if (begins || b->step!=v.previousStep) {
        v.note=noteFor(b->step);
        v.previousStep=b->step;
    }
    int note=v.note;
    unsigned diff=b->step>pitch[note] ? b->step-pitch[note] : pitch[note]-b->step;
    bool tempered=diff<=(pitch[note]>>15)+2;
    unsigned oct=bandOf[note]>>1;
    unsigned base=((b->step>>oct)+1)>>1;
    unsigned increment=tempered ? subStep[note] : base<<oct;
    int drop=choirDrop[note], band=bandOf[note];
    unsigned vocalInc=increment>>drop;
    int oldDry=0, oldChoir=0;
    // Equal-tempered octaves use exact binary shifts of one master divider.
    // Anchor gates to elapsed time, integrate a moving bend/glide continuously.
    if (begins) {
        oldDry=v.lastDry;
        oldChoir=v.lastChoir;
        v.phase=sampleClock*increment+seed[note];
        v.vocalPhase=sampleClock*vocalInc+seed[note-12*drop];
        v.position=p[0];
        v.envelope=0;
        v.active=v.gate=1;
    } else if (band!=v.band || drop!=v.drop) {
        // Bridge the small brightness change at a wavetable bank boundary.
        // Capture the difference from the new waveform below.
        oldDry=v.lastDry;
        oldChoir=v.lastChoir;
        if (drop!=v.drop) v.vocalPhase=sampleClock*vocalInc+seed[note-12*drop];
    }
    bool bridge=!begins && band!=v.band;
    v.band=band;
    v.drop=drop;
    if (!begins && (b->events & OP1F_VOICE_ENDS)) v.gate=0;
    int env=v.envelope;
    v.envelope=nextEnvelope(v,p);
    if (b->events & OP1F_VOICE_ENDS) v.gate=0;
    int envSlope=(v.envelope-env)>>7;

    int start=v.position;
    int end=start+limit(p[0]-start,-4,4);
    int stop=pairAt(start);
    if (end<start && start==anchor(stop) && stop>0) --stop;
    end=limit(end,anchor(stop),anchor(stop+1));
    v.position=end;
    int blend=start==anchor(stop+1) ? 16384 : stopWeight[start];
    int finalBlend=end==anchor(stop+1) ? 16384 : stopWeight[end];
    int blendFine=blend*128, blendChange=finalBlend-blend;
    const short* a=wave[band][stop];
    const short* z=wave[band][stop+1];
    int cg=choirGain[band][stop], cgDiff=choirGain[band][stop+1]-cg;
    int choirLevel=cg+((cgDiff*blend)>>14);
    int choirEnd=cg+((cgDiff*finalBlend)>>14);
    int choirRamp=(choirEnd-choirLevel)*128;
    int choirGainFine=choirLevel*16384;
    bool hasChoir=choirLevel || choirEnd || oldChoir;
    bool separate=transportEncoded;
    if (hasChoir && separate) vocalBus=1;
    // At a named stop one lookup supplies every non-vocal rank.
    bool fading=blendChange!=0 || (blend>0 && blend<16384);
    if (!fading && blend==16384) a=z;
    for (int i=0;i<128;++i) {
        int tone=readWave(a,v.phase);
        if (fading) {
            // The two tables are sums of the same phase-locked family ranks.
            // Interpolation therefore interpolates their actual rank gains.
            tone+=((readWave(z,v.phase)-tone)*blend)>>14;
        }
        int dry=(tone*(env>>10))>>14;
        int choir=0;
        if (hasChoir) {
            int source=readWave(exciter[band],v.vocalPhase);
            choir=((source*(choirGainFine>>14))>>14)*(env>>10)>>14;
        }
        if (i==0 && bridge) { oldDry-=dry; oldChoir-=choir; }
        dry+=(oldDry*(128-i))>>7;
        choir+=(oldChoir*(128-i))>>7;
        if (separate) {
            b->out[2*i]=(int)((unsigned)(dry+choir)<<14);
            b->out[2*i+1]=(int)((unsigned)dry<<14);
        } else {
            b->out[2*i]=b->out[2*i+1]=pcm(dry+choir);
        }
        v.lastDry=dry;
        v.lastChoir=choir;
        env+=envSlope;
        blendFine+=blendChange;
        blend=blendFine>>7;
        choirGainFine+=choirRamp;
        v.phase+=increment;
        v.vocalPhase+=vocalInc;
    }
    if (!v.envelope) v.active=0;
}

extern "C" void pleat_stage(const Op1fBlock* b) {
    if (b->host || b->point!=OP1F_AT_INSTRUMENT || b->bytes<36 || b->frames!=64) return;
    stageAvailable=1;
    sampleClock+=128;
    if (!claimed) {
        if (running) clearBus();
        running=vocalBus=quietBlocks=0;
        sounding=false;
        return;
    }
    claimed=0;
    if (!transportEncoded) { sounding=false; return; }
    if (sounding) quietBlocks=0;
    else if (quietBlocks<64) ++quietBlocks;
    sounding=false;
    // Beyond the last voice allow 93 ms for delay/filter tails. Retire
    // quantized filter states once the native stereo input is also silent.
    if (quietBlocks==64) {
        int nonzero=0;
        for (unsigned i=0;i<64;++i) nonzero|=b->left[i]|b->right[i];
        if (!nonzero) {
            if (running) clearBus();
            running=vocalBus=0;
            return;
        }
    }
    int control[5];
    for (int j=0;j<5;++j) {
        int goal=targets[j]*256;
        int diff=goal-smoothed[j];
        if (!running || (diff>=-16 && diff<=16)) smoothed[j]=goal;
        else smoothed[j]+=diff>>4;
        control[j]=(smoothed[j]+128)>>8;
    }
    running=1;
    ensemble.prepare(control[0]);
    phaser.prepare(control[1],control[2],control[3],control[4]);
    if (vocalBus) vocalTail=32;
    for (unsigned i=0;i<64;++i) {
        int l=b->left[i]>>14, r=b->right[i]>>14;
        if (vocalTail) {
            // The native stereo voice mixer carries two stems through its envelope
            // and velocity. Left = ranks + exciter, right = ranks. Decode once.
            int sung=vowel.process(vocalBus ? l-r : 0);
            if (vocalBus) l=r;
            l+=sung;
            r+=sung;
        }
        ensemble.process(l,r);
        if (control[4]) phaser.process(l,r);
        if (control[0] || control[4] || vocalTail) {
            b->left[i]=outputWord(l);
            b->right[i]=outputWord(r);
        } else {
            b->left[i]=dryMakeup(b->left[i]);
            b->right[i]=dryMakeup(b->right[i]);
        }
    }
    if (!vocalBus && vocalTail && !--vocalTail)
        for (int j=0;j<3;++j) vowel.low[j]=vowel.band[j]=0;
    if (!control[4]) {
        for (int c=0;c<2;++c) {
            phaser.feedbackSample[c]=0;
            for (int j=0;j<4;++j) phaser.memory[c][j]=0;
        }
    }
    vocalBus=0;
}
