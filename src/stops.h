#pragma once
// stopAnchors comes from the same registration map in the DSP and card builds.
static const int stopCount=sizeof(stopAnchors)/sizeof(stopAnchors[0]);
static inline int anchor(int s) { return stopAnchors[s]; }
static inline int pairAt(int p) {
    int lo=0, hi=stopCount-1;
    while (hi-lo>1) {
        int mid=(lo+hi)>>1;
        if (p<anchor(mid)) hi=mid; else lo=mid;
    }
    return lo;
}
