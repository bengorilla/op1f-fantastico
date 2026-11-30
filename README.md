# Fantastico

I love 1970s string machines!

The best were Italian: Elka, Siel, Jen, Farfisa, Crumar and more.

These machines are now old, hard to maintain, and huge.

The OP-1 is small, modern, and lovely!

Fantastico is a 1970s Italian string machine for the OP-1 Field running OpenField.

Hold a chord and turn the blue **WHAT** fader. Violin gives way to viola and cello, a choir opens up in the middle, then brass and organ join the upper blends (there is no room for single instrument faders on the OP-1). The orange fader spreads the chord into a stereo ensemble. Hold Shift and turn orange to bring a slow phaser sweep over it.  There is six-note polyphony, and stereo output.

I made this for me, I’m sharing in case you like string machines too.

Huge thanks to the Open Field community!

![Fantastico’s native panel showing the String Duet settings, four coloured faders and four phaser dials](dist/v6/Fantastico.png)

*String Duet, the starting sound. Both screenshots on this page come from the plugin’s own display code rendered on the host at the Field’s native 480 × 224 resolution.*

**[Get Fantastico v6](dist/v6/fantastico.pack)** · **[Hear the stereo audition](dist/v6/Fantastico%20WHAT.wav)**

The 30-second stereo audition opens on a held D minor seventh as WHAT moves from violin through choir and organ to the full blend and back. Two chords on String Duet bring it home. The recording is at the instrument’s own level.

## Install

Install the pack and its six sounds with the [OpenField installer](https://lap0573.github.io/open-field/).

## Play the panel

| Encoder | Turn | Hold Shift and turn |
|---|---|---|
| Blue | **WHAT** blends neighbouring registrations. Stop anywhere, even between marks. | **Rate** sets the speed of the phaser sweep. |
| Gold | **Attack** sets how gradually each note swells in. | **Depth** sets how far the phaser sweeps. |
| Gray | **Release** sets how long each note rings after key-up. | **Feedback** emphasizes the moving phaser notches. |
| Orange | **Ensemble** moves from dry through stereo shimmer to a pronounced wobble near the top. | **Mix** brings in the phaser. At minimum the phaser is bypassed. |

To hear the ranks dry, set both orange controls to minimum and choose a preset with its T3 effect off. For phaser alone, leave ensemble at minimum and raise **Shift + orange**. Saving a synth snapshot keeps all eight controls, including intermediate WHAT positions.

## The sounds in the pack

| Sound | What to listen for |
|---|---|
| **string duet** | Violin and viola share the attack. Hold a chord for the factory ensemble shimmer. |
| **brass telegram** | A quick brass attack, short release and a little **Delay**. Play a short chord and leave a gap for the echo. |
| **amber room** | Woody cello with a small amount of **Mother** reverb. Play low, with space between phrases. |
| **gallery violins** | A brighter violin blend with a longer swell, wide ensemble and a light **Mother** tail. Try two high notes a fifth apart. |
| **breathing reeds** | A **sine Value LFO → WHAT** moves the registration around viola. Hold a chord and listen to the reeds brighten and soften. |
| **vesper tide** | A slower, wider **sine Value LFO → WHAT** moves through the choir–organ blend under a little phaser. Try a sustained minor seventh chord. |

Delay and Mother are the Field’s own **T3** effects. Use T3 to compare the wet and dry sound. On the two moving patches, **T4** opens the Field’s Value LFO. Gold changes the amount of movement and blue changes its speed. On **T1**, WHAT shows the registration as it moves.

![Fantastico’s native panel at the saved Vesper Tide settings, with WHAT in the choir–organ blend and the phaser mix raised](dist/v6/Vesper-tide.png)

*Vesper Tide at its saved centre position. The four lower dials stay visible when Shift is released.*

## Find a registration by ear

Percentages run from the bottom to the top of WHAT.

| WHAT | Voices |
|---:|---|
| 0% | Violin |
| 6% | Violin + viola |
| 12% | Viola |
| 18% | Viola + cello |
| 24% | Cello |
| 30% | Cello + choir |
| 36–42% | Choir alone across the plateau |
| 48% | Choir + organ |
| 54% | Organ |
| 60% | Organ + brass |
| 66% | Brass |
| 72% | Brass + cello |
| 78% | Brass + cello + organ |
| 84% | Cello + organ |
| 93% | Cello + organ + choir |
| 100% | Cello + organ + choir + brass |

## Build and checks

Use Python 3 and OpenField commit `73292b5335a29164a89e3222ab9acaeb2c3590fe`. Set up the Blackfin toolchain in that checkout using the [OpenField build instructions](https://github.com/LaP0573/open-field/blob/73292b5335a29164a89e3222ab9acaeb2c3590fe/docs/build.md). From Fantastico’s source directory, with the SDK in a sibling folder named `open-field`, run

```sh
export OPENFIELD_SDK="../open-field"
python3 build.py --sdk "$OPENFIELD_SDK" --out dist/v6
python3 tools/verify_audio.py
python3 tools/verify_revision.py
```

The audio and panel checks use clang++ on macOS. The desktop renderer exercises Fantastico’s oscillators, envelopes, ensemble and phaser. The v6 hardware check also passed on an OP-1 Field. [Validation results](VALIDATION.md)

## Credits and licence

bengorilla designed the sound, directed the instrument and tested it on the OP-1 Field. OpenAI Codex wrote the plugin and its host tests, built the pack, and prepared the presets and documentation. The installer illustration was created with OpenAI image generation under bengorilla’s direction.

Fantastico’s code, presets, documentation, artwork and audio are released under the MIT licence. The OpenField code used in the project retains its upstream MIT notice. [Fantastico MIT licence](LICENSE) · [OpenField MIT notice](OpenField-LICENSE.txt)
