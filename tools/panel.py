"""Convert the portable RGB565 artwork to a Blackfin read-only data section."""
import math
from pathlib import Path
import struct
import zlib

def encode_row(row):
    # A packet stores 1..128 pixels. Bit 7 distinguishes repeats from literals.
    data = bytearray()
    start = 0
    while start < len(row):
        limit = min(start + 128, len(row))
        end = start + 1
        while end < limit and row[end] == row[start]:
            end += 1
        if end - start >= 2:
            data.append(0x80 | (end - start - 1))
            data.extend(struct.pack('<H', row[start]))
        else:
            while end < limit and (end + 1 == len(row) or row[end] != row[end + 1]):
                end += 1
            data.append(end - start - 1)
            data.extend(struct.pack(f'<{end - start}H', *row[start:end]))
        start = end
    return data


def write_array(output, declaration, values):
    output.write(f'static const {declaration}[]={{\n')
    for start in range(0, len(values), 24):
        output.write(','.join(map(str, values[start:start + 24])) + ',\n')
    output.write('};\n')


def generate_panel(path):
    plate = Path(__file__).resolve().parents[1] / 'artwork/panel.rgb565.z'
    raw = zlib.decompress(plate.read_bytes())
    words = [v for v, in struct.iter_unpack('<H', raw)]
    assert len(words) == 480 * 224 + 4 * 48 * 18

    rows = bytearray()
    offsets = []
    start = 0
    for width, height in [(480, 224), (48, 4 * 18)]:
        for _ in range(height):
            offsets.append(len(rows))
            rows.extend(encode_row(words[start:start + width]))
            start += width

    rectangles = []
    coverage = bytearray()
    for i in range(101):
        angle = math.radians(135 + 2.7 * i)
        dx, dy = 12 * math.cos(angle), 12 * math.sin(angle)
        mask = []
        for y in range(-14, 15):
            for x in range(-14, 15):
                t = max(0, min(1, (x * dx + y * dy) / 144))
                edge = 2.0 - math.hypot(x - t * dx, y - t * dy)
                hub = 2.35 - math.hypot(x, y)
                mask.append(round(255 * max(0, min(1, max(edge, hub)))))
        visible = [n for n, alpha in enumerate(mask) if alpha]
        left = min(n % 29 for n in visible)
        right = max(n % 29 for n in visible) + 1
        top = visible[0] // 29
        bottom = visible[-1] // 29 + 1
        rectangles.append((len(coverage), left, top, right - left, bottom - top))
        for y in range(top, bottom):
            coverage.extend(mask[y * 29 + left:y * 29 + right])
    assert len(coverage) <= 65536  # PointerMask uses 16-bit offsets.
    with path.open('w') as output:
        write_array(output, 'unsigned int panelRowOffsets', offsets)
        write_array(output, 'unsigned char panelRows', rows)
        write_array(output, 'unsigned char pointerCoverage', coverage)
        output.write('static const PointerMask pointers[]={\n')
        for rect in rectangles:
            output.write('{' + ','.join(map(str, rect)) + '},\n')
        output.write('};\n')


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
