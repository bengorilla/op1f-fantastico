#include "build_r6e_card.h"

extern "C" const Op1fCard op1f_card_fantastico OP1F_NAMED("op1f_card_fantastico");
extern "C" void pleat_shown(unsigned,unsigned) OP1F_NAMED("pleat_shown");
extern "C" void pleat_frame(const Op1fFrame*) OP1F_NAMED("pleat_frame");
extern "C" void pleat_stage_available(unsigned) OP1F_NAMED("pleat_stage_available");
static volatile unsigned place, flags;
#include "stop_control.h"
#include "panel.h"

void pleat_shown(unsigned where,unsigned how) { place=where; flags=how; }

void pleat_frame(const Op1fFrame* f) {
    static unsigned ready;
    if (f->bytes<40) return;
    updateStops();
    pleat_stage_available(op1f_stage(&op1f_card_fantastico,1));
    if (!ready) ready=op1f_page_stand_in(&op1f_card_fantastico,0,0);
    if (!f->canvas || f->page!=&op1f_card_fantastico || !(flags & OP1F_SHOWN_UP)) return;
    int values[8];
    for (int i=0;i<8;++i) {
        int v=0;
        op1f_param_heard(&op1f_card_fantastico,0,place,i,&v);
        values[i]=v<0 ? 0 : v>32767 ? 32767 : v;
    }
    paintPanel(f->canvas,values,op1f_frame_held(f)!=0,op1f_frame_picture(f));
    op1f_page_hold(&op1f_card_fantastico,0);
}
