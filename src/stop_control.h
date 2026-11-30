// Included by the T1 adapter and its host contract test.
// Each grid includes every named stop at a whole encoder step.
#include "travel.inc"
#include "knobs.h"
static int turnWhat(int word,int amount) {
    if (!amount) return word;
    bool up=amount>0;
    const unsigned short* grid=up ? travelUp : travelDown;
    int end=up ? 98 : 95, lo=0, hi=end;
    while (lo<hi) {
        int mid=(lo+hi+1)>>1;
        if (grid[mid]<=word) lo=mid; else hi=mid-1;
    }
    int travel=lo*1024;
    if (grid[lo]!=word && lo<end) {
        // Find the fractional detent corresponding to a saved or automated value.
        int span=grid[lo+1]-grid[lo], from=(word-grid[lo])*1024;
        int fraction=0;
        for (int bit=512;bit;bit>>=1)
            if ((fraction+bit)*span<=from) fraction+=bit;
        travel+=fraction;
    }
    travel+=amount;
    if (travel<=0) return 0;
    if (travel>=end*1024) return 32767;
    int k=travel>>10;
    int target=grid[k]+(((grid[k+1]-grid[k])*(travel&1023)+512)>>10);
    int pos=heardValue(0,word), pair=pairAt(pos);
    int next=up ? pair+1 : pair;
    if (!up && pos==anchor(next) && next>0) --next;
    int center=stopWord(anchor(next));
    if (amount<=1024 && amount>=-1024 &&
        ((word<center && target>center) || (word>center && target<center)))
        return center;
    return target;
}
static int turnedWord(unsigned index,int word,int amount) {
    // A turn longer than a full physical sweep can be clamped before scaling.
    if (amount>131072) return 32767;
    if (amount< -131072) return 0;
    if (!index) return turnWhat(word,amount);
    // Four times the OS 1.7.3 dsynth row sensitivity (10485 in Q15).
    int result=word+((amount*10485)>>13);
    return result<0 ? 0 : result>32767 ? 32767 : result;
}

struct Turn { unsigned slot,index,generation; int amount; };
// Only the key thread publishes, only the display thread consumes. Keep event
// order so reversing against an endpoint works even between display frames.
static Turn queue[256];
static volatile unsigned written, readTurns, generation[8];
static inline void publishBarrier() { __asm__ __volatile__("" ::: "memory"); }

extern "C" void pleat_changed(unsigned,unsigned,unsigned) OP1F_NAMED("pleat_changed");
void pleat_changed(unsigned where,unsigned slot,unsigned event) {
    if (where!=OP1F_KEEP_SYNTH || slot>=8 || event==OP1F_KEPT_SAVED) return;
    ++generation[slot];
}
extern "C" int pleat_input(const Op1fInput*) OP1F_NAMED("pleat_input");
int pleat_input(const Op1fInput* e) {
    unsigned slot=place;
    if (e->bytes<32 || !e->mine || e->what!=OP1F_TURN || e->key>=4 || slot>=8) return 0;
    if (written-readTurns<256) {
        Turn& t=queue[written&255];
        t.slot=slot; t.generation=generation[slot];
        t.index=e->key+(e->shift ? 4 : 0); t.amount=e->turn;
        publishBarrier();
        ++written;
    }
    return 1;
}
static void updateStops() {
    unsigned slots=op1f_riding(&op1f_card_fantastico,0);
    unsigned end=written;
    publishBarrier();
    while (readTurns!=end) {
        const Turn& t=queue[readTurns&255];
        unsigned bit=1u<<t.slot;
        if ((slots&bit) && t.generation==generation[t.slot]) {
            int raw;
            if (op1f_param_get(&op1f_card_fantastico,0,t.slot,t.index,&raw)) break;
            int target=turnedWord(t.index,raw,t.amount);
            if (target!=raw && op1f_param_set(&op1f_card_fantastico,0,t.slot,t.index,target)) break;
        }
        publishBarrier();
        ++readTurns;
    }
}
