#pragma once
#include "stops.h"

// The SDK can expose the saved dsynth word directly. Convert only at the DSP
// boundary, using the previous card's exact SDK fixed-point conversion.
static inline int heardValue(unsigned index,int word) {
    return (word*(index ? 201 : 1535))>>16;
}
static inline int stopWord(int pos) {
    // First native word which decodes to this position. Use true physical ends.
    return pos==767 ? 32767 : 42*pos+((45513*pos+65535)>>16);
}
