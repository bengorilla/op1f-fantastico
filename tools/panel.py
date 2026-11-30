"""Convert the portable RGB565 artwork to a Blackfin read-only data section."""
import math
from pathlib import Path
import struct
import zlib

def generate_panel(path):
    plate=Path(__file__).resolve().parents[1]/'artwork/panel.rgb565.z'
    raw=zlib.decompress(plate.read_bytes())
    words=[v for v, in struct.iter_unpack('<H',raw)]
    assert len(words)==480*224+4*48*18
    with path.open('w') as f:
        f.write('static const unsigned short panelPixels[]={\n')
        for i in range(0,len(words),24):
            f.write(','.join(map(str,words[i:i+24]))+',\n')
        f.write('};\nstatic const unsigned char pointers[101][841]={\n')
        for i in range(101):
            angle=math.radians(135+2.7*i)
            dx,dy=12*math.cos(angle),12*math.sin(angle)
            mask=[]
            for y in range(-14,15):
                for x in range(-14,15):
                    t=max(0,min(1,(x*dx+y*dy)/144))
                    edge=2.0-math.hypot(x-t*dx,y-t*dy)
                    hub=2.35-math.hypot(x,y)
                    mask.append(round(255*max(0,min(1,max(edge,hub)))))
            f.write('{'+','.join(map(str,mask))+'},\n')
        f.write('};\n')

def generate_travel(path,anchors):
    words=[(p*65536+1534)//1535 for p in anchors[:-1]]+[32767]
    with path.open('w') as f:
        f.write('static const unsigned short stopAnchors[]={%s};\n'%','.join(map(str,anchors)))
        for name,total in [('travelUp',98),('travelDown',95)]:
            # Round cumulative distances, so every anchor is reached on a
            # whole detent without changing the established end-to-end travel.
            detents=[round(pos*total/767) for pos in anchors]
            grid=[]
            for i,(left,right) in enumerate(zip(words,words[1:])):
                count=detents[i+1]-detents[i]
                grid.extend(left+round((right-left)*j/count) for j in range(count))
            grid.append(32767)
            f.write('static const unsigned short %s[]={%s};\n'%(name,','.join(map(str,grid))))
