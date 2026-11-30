"""Prove the card image resolves and relocates against the released base."""
import hashlib
import json
import re

def check(sdk,stage,data,pack):
    fields,body=pack.parse(data)
    base_data=(sdk/'builder/base.pack').read_bytes()
    manifest=json.loads((sdk/'builder/base-pack.json').read_text())
    assert hashlib.sha256(base_data).hexdigest()==manifest['sha256']
    base=pack.parse(base_data)
    objects=[str(stage/'objects'/n) for n in ['synth.cpp.o','page.cpp.o','card.s.o']]
    needed,_=pack.wanted_names(objects)
    allowed={'op1f_level_10','op1f_page_stand_in','op1f_stage','op1f_paint_block','op1f_paint_mask','op1f_page_hold','op1f_param_heard','op1f_param_get','op1f_param_set','op1f_riding'}
    assert set(needed)==allowed
    assert not pack.wanted_names(objects[:1])[0], 'Audio code imports a runtime or host helper'
    assert fields['entries']==0 and fields['extra_bytes']==0
    corrupt=bytearray(data); corrupt[100]^=1
    try: pack.parse(corrupt)
    except ValueError: pass
    else: raise RuntimeError('Bad CRC accepted')
    profile=json.loads((sdk/'profiles/op1f-1.7.3.json').read_text())
    pack.use_profile(profile)
    n2=json.loads((sdk/'profiles/op1f-1.7.3-n2.json').read_text())
    for name,room in [('N1',(pack.ROOM_START,pack.ROOM_BYTES)),('N2',pack.profile_window(n2,'pack_room'))]:
        places=pack.places_of([base_data,data],room)
        for offset in (0,32768):
            place=places[1]+offset
            symbols=pack.offered_names([base,(fields,body)],[places[0],place])
            _,image=pack.link3(objects,place,str(stage/f'{name}-{offset}'),needed,
                               addresses={s:symbols[s] for s in needed},keep=False,room=room)
            assert pack.image(fields,body,place,symbols.get)==image+b'\0'*(-len(image)%4)
    print('Both loader rooms matched independent Blackfin links at two placements each.')
    # GCC's .su figure on Blackfin omits register saves. Count the actual
    # prologues (LINK also saves FP and RETS) and follow their direct calls.
    frames, edges = {}, {}
    current = None
    for line in (stage/'objects/synth.cpp.s').read_text().splitlines():
        label = re.match(r'\.type (\w+), STT_FUNC;',line)
        if label:
            current=label[1]
            frames[current]=0
            edges[current]=set()
        if current is None:
            continue
        op=line.strip().lower()
        if op.startswith('.size'):
            current=None
        elif op.startswith('[--sp]'):
            group=re.fullmatch(r'\[--sp\] = \( (.+) \);',op)
            if group:
                ranges=re.findall(r'[rp](\d+):(\d+)',group[1])
                assert len(ranges)==len(group[1].split(','))
                frames[current]+=4*sum(int(hi)-int(lo)+1 for hi,lo in ranges)
            else:
                assert re.fullmatch(r'\[--sp\] = (fp|rets|[pr]\d+);',op),op
                frames[current]+=4
        elif op.startswith('sp += -'):
            frames[current]+=int(op[7:-1])
        elif op.startswith('link '):
            frames[current]+=8+int(op[5:-1])
        elif op.startswith('call '):
            edges[current].add(line.strip()[5:-1])
    def stack(fn,path):
        assert fn in frames and fn not in path,fn
        return frames[fn]+max((stack(child,path|{fn}) for child in edges[fn]),default=0)
    stacks=[stack(fn,set()) for fn in ['fantastico_render','pleat_stage']]
    assert max(stacks)<1024
    print(f'DSP imports zero symbols. Stack in emitted code: voice {stacks[0]}, stage {stacks[1]} bytes.')
    print(f"Base {manifest['version']} / {manifest['release']}. Body {fields['body_bytes']} bytes. BSS {fields['bss_bytes']} bytes.")
