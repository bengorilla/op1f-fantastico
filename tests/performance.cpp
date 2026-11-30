// Runs in the same translation unit as the desktop entry-point harness.
extern "C" void host_stress(double* results) {
    int p[8]={767,0,100,85,32,100,100,100};
    int stereo[128];
    auto exercise=[&](const int* chord,int blocks,bool automate) {
        for (int i=0;i<6;++i) host_key(i,chord[i],127);
        for (int b=0;b<blocks;++b) {
            if (automate && b%57==0) {
                // Move through the final four-family blend, including three
                // table reads per voice, the formants and both stereo effects.
                p[0]=767 - ((b/57)%2 ? 0 : 26);
                p[3]=68+(b/57)%33;
                p[4]=(b/57)%101;
                p[5]=(b/57)%101;
                p[6]=100;
                p[7]=100;
                host_params(p);
            }
            if (b%300==120) for (int i=0;i<6;++i) host_off(i);
            if (b%300==270) for (int i=0;i<6;++i) host_key(i,chord[i],127);
            host_audio(stereo,1);
        }
    };
    host_reset(); host_params(p);
    const int middle[6]={48,55,60,64,67,71};
    const int low[6]={12,19,24,28,31,36}, high[6]={84,91,96,100,103,108};
    exercise(middle,6000,false);
    results[0]=host_time()/6000.;
    exercise(middle,6000,true);
    results[1]=(host_time()-results[0]*6000)/6000.;
    exercise(low,1200,true);
    exercise(high,1200,true);
    for (int i=0;i<6;++i) host_off(i);
    for (int b=0;b<4500;++b) host_audio(stereo,1);
    int residue=0;
    for (int s:stereo) residue=std::max(residue,std::abs(s>>16));
    results[2]=host_clips();
    results[3]=residue;
    results[4]=host_voices();
    assert(residue==0 && host_voices()==6);
    host_reset();
}

extern "C" void host_ranges() {
    // Go from the minimum to maximum MIDI note across every bank. The
    // half-octave fold in the high choir must still yield nonzero pitched audio.
    int p[8]={0,0,0,0,0,0,0,0}, stereo[128];
    for (int stop=0;stop<stopCount;++stop) {
        host_reset(); p[0]=anchor(stop); host_params(p);
        for (int n=0;n<128;++n) {
            host_key(0,n,100);
            int peak=0;
            for (int b=0;b<24;++b) {
                host_audio(stereo,1);
                for (int s:stereo) peak=std::max(peak,std::abs(s>>16));
            }
            assert(peak>32);
        }
    }
    // Deliberately align six full-velocity dividers, beyond a normal poly chord.
    for (int stop=0;stop<stopCount;++stop) {
        for (int mode=0;mode<3;++mode) {
            host_reset(); p[0]=anchor(stop); p[3]=mode==2 ? 100 : 54*mode;
            p[6]=100; p[7]=mode==2 ? 100 : 0; host_params(p);
            for (int i=0;i<6;++i) host_key(i,60,127);
            for (int i=0;i<430;++i) host_audio(stereo,1);
            assert(host_clips()==0);
        }
    }
    // At the shift extremes, an impulse decays at all 101 feedback settings.
    for (int fb=0;fb<=100;++fb) {
        Phaser ap{};
        int left=12000,right=-9000;
        for (int b=0;b<220;++b) {
            ap.prepare(b%101,(fb+b)%101,fb,100);
            for (int i=0;i<64;++i) {
                ap.process(left,right);
                if (b>212) assert(std::abs(left)<25 && std::abs(right)<25);
                left=right=0;
            }
        }
    }
    host_reset();
}
