"""Run the actual card input/frame with the released SDK pixel routines."""
from pathlib import Path
import json
import os
import shutil
import struct
import subprocess
import tempfile
import zlib
from tables import ANCHORS
from panel import generate_panel,generate_travel

ROOT=Path(__file__).resolve().parents[1]
def verify():
    sdk=Path(os.environ.get('OPENFIELD_SDK', ROOT.parent/'op1 codex/open-field'))/'module'
    with tempfile.TemporaryDirectory() as name:
        t=Path(name)
        generate_panel(t/'panel.inc'); generate_travel(t/'travel.inc',ANCHORS)
        shutil.copy(ROOT/'tests/page_host.h',t/'build_r6e_card.h')
        (t/'build_r1_card.h').write_text('#define OP1F_NAMED(name)\n')
        paint=t/'paint.cpp'; shutil.copy(sdk/'build_r6b_paint.cpp',paint)
        subprocess.run(['clang++','-std=c++11','-O2','-I',t,'-I',sdk,'-fsanitize=undefined,bounds','-fno-sanitize-recover=all',
                        ROOT/'tests/stop_control.cpp',paint,'-o',t/'panel'],check=True)
        ppm=t/'frame.ppm'
        preset=json.loads((ROOT/'presets/vesper-tide.json').read_text())
        second=t/'vesper.ppm'
        rows=subprocess.check_output([t/'panel',ppm,t/'trace',second,*map(str,preset['knobs'])],text=True).splitlines()
        assert len(rows)==16
        for row in rows:
            print(row)
        trace=[tuple(map(int,line.split())) for line in (t/'trace').read_text().splitlines()]
        for frame, filename in [(ppm, 'Fantastico.png'), (second, 'Vesper-tide.png')]:
            header=b'P6\n480 224\n255\n'; raw=frame.read_bytes(); assert raw.startswith(header)
            pixels=raw[len(header):]; assert len(pixels)==480*224*3
            def chunk(kind,data):
                return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
            rows=b''.join(b'\0'+pixels[i:i+1440] for i in range(0,len(pixels),1440))
            png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',480,224,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')
            (ROOT/'dist/v6'/filename).write_bytes(png)
    recipe=json.loads((ROOT/'recipe.json').read_text())
    assert recipe['name']==recipe['card']['asks'][0]['name']=='fantastico'
    assert json.loads((ROOT/'string-duet.json').read_text())['op1f_engine']=='fantastico'
    return trace
if __name__=='__main__': verify()
