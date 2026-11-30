// Real input, T1 and snapshot callbacks; paint with the pinned SDK's RGB565 rasterizer.
#include "../src/page.cpp"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
extern "C" void pleat_stage_available(unsigned) {}
static unsigned short screen[480*256], expected[480*256];
extern "C" unsigned op1f_cards_calling(){return 1;}
extern "C" void* op1f_cards_canvas(){return screen;}
static Op1fFrame frame={48,0,nullptr,&op1f_card_fantastico,0,0};
static void tick(unsigned i,int amount,bool commit=true) {
    Op1fInput e={40,OP1F_TURN,i%4,amount,0,77,i/4,1};
    assert(pleat_input(&e));
    if (commit) pleat_frame(&frame);
}
static void writePanel(const char* path) {
    FILE* ppm=std::fopen(path,"wb"); assert(ppm);
    std::fprintf(ppm,"P6\n480 224\n255\n");
    for (int y=0;y<224;++y) for(int x=0;x<480;++x) {
        unsigned p=screen[(479-x)*256+y];
        std::fputc((p>>11)*255/31,ppm); std::fputc(((p>>5)&63)*255/63,ppm); std::fputc((p&31)*255/31,ppm);
    }
    std::fclose(ppm);
}
int main(int argc,char** argv) {
    assert(argc==12);
    FILE* trace=std::fopen(argv[2],"w"); assert(trace);
    pleat_shown(0,1);
    for (int raw=0;raw<=32767;++raw) {
        std::fill(words[0],words[0]+8,raw); pleat_changed(1,0,1); pleat_frame(&frame);
        for (int v:words[0]) assert(v==raw);
    }
    for (int i=0;i<8;++i) {
        for (int sign:{1,-1}) {
            std::fill(words[0],words[0]+8,10500);
            int& word=words[0][i]; word=sign>0 ? 0 : 32767;
            int goal=32767-word, steps=0, seen=sign>0 ? 1 : 1<<(stopCount-1);
            while (word!=goal) {
                int prev=word; tick(i,sign*1024); ++steps;
                assert(sign*(word-prev)>0 && steps<=100);
                if (!i) std::fprintf(trace,"%d %d\n",sign,word);
                if (!i) for (int s=0;s<stopCount;++s)
                    if (heardValue(0,word)==anchor(s)) seen|=1<<s;
            }
            int expected=i ? (sign>0 ? 26 : 25) : (sign>0 ? 98 : 95);
            assert(steps==expected);
            if (!i) assert(seen==(1<<stopCount)-1);
            std::printf("%d %s %d\n",i,sign>0?"up":"down",steps);
            // Move into a hard endpoint and reverse before the next frame.
            tick(i,sign*1024,false); tick(i,-sign*128,false); pleat_frame(&frame);
            assert(word!=goal);
            for (int j=0;j<8;++j) if (j!=i) assert(words[0][j]==10500);
        }
    }
    std::fclose(trace);
    // The engine owns only its turns. A queued edit to a replaced sound expires.
    Op1fInput foreign={40,4,0,1024,0,0,0,0};
    assert(!pleat_input(&foreign)); foreign.mine=1; foreign.what=1; assert(!pleat_input(&foreign));
    tick(0,1024,false); words[0][0]=12345; pleat_changed(1,0,1);
    pleat_frame(&frame); assert(words[0][0]==12345);
    const int factory[]={stopWord(anchor(1)),6553,12779,17694,10485,19005,8519,0};
    std::copy(factory,factory+8,words[0]); frame.canvas=screen; pleat_frame(&frame);
    writePanel(argv[1]);
    for (unsigned i=0;i<8;++i) words[0][i]=std::atoi(argv[4+i]);
    pleat_frame(&frame);
    writePanel(argv[3]);
    // Every held redraw equals a full redraw, including both endpoints and Shift up.
    for (int i=0;i<8;++i) for (int raw:{0,16500,32767}) {
        words[0][i]=raw; frame.held=1; frame.shift=i&1; pleat_frame(&frame);
        std::copy(screen,screen+480*256,expected);
        frame.held=0; pleat_frame(&frame); assert(!std::memcmp(screen,expected,sizeof(screen)));
    }
    frame.shift^=1; pleat_frame(&frame); assert(!std::memcmp(screen,expected,sizeof(screen)));
}
