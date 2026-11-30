#pragma once
#include <cassert>
#include <cstring>
#define OP1F_NAMED(name)
#define OP1F_COLOUR(r,g,b) (((r&248)<<8)|((g&252)<<3)|(b>>3))
enum { OP1F_KEEP_SYNTH=1, OP1F_KEPT_SAVED=3, OP1F_TURN=4, OP1F_SHOWN_UP=1 };
struct Op1fInput { unsigned bytes,what,key; int turn; unsigned mode,screen,shift,mine; };
struct Op1fCard {};
extern "C" const Op1fCard op1f_card_fantastico={};
struct Op1fFrame { unsigned bytes,shift; void* canvas; const Op1fCard* page; unsigned held,picture; };
static unsigned op1f_frame_held(const Op1fFrame* f){return f->held;}
static unsigned op1f_frame_picture(const Op1fFrame* f){return f->picture;}
static int words[8][8];
static unsigned riding=1;
static int op1f_param_get(const Op1fCard*,unsigned,unsigned slot,unsigned i,int* out) {
    *out=words[slot][i]; return 0;
}
static int op1f_param_set(const Op1fCard*,unsigned,unsigned slot,unsigned i,int value) {
    assert(value>=0 && value<=32767);
    words[slot][i]=value; return 0;
}
#define op1f_param_heard op1f_param_get
static unsigned op1f_riding(const Op1fCard*,unsigned){return riding;}
static unsigned op1f_stage(const Op1fCard*,unsigned){return 1;}
static int op1f_page_stand_in(const Op1fCard*,unsigned,void*){return 1;}
static int op1f_page_hold(const Op1fCard*,unsigned){return 1;}
extern "C" void op1f_paint_block(void*,int,int,int,int,const unsigned short*,int,int);
extern "C" void op1f_paint_mask(void*,int,int,int,int,const unsigned char*,int,unsigned);
