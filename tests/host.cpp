// Native harness. Both audio entry points and their state are the pack's C++.
// Model the host between them: centred stereo, velocity/volume, a two-sample
// decimator and the long T2 release of the supplied preset.
#include "../src/synth.cpp"
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>

struct Key {
    unsigned step, event;
    bool running, released;
    int velocity;
    double nativeLevel;
};
static Key keys[6];
static unsigned count, maxCalls;
static int effectParams[8];
static unsigned clippedMix, clippedOut;
static double elapsedMicros;
extern "C" void host_reset() {
    std::memset(voices,0,sizeof(voices));
    ensemble=Ensemble{};
    phaser=Phaser{};
    vowel=Vowel{};
    sampleClock=claimed=count=maxCalls=previousSlot=running=vocalBus=vocalTail=0;
    std::memset(smoothed,0,sizeof(smoothed));
    pleat_stage_available(1);
    transportEncoded=true; sounding=false; quietBlocks=0;
    std::memset(keys,0,sizeof(keys));
    clippedMix=clippedOut=0;
    elapsedMicros=0;
}
extern "C" void host_raw_params(const int* p) { std::copy(p,p+8,effectParams); }
static void nativeWords(const int* p,int* native) {
    native[0]=stopWord(p[0]);
    for (int i=1;i<8;++i) native[i]=(p[i]*65536+200)/201;
}
extern "C" void host_params(const int* p) { nativeWords(p,effectParams); }
static void renderLogical(Op1fVoiceBlock b) {
    int raw[8]; nativeWords(b.values,raw); b.values=raw;
    fantastico_render(&b);
}
extern "C" void host_key(int index,int note,int velocity) {
    Key& k=keys[index];
    if (!k.running) k.event|=OP1F_VOICE_FRESH;
    k.running=true;
    k.released=false;
    k.nativeLevel=1.;
    k.event|=OP1F_VOICE_BEGINS;
    k.step=(unsigned)std::round(440*std::exp2((note-69)/12.)*4294967296./88200.);
    k.velocity=velocity;
}
extern "C" void host_off(int index) {
    keys[index].event|=OP1F_VOICE_ENDS;
    keys[index].released=true;
}
static int saturateMix(int64_t x) {
    if (x>INT32_MAX || x<INT32_MIN) ++clippedMix;
    return (int)std::max<int64_t>(INT32_MIN,std::min<int64_t>(INT32_MAX,x));
}
extern "C" void host_audio(int* out,int blocks) {
    auto begin=std::chrono::steady_clock::now();
    for (int block=0;block<blocks;++block) {
        int64_t sumL[64]{},sumR[64]{};
        int left[64],right[64],voice[256];
        unsigned calls=0;
        for (unsigned i=0;i<6;++i) {
            Key& k=keys[i];
            if (!k.running) continue;
            Op1fVoiceBlock b={52,0,i,128,88200,voice,effectParams,k.step,k.velocity<<24,k.event,0,0,nullptr};
            fantastico_render(&b);
            k.event=0;
            const double gain=k.velocity/127.*(27000./32767.)*k.nativeLevel;
            for (unsigned j=0;j<64;++j) {
                sumL[j]+=(int64_t)((voice[4*j]*.5+voice[4*j+2]*.5)*gain);
                sumR[j]+=(int64_t)((voice[4*j+1]*.5+voice[4*j+3]*.5)*gain);
            }
            if (k.released) k.nativeLevel*=0.998887; // About 9 seconds to -60 dB.
            if (k.nativeLevel<.0001) k.running=false;
            ++calls;
        }
        maxCalls=std::max(calls,maxCalls);
        for (int j=0;j<64;++j) { left[j]=saturateMix(sumL[j]); right[j]=saturateMix(sumR[j]); }
        Op1fBlock b={36,OP1F_AT_INSTRUMENT,0,64,left,right,0,0,count++};
        pleat_stage(&b);
        for (int i=0;i<64;++i) {
            if (left[i]>=2147418112 || left[i]==INT32_MIN || right[i]>=2147418112 || right[i]==INT32_MIN) ++clippedOut;
            *out++=left[i]; *out++=right[i];
        }
    }
    elapsedMicros+=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-begin).count();
}
extern "C" double host_time() { return elapsedMicros; }
extern "C" int host_clips() { return clippedMix+clippedOut; }
extern "C" int host_voices() { return (int)maxCalls; }
extern "C" int host_memory() { return sizeof(voices)+sizeof(ensemble)+sizeof(phaser)+sizeof(vowel); }
extern "C" void host_checks() {
    int p[8]={224,20,39,54,32,58,26,0};
    int out[128], untouched[64], l[64], r[64];
    host_reset(); host_params(p);
    for (int i=0;i<64;++i) untouched[i]=l[i]=r[i]=78923*(i-20);
    Op1fBlock b={36,OP1F_AT_INSTRUMENT,0,64,l,r,0,0,0};
    pleat_stage(&b);
    assert(!std::memcmp(l,untouched,sizeof(l)) && !std::memcmp(r,untouched,sizeof(r)));
    host_key(0,48,105);
    for (int i=0;i<43;++i) host_audio(out,1);
    host_key(4,60,105);
    host_audio(out,1);
    assert(voices[4].phase==voices[0].phase*2u);
    unsigned previous=voices[0].phase;
    host_key(0,48,105); host_audio(out,1);
    assert(voices[0].phase==previous+subStep[48]*128u && voices[4].phase==voices[0].phase*2u);
    assert(voices[0].envelope==(int)attackBlocks[20]);
    host_off(0);
    for (int i=0;i<125;++i) host_audio(out,1);
    unsigned held=voices[4].phase;
    assert(voices[0].envelope<voices[4].envelope && voices[4].envelope==1<<24);
    p[0]=767; host_params(p);
    for (int i=0;i<200;++i) host_audio(out,1);
    assert(voices[4].envelope==1<<24 && voices[4].phase==held+subStep[60]*128u*200);
    // Drawing a new registration never signals a new gate. All MIDI octaves
    // have exactly the same divider relationship, even across clock wrap.
    for (int n=0;n<116;++n) assert(subStep[n+12]==2u*subStep[n] && seed[n+12]==2u*seed[n]);
    sampleClock=0xffffff00u;
    host_key(0,60,100); host_audio(out,1);
    host_key(1,72,100); host_audio(out,1);
    assert(voices[1].phase==2u*voices[0].phase);
    host_key(2,72,100); host_off(2); host_audio(out,1);
    assert(!voices[2].gate && voices[2].envelope>0);
    // At each new Stop value the first source sample must equal the one
    // rendered if the player had held the previous setting. Walk both ways.
    host_reset(); p[0]=0; host_params(p); host_key(0,60,100);
    for (int i=0;i<100;++i) host_audio(out,1);
    int raw[256];
    Op1fVoiceBlock heldBlock={52,0,0,128,88200,raw,p,pitch[60],0,0,0,0,nullptr};
    for (int move=1;move<=1534;++move) {
        int target=move<=767 ? move : 1534-move;
        Voice saved=voices[0];
        renderLogical(heldBlock);
        int firstL=raw[0], firstR=raw[1];
        voices[0]=saved; p[0]=target;
        renderLogical(heldBlock);
        assert(raw[0]==firstL && raw[1]==firstR);
        assert(voices[0].phase==saved.phase+subStep[60]*128u && voices[0].envelope==(1<<24));
    }
    // Wrong owners and the drum stage pass through word for word.
    claimed=1; b.host=1; pleat_stage(&b); assert(claimed);
    assert(!std::memcmp(l,untouched,sizeof(l)) && !std::memcmp(r,untouched,sizeof(r)));
    b.host=0; b.point=OP1F_AT_INSTRUMENT+1; pleat_stage(&b); assert(claimed);
    host_reset();
    b.point=OP1F_AT_INSTRUMENT; claimed=1; std::memset(targets,0,sizeof(targets));
    pleat_stage(&b);
    for (int i=0;i<64;++i) assert(l[i]==untouched[i]*4 && r[i]==untouched[i]*4);
    // A missing first gate and a fresh slot are silent.
    int buffer[256];
    Op1fVoiceBlock empty={52,2,3,128,88200,buffer,p,pitch[60],0,OP1F_VOICE_FRESH,0,0,nullptr};
    renderLogical(empty);
    for (int x:buffer) assert(x==0);
    // A stolen voice starts its new gate at the preceding sample's level on
    // both buses. The outgoing value fades away over the first 128 frames.
    host_reset(); empty.voice=0; empty.step=pitch[48];
    empty.events=OP1F_VOICE_FRESH | OP1F_VOICE_BEGINS;
    for (int k=0;k<80;++k) {
        renderLogical(empty); empty.events=0;
    }
    int previousLeft=buffer[254], previousRight=buffer[255];
    empty.events=OP1F_VOICE_BEGINS; empty.step=pitch[74];
    renderLogical(empty);
    assert(buffer[0]==previousLeft && buffer[1]==previousRight);
    // Bypass on the phaser equals the independently invoked ensemble exactly.
    Ensemble reference{};
    host_reset(); claimed=1; targets[0]=54;
    reference.prepare(54);
    for (int block=0;block<32;++block) {
        if (block) reference.prepare(54);
        for (int i=0;i<64;++i) l[i]=r[i]=untouched[i]*512;
        claimed=1; pleat_stage(&b);
        for (int i=0;i<64;++i) {
            int a=(untouched[i]*512)>>14, z=a;
            reference.process(a,z);
            assert(l[i]==outputWord(a) && r[i]==outputWord(z));
        }
    }
    host_reset();
}
#include "performance.cpp"
