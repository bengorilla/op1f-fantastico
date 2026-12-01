#pragma once
struct PointerMask {
    unsigned short offset;
    unsigned char x, y, width, height;
};
#include "panel.inc"

static unsigned short panelWord(const unsigned char* data) {
    return data[0] | (data[1] << 8);
}

// Skip packets before the requested rectangle without expanding them.
static void decodePanelRow(int row, int left, int width, unsigned short* out) {
    const unsigned char* data = panelRows + panelRowOffsets[row];
    const int right = left + width;
    int pos = 0;
    while (pos < right) {
        const int header = *data++;
        const int end = pos + (header & 127) + 1;
        const int begin = pos < left ? left : pos;
        const int stop = end < right ? end : right;
        if (header & 128) {
            const unsigned short colour = panelWord(data);
            for (int x = begin; x < stop; ++x) *out++ = colour;
            data += 2;
        } else {
            for (int x = begin; x < stop; ++x) *out++ = panelWord(data + 2 * (x - pos));
            data += 2 * (end - pos);
        }
        pos = end;
    }
}

static void paintPanelRect(void* canvas, int x, int y, int width, int height,
                           int firstRow, int left, int key) {
    // Display-thread scratch. Batch narrow control rectangles into a single block.
    static unsigned short pixels[480];
    int row = 0;
    while (row < height) {
        const int start = row;
        int used = 0;
        do {
            decodePanelRow(firstRow + row, left, width, pixels + used);
            used += width;
            ++row;
        } while (row < height && used + width <= 480);
        op1f_paint_block(canvas, x, y + start, width, row - start, pixels, width, key);
    }
}

// The two buffers alternate. When OpenField holds a picture, restore only
// the area under each moved control from the immutable faceplate.
static void paintPanel(void* canvas,const int* values,bool held,unsigned picture) {
    static int previous[2][8];
    int* last=previous[picture&1];
    if (!held) paintPanelRect(canvas,0,0,480,224,0,0,-1);
    for (int i=0;i<8;++i) {
        const int col=i&3, x=79+108*col;
        if (held && last[i]==values[i]) continue;
        if (i<4) {
            int y=104-((values[i]*59+16383)>>15);
            if (held)
                paintPanelRect(canvas,x-22,37,48,78,37,x-22,-1);
            paintPanelRect(canvas,x-22,y-7,48,18,224+col*18,0,0xf81f);
        } else {
            if (held)
                paintPanelRect(canvas,x-15,159,31,32,159,x-15,-1);
            const PointerMask& mask = pointers[heardValue(i,values[i])];
            op1f_paint_mask(canvas,x-14+mask.x,160+mask.y,mask.width,mask.height,
                            pointerCoverage+mask.offset,mask.width,OP1F_COLOUR(255,236,203));
        }
        last[i]=values[i];
    }
}
