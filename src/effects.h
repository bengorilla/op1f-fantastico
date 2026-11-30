#pragma once

static inline int limit(int x, int lo, int hi) {
    return x < lo ? lo : x > hi ? hi : x;
}
static inline int sineLfo(unsigned phase) {
    // OpenField fold's parabolic sine, at control rate.
    int x = (int)phase >> 16;
    int magnitude = x < 0 ? -x : x;
    return (x * (32768 - magnitude)) >> 13;
}
static inline int q14(int value, int gain) {
    // Split at eight bits so filter states can safely exceed PCM full scale.
    return (((value >> 8)*gain + (((value & 255)*gain) >> 8)) + 32) >> 6;
}

struct Ensemble {
    int line[2048];
    unsigned head, slow, fast, valid;
    int delay[3], slope[3], wet, direct;

    static int coordinate(unsigned tap, unsigned slow, unsigned fast, int amount) {
        static const int centre[3] = {489,661,817};
        int excess = limit(amount-78,0,22);
        int depth = 2800 + amount*53 + excess*excess*62;
        int ripple = 320 + amount*9 + excess*excess*2;
        unsigned phase = tap*0x55555555u;
        return centre[tap]*256 + ((sineLfo(slow+phase)*depth) >> 15)
            + ((sineLfo(fast-phase+0x11000000u)*ripple) >> 15);
    }
    void prepare(int amount) {
        const unsigned ds=28300u*64, df=479600u*64;
        for (unsigned j=0;j<3;++j) {
            int from=valid ? delay[j] >> 6 : coordinate(j,slow,fast,amount);
            int to=coordinate(j,slow+ds,fast+df,amount);
            delay[j]=from*64;
            slope[j]=to-from;
        }
        slow+=ds;
        fast+=df;
        int excess=limit(amount-78,0,22);
        wet=amount*3-((amount*amount)>>7);
        direct=256-amount-((excess*excess)>>2);
    }
    int tap(unsigned j) {
        unsigned d=(unsigned)delay[j] >> 6;
        delay[j]+=slope[j];
        unsigned offset=d>>8;
        if (valid <= offset+1) return 0;
        int a=line[(head-offset)&2047], b=line[(head-offset-1)&2047];
        return a+(((b-a)*(int)(d&255))>>8);
    }
    void process(int& left, int& right) {
        line[head]=(left+right)>>1;
        if (wet) {
            int a=tap(0), b=tap(1), c=tap(2);
            int wl=(a*6+b*3+c)>>3, wr=(c*6+b*3+a)>>3;
            left=(left*direct+wl*wet)>>8;
            right=(right*direct+wr*wet)>>8;
        } else {
            for (int j=0;j<3;++j) delay[j]+=slope[j];
        }
        head=(head+1)&2047;
        if (valid<2048) ++valid;
    }
};

struct Vowel {
    int low[3], band[3];
    int process(int input) {
        int out=q14(input,1556);
        for (int j=0;j<3;++j) {
            low[j]+=q14(band[j],formants[j][0]);
            int high=input-low[j]-q14(band[j],formants[j][1]);
            band[j]+=q14(high,formants[j][0]);
            out+=q14(band[j],formants[j][2]);
        }
        return out;
    }
};

struct Phaser {
    int memory[2][4], feedbackSample[2];
    unsigned phase;
    int coefficient, slope, feedback, mix;

    static int tuning(unsigned phase,int depth) {
        // Four equal first-order sections give two moving cancellation notches.
        // The quadratic curve spaces the lower part of the sweep more evenly.
        int x=(sineLfo(phase)*depth)>>8;
        int t=16128+x;
        int hz=125+((t*t)>>18);
        // Bilinear all-pass coefficient, Padé approximation for tan(pi*f/Fs).
        // Over 125..3150 Hz this polynomial is within .005 of the exact value.
        int angle=(hz*19123)>>14; // radians in Q14
        int square=(angle*angle)>>14;
        int cube=(square*angle)>>14;
        return -16384+2*angle-2*square+cube+(cube>>2);
    }
    void prepare(int rate,int depth,int resonance,int amount) {
        unsigned next=phase+phaserStep[rate]*64;
        int a=mix ? coefficient>>6 : tuning(phase,depth);
        int b=tuning(next,depth);
        coefficient=a*64;
        slope=b-a;
        phase=next;
        feedback=resonance*105; // Maximum loop gain 0.641.
        mix=amount*82;         // 50% wet at full travel places deep notches.
    }
    int channel(int channel,int dry,int coeff) {
        int x=limit(dry+q14(feedbackSample[channel],feedback),-90000,90000);
        for (int j=0;j<4;++j) {
            int y=limit(memory[channel][j]+q14(x,coeff),-120000,120000);
            memory[channel][j]=x-q14(y,coeff);
            x=y;
        }
        feedbackSample[channel]=x;
        return dry+q14(x-dry,mix);
    }
    void process(int& left,int& right) {
        int c=coefficient>>6;
        coefficient+=slope;
        left=channel(0,left,c);
        right=channel(1,right,c);
    }
};
