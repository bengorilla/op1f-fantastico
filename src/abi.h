#pragma once
#ifdef PLEAT_DESKTOP
// Same callback fields as the 32-bit SDK. The native test harness has 64-bit pointers.
#define OP1F_NAMED(name)
enum { OP1F_VOICE_BEGINS=1, OP1F_VOICE_ENDS=2, OP1F_VOICE_FRESH=4, OP1F_AT_INSTRUMENT=1 };
struct Op1fVoiceBlock {
    unsigned bytes,slot,voice,frames,rate;
    int* out;
    const int* values;
    unsigned step;
    int velocity;
    unsigned events,period,playing;
    void* state;
};
struct Op1fBlock {
    unsigned bytes,point,host,frames;
    int *left,*right;
    unsigned period,playing,block;
};
#else
#include "build_r6e_card.h"
#endif

extern "C" void fantastico_render(const Op1fVoiceBlock*) OP1F_NAMED("fantastico_render");
extern "C" void pleat_stage(const Op1fBlock*) OP1F_NAMED("pleat_stage");
