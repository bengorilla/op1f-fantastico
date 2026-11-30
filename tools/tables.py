"""Bake drawbar recipes and broad body EQ into periodic, band-limited ranks."""
import cmath
from math import cos, exp, log2, pi, sin, sqrt
from pathlib import Path

SIZE = 256
RATE = 88200
# Heights in the supplied WHAT diagram are relative to each voice's solo.
# Each landmark shares one height across its active voices.
LANDMARKS = [
    (0,   1.00, ("Violin",)),
    (6,    .61, ("Violin", "Viola")),
    (12,  1.00, ("Viola",)),
    (18,   .61, ("Viola", "Cello")),
    (24,  1.00, ("Cello",)),
    (30,   .61, ("Cello", "Choir")),
    (36,  1.00, ("Choir",)),
    (42,  1.00, ("Choir",)),
    (48,   .61, ("Choir", "Organ")),
    (54,  1.00, ("Organ",)),
    (60,   .61, ("Organ", "Brass")),
    (66,  1.00, ("Brass",)),
    (72,   .61, ("Brass", "Cello")),
    (78,   .46, ("Brass", "Cello", "Organ")),
    (84,   .61, ("Cello", "Organ")),
    (93,   .46, ("Cello", "Organ", "Choir")),
    (100,  .38, ("Cello", "Organ", "Choir", "Brass")),
]
FAMILIES = ("Cello","Viola","Violin","Organ","Brass","Choir")
NAMES = [" + ".join(layers) for _, _, layers in LANDMARKS]
ANCHORS = [round(percent*767/100) for percent, _, _ in LANDMARKS]
RECIPES = [tuple(height if f in layers else 0 for f in FAMILIES)
           for _, height, layers in LANDMARKS]
FORMANTS = [(650,.46,.64),(1090,.34,.80),(2470,.38,.47)]
TAU = 2*pi

def bell(hz, centre, octaves):
    return exp(-.5*(log2(hz/centre)/octaves)**2)

