#!/usr/bin/env python3
# Build-only: rasterize the system's licensed DejaVu Sans font; no font file vendored.
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import sys, json
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
chars=list(map(chr,range(32,127)))+list("⚙▥▰◇")
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',48)
im=Image.new('L',(1024,448)); draw=ImageDraw.Draw(im)
adv=[]
for i,c in enumerate(chars):
    x=(i%16)*64; y=(i//16)*64
    # Each cell has independent padding; retain ascenders and descenders.
    draw.text((x+5,y+47),c,font=font,fill=255,anchor='ls')
    adv.append(round(font.getlength(c),3))
(out/'font.alpha').write_bytes(im.tobytes())
(out/'font_metrics.rs').write_text('pub const CHARS:&str='+json.dumps(''.join(chars),ensure_ascii=False)+';\npub const ADV:[f32;'+str(len(adv))+']=['+','.join(str(float(v)) for v in adv)+'];\n')
assert im.getbbox() and len(im.tobytes())==1024*448
