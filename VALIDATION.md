# Fantastico validation

## v7 compact pack

Lossless faceplate and fader compression plus cropped dial masks reduce the pack to 331,312 bytes. SHA-256 is `de7d5c37aba2f943ae6a9349f8de9f55661138c283cac55235241cd39569afcf`. On the host, 2,020 rendered frames matched v6 pixel for pixel and the 30-second audition matched sample for sample. bengorilla checked the compact panel on an OP-1 Field. The release build differs from that hardware candidate only in the two version fields and the checksum. Both SDK loader-room checks passed.

## v6 reference checks

## WHAT voice map

The host rendered all 768 WHAT positions on middle C and every landmark and midpoint one octave above and below. Measured voice gains tracked the diagram within 0.012 of each solo reference. The largest fitted contribution from an excluded voice was 0.000656. The gain targets read from the artwork were 1.00 for each solo, 0.61 per voice at two-voice landmarks, 0.46 at three-voice landmarks and 0.38 at maximum.

All six solo voices matched the reference PCM16 renders sample for sample on the same dry phrase and on a chord with both effects. Both ends of the 36–42% plateau matched the solo choir reference. The held-note test swept the entire range in both directions and checked phase, envelope and the first sample after each change. The largest adjacent-position RMS change on a held Dm7 was 0.044 dB. [Voice gains, audition timestamps and stress peaks](dist/v6/verification.json)

## Controls and recall

The real card input reached all 17 landmarks in both directions. Full travel took 98 ascending or 95 descending whole host events for WHAT and 26 or 25 respectively for each other parameter. The panel test checked fractional reversals, Shift independence, the native redraw and retention of all 32,768 possible raw knob words. An intermediate snapshot reproduced its audio on recall.

## Audio and build

The arm64 macOS harness ran the real voice and effects callbacks with a modeled six-voice mixer. It checked all MIDI pitches, octave alignment, repeated notes, release tails and phaser feedback across its full range. Across 768 positions with six voices, dry and combined-effects stress runs recorded zero mixer/output hard clips and zero phaser guard hits. Highest final peak including aligned unisons was −0.1987 dBFS. [Audio checks](dist/v6/audio-checks.json)

The Blackfin pack passed SDK validation, CRC checks, import resolution and relocation tests in both loader rooms for the pinned OpenField revision. The pack is 531,924 bytes. SHA-256 is `afd579179a76f535b431e86cc9cb2398c176c44eec0804dc9780cc5da7447cb1`. The host sanitizer and bounds checks passed. The OpenField developer-mode validator passed 21/21. bengorilla confirmed the v6 playback check on an OP-1 Field. Device CPU headroom was not measured.

## Starter presets

The pack carries String Duet and five additional native dsynth snapshots bound to Fantastico. The card builder checked all six embedded sound entries. Delay and Mother run in the Field’s T3 module. The two moving patches use the Field’s T4 Value LFO. Host verification covers the embedded settings and Fantastico’s response to WHAT movement. bengorilla reported that the requested hardware check passed, covering preset discovery, Delay and Mother, and both sine Value LFO patches routed to WHAT.