def harmonic(family, h, hz):
    def rank(m, shape, phase):
        return shape(h//m)*cmath.exp(1j*(h//m)*phase) if h % m == 0 else 0
    if family == 0:
        def wood(n):
            return (1 if n%2 else .54)*n**-1.16
        return (rank(1,wood,-.12)+.63*rank(2,wood,.36)) * (.61+1.3*bell(hz,385,.72))
    if family == 1:
        def reed(n):
            return (1 if n%2 else .48)*n**-.95*(1+.42*exp(-((n-3)/1.8)**2))
        return (rank(2,reed,0)+.28*rank(4,reed,0))*(.9+.2*bell(hz,1250,.85))
    if family == 2:
        def edge(n):
            return n**-.89*(.74 if n%3==0 else 1)
        return (rank(2,edge,.53)+.87*rank(4,edge,-.28))*(.69+.83*bell(hz,2850,1.05))
    if family == 3:
        pipes = {1:.47,2:1,4:.82,6:.115,8:.29,12:.045}
        return pipes.get(h,0)*cmath.exp(1j*h*.21)
    def horn(n):
        return n**-.76*(1+.34*exp(-((n-2)/1.1)**2))/(1+(n/6.4)**2)
    return (rank(2,horn,-.32)+.13*rank(1,horn,.24))*(.78+.52*bell(hz,860,.93))

def write_array(f, ctype, name, data):
    def row(x):
        return '{' + ','.join(map(row, x)) + '}' if isinstance(x, (list,tuple)) else str(x)
    dims, item = '', data
    while isinstance(item,(list,tuple)):
        dims += f'[{len(item)}]'
        item = item[0]
    f.write(f'static const {ctype} {name}{dims} = {{\n')
    for item in data:
        f.write(row(item) + ',\n')
    f.write('};\n')

def vowel_response(hz):
    z = cmath.exp(1j*TAU*hz/44100)
    response = .095
    for centre, damping, weight in FORMANTS:
        f = 2*sin(pi*centre/44100)
        response += weight*z*f*(z-1)/((z-1)**2 + f*(f+damping)*(z-1) + f*f)
    return response

def generate(path):
    harmonics = range(1,SIZE//2)
    kernel = [[cmath.exp(1j*TAU*k*h/SIZE) for k in range(SIZE)] for h in harmonics]
    steps = [round(440*2**((n-69)/12)*2**32/RATE) for n in range(128)]
    sub = [round(s/2) for s in steps[:12]]
    def rms(amps):
        return sqrt(.5*sum(abs(a)**2 for a in amps)) or 1
    def period(amps):
        pts = [round(sum((a*row[k]).imag for a,row in zip(amps,kernel))) for k in range(SIZE)]
        assert max(map(abs,pts)) < 32768
        return pts + pts[:1]
    waves, excitation, choir_gains = [], [], []
    for group in range(22):
        centre = 440*2**((group*6+2.5-69)/12)/2
        top = centre*2**(3/12)
        def taper(h):
            return max(0,min(1,(18700-h*top)/3700))
        families = []
        for family in range(5):
            amps = [harmonic(family,h,h*centre)*taper(h) for h in harmonics]
            scale = 2300/rms(amps)
            families.append([a*scale for a in amps])
        # Maintain a vowel body under the highest notes.
        drop = max(0,(group-14)//2)
        lower = centre / 2**drop
        base_weight = .35
        def glottal(h):
            return h**-.62*cmath.exp(-1j*(.16*h+.29*sin(.7*h)))
        def vocal_ranks(h):
            return base_weight*glottal(h) + ((1-base_weight)*glottal(h//2) if h%2==0 else 0)
        ratio = 2**drop
        # Keep the played pitch above C7 while a quieter divided rank keeps
        # harmonics near the fixed formants. Both use the same excitation bus.
        amps = [(vocal_ranks(h) if not drop else .26*vocal_ranks(h) +
                 (.88*vocal_ranks(h//ratio) if h%ratio==0 else 0))
                *max(0,min(1,(18000-h*lower)/3200)) for h in harmonics]
        heard = [a*vowel_response(h*lower) for h,a in zip(harmonics,amps)]
        level = min(2300/rms(heard), 3350/rms(amps))
        excitation.append(period([a*level for a in amps]))
        dry_tables, gains = [], []
        choir_trim = min(1.6, 2300/rms([a*level for a in heard]))
        for recipe in RECIPES:
            dry = [sum(recipe[i]*families[i][k] for i in range(5)) for k in range(len(amps))]
            dry_tables.append(period(dry))
            # Apply the original solo-choir trim before its registration gain.
            # Other solo tables already have the reference 2300 RMS.
            gains.append(round(recipe[5]*round(choir_trim*16384)))
        waves.append(dry_tables)
        choir_gains.append(gains)
    with Path(path).open('w') as f:
        write_array(f,'unsigned short','stopAnchors',ANCHORS)
        weights=[]
        for left,right in zip(ANCHORS,ANCHORS[1:]):
            weights.extend(round(16384*(p-left)/(right-left)) for p in range(left,right))
        write_array(f,'unsigned short','stopWeight',weights+[16384])
        write_array(f,'short','wave',waves)
        write_array(f,'short','exciter',excitation)
        write_array(f,'short','choirGain',choir_gains)
        write_array(f,'unsigned','pitch',steps)
        write_array(f,'unsigned','subStep',[sub[n%12] << (n//12) for n in range(128)])
        write_array(f,'unsigned','seed',[((0x927ac349*(1+n%12)) << (n//12)) & 0xffffffff for n in range(128)])
        write_array(f,'unsigned char','bandOf',[n//6 for n in range(128)])
        write_array(f,'unsigned char','choirDrop',[max(0,(n//6-14)//2) for n in range(128)])
        write_array(f,'unsigned','attackBlocks',[round(2**24*128/(RATE*(.006+2.1*(i/100)**2.5))) for i in range(101)])
        write_array(f,'unsigned','releaseCoeff',[round(2**20*(1-exp(-6.9078*128/(RATE*(.045+4.2*(i/100)**2.1))))) for i in range(101)])
        write_array(f,'unsigned','phaserStep',[round(2**32/44100/(32/2**(5*i/100))) for i in range(101)])
        # Only peaks over -2.5 dBFS enter this knee. Index in units of 1/128 FS.
        write_array(f,'unsigned short','peakCurve',[round(24576+8000*(1-exp(-i*256/8000))) for i in range(513)])
        write_array(f,'int','formants',[[round(16384*2*sin(pi*hz/44100)),round(16384*d),round(16384*w)] for hz,d,w in FORMANTS])
