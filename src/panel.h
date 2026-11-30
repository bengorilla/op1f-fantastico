#pragma once
#include "panel.inc"

// The two buffers alternate. When OpenField holds a picture, restore only
// the area under each moved control from the immutable faceplate.
static void paintPanel(void* canvas,const int* values,bool held,unsigned picture) {
    static int previous[2][8];
    int* last=previous[picture&1];
    if (!held) op1f_paint_block(canvas,0,0,480,224,panelPixels,480,-1);
    for (int i=0;i<8;++i) {
        const int col=i&3, x=79+108*col;
        if (held && last[i]==values[i]) continue;
        if (i<4) {
            int y=104-((values[i]*59+16383)>>15);
            if (held)
                op1f_paint_block(canvas,x-22,37,48,78,panelPixels+37*480+x-22,480,-1);
            op1f_paint_block(canvas,x-22,y-7,48,18,panelPixels+480*224+col*48*18,48,0xf81f);
        } else {
            if (held)
                op1f_paint_block(canvas,x-15,159,31,32,panelPixels+159*480+x-15,480,-1);
            int v=heardValue(i,values[i]);
            op1f_paint_mask(canvas,x-14,160,29,29,pointers[v],29,OP1F_COLOUR(255,236,203));
        }
        last[i]=values[i];
    }
}
