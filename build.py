#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from tools.tables import ANCHORS, generate
from tools.panel import generate_panel, generate_travel
from tools.check_pack import check

ROOT = Path(__file__).resolve().parent
SDK = ROOT.parent / 'op1 codex' / 'open-field'
REVISION = '73292b5335a29164a89e3222ab9acaeb2c3590fe'

def build(sdk, out):
    sdk, out = sdk.resolve(), out.resolve()
    if subprocess.check_output(['git', '-C', sdk, 'rev-parse', 'HEAD'], text=True).strip() != REVISION:
        raise SystemExit('Use the OpenField revision ' + REVISION)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pleat-build-') as tmp:
        stage = Path(tmp)
        for src in (ROOT/'src').iterdir():
            shutil.copyfile(src, stage/src.name)
        generate(stage/'waves.inc')
        generate_panel(stage/'panel.inc')
        generate_travel(stage/'travel.inc',ANCHORS)
        recipe = json.loads((ROOT/'recipe.json').read_text())
        recipe['sources'] = [str(stage/file) for file in ['synth.cpp','page.cpp','card.s']]
        (stage/'recipe.json').write_text(json.dumps(recipe))
        for sound in recipe['card']['asks'][0]['sounds']:
            target = stage/sound['file']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/sound['file'], target)
        def pack(*args):
            subprocess.run([sys.executable,'-I',sdk/'tools/pack_build.py', *args], cwd=sdk, check=True)
        pack('card','--recipe',stage/'recipe.json','--out',stage/'card.s')
        pack('build3','--recipe',stage/'recipe.json','--profile',sdk/'profiles/op1f-1.7.3.json',
             '--build-dir',stage/'objects','--out',stage/'fantastico.pack')
        pack('check','--pack',stage/'fantastico.pack')
        sys.path.insert(0,str(sdk/'tools'))
        import pack_build
        data = (stage/'fantastico.pack').read_bytes()
        check(sdk,stage,data,pack_build)
        print(f'{len(data)} bytes; SHA-256 {hashlib.sha256(data).hexdigest()}')
        shutil.copyfile(stage/'fantastico.pack', out/'fantastico.pack')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sdk', type=Path, default=SDK)
    parser.add_argument('--out', type=Path, default=ROOT/'dist'/'v7')
    args = parser.parse_args()
    build(args.sdk,args.out)
