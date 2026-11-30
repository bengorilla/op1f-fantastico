"""Import the supplied panel artwork into native RGB565 plates and movable caps.

Optional artwork authoring step (Pillow). The normal build uses the checked-in plate.
"""
import argparse
import math
from pathlib import Path
import struct
import zlib
from PIL import Image, ImageDraw
from tables import LANDMARKS

ROOT=Path(__file__).resolve().parents[1]
CENTRES=(79,187,295,403)
COLOURS=('#62a7d5','#f2bd34','#ada59b','#ea6925')
S=4

def make(source):
    # Work above display resolution to retain the small type and curved edges.
    base=Image.open(source).convert('RGB').resize((480*S,224*S),Image.Resampling.LANCZOS)
    draw=ImageDraw.Draw(base)
    def box(coords,colour,radius=0):
        draw.rounded_rectangle(tuple(round(p*S) for p in coords),radius=radius*S,fill=colour)
    def ellipse(coords,colour):
        draw.ellipse(tuple(round(p*S) for p in coords),fill=colour)
    caps=[]
    for i,x in enumerate(CENTRES):
        # The labels, walnut cheeks, dial rims, tick ring and brushed nameplate
        # remain from the supplied design. Only the moving surfaces are rebuilt.
        strip=base.crop(((x-32)*S,39*S,(x-31)*S,114*S))
        base.paste(strip.resize((57*S,75*S)),((x-28)*S,39*S))
        positions=([p/100 for p, _, _ in LANDMARKS]
                   if i==0 else [k/8 for k in range(9)])
        for value in positions:
            y=104-59*value
            box((x-22,y-.2,x-7,y+.6),'#f5e7c8')
            box((x+7,y-.2,x+22,y+.6),'#f5e7c8')
        box((x-2.6,42,x+2.6,108),'#140f0e',2)
        # Clear the entire old indicator, including its bright tip at the rim.
        backdrop=base.crop(((x-32)*S,150*S,(x-31)*S,197*S))
        base.paste(backdrop.resize((54*S,47*S)),((x-27)*S,150*S))
        for j in range(11):
            angle=math.radians(135+27*j)
            dist=24 if j==5 else 23
            a,b=math.cos(angle),math.sin(angle)
            draw.line(((x+20*a)*S,(174+20*b)*S,(x+dist*a)*S,(174+dist*b)*S),
                      fill=COLOURS[i] if j==5 else '#f4e7ca',width=2*S if j==5 else S)
        ellipse((x-17,158,x+19,194),'#171312')
        ellipse((x-17,157,x+17,191),'#8c7a69')
        ellipse((x-16,158,x+16,190),'#463d37')
        ellipse((x-14.5,159.5,x+14.5,188.5),'#201b1a')
        ellipse((x-13.2,160.8,x+13.2,187.2),'#342d2b')
        cap=Image.new('RGB',(48*S,18*S),'#ff00ff')
        painter=ImageDraw.Draw(cap)
        def rounded(b,r,c):
            painter.rounded_rectangle(tuple(int(v*S) for v in b),r*S,fill=c)
        rounded((2,3,47,17),3,'#100d0c')
        rounded((0,0,44,14),3,COLOURS[i])
        ink=tuple(int(COLOURS[i][k:k+2],16) for k in (1,3,5))
        rounded((3,1,41,1.5),0,tuple(min(255,v+16) for v in ink))
        # A transparent key gives the sprite a clean silhouette on every track.
        small=cap.resize((48,18),Image.Resampling.NEAREST)
        caps.append(small)
    frames=[base.resize((480,224),Image.Resampling.LANCZOS),*caps]
    raw=bytearray()
    for im in frames:
        for r,g,b in im.getdata():
            raw.extend(struct.pack('<H',(r>>3)<<11|(g>>2)<<5|(b>>3)))
    (ROOT/'artwork/panel.rgb565.z').write_bytes(zlib.compress(raw,9))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('mockup')
    make(parser.parse_args().mockup)
