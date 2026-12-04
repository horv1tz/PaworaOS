#!/usr/bin/env python3
"""Create honest, labelled desktop mock-ups for Calamares (not screenshots)."""
from pathlib import Path
import argparse
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

def font(size, bold=False):
    paths = ['/usr/share/fonts/noto/NotoSans-Bold.ttf'] if bold else []
    paths += ['/usr/share/fonts/noto/NotoSans-Regular.ttf', '/usr/share/fonts/TTF/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf']
    for path in paths:
        if Path(path).exists(): return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def make(desktop, dest):
    source=ROOT/'assets/Pawora-OS-Wallpapers/Brand'/('01-Orbit.png' if desktop=='gnome' else '02-Moonrise.png')
    with Image.open(source) as image: im=image.convert('RGB').resize((960,540),Image.Resampling.LANCZOS)
    draw=ImageDraw.Draw(im,'RGBA');draw.rectangle((0,0,960,27),fill=(27,25,38,235))
    draw.text((20,5),'Activities' if desktop=='gnome' else 'PaworaOS',font=font(13,True),fill='white')
    draw.text((430,5),'Dec 02  12:00',font=font(13),fill='white')
    draw.ellipse((914,8,925,19),fill='#9bd6c0');draw.ellipse((934,8,945,19),outline='white',width=2)
    if desktop=='gnome':
        draw.rounded_rectangle((350,60,610,74),radius=7,fill=(20,19,30,190))
        draw.rounded_rectangle((333,454,627,521),radius=18,fill=(28,25,41,218),outline=(255,255,255,70),width=2)
        icons=[(198,157,205),(112,181,231),(238,111,97),(190,147,224),(123,203,159)]
        for i,col in enumerate(icons):
            x=351+i*54;draw.rounded_rectangle((x,463,x+44,507),radius=12,fill=(*col,245));draw.ellipse((x+11,474,x+33,496),fill=(255,255,255,225));draw.ellipse((x+17,480,x+27,490),fill=(*col,255))
        draw.rounded_rectangle((365,65,595,84),radius=9,fill=(20,19,30,200));draw.text((382,67),'Overview       PaworaOS Live',font=font(11),fill='white')
        suffix='GNOME · top bar and favorites dock'
    else:
        draw.rectangle((0,501,960,540),fill=(28,25,41,225))
        draw.rounded_rectangle((12,507,43,536),radius=8,fill='#dfcfff');draw.ellipse((21,515,34,528),fill='#503a70')
        for i,col in enumerate(('#dfa7d8','#8cc7f0','#f19b8b','#c7a6eb','#9bd6c0')): draw.rounded_rectangle((56+i*35,510,80+i*35,534),radius=6,fill=col)
        draw.ellipse((879,515,892,528),outline='white',width=2);draw.text((900,513),'12:00',font=font(13),fill='white')
        draw.rounded_rectangle((350,462,610,496),radius=8,fill=(28,25,41,218),outline=(255,255,255,65),width=1)
        suffix='KDE Plasma · bottom panel and system tray'
    # These are labelled mock-ups, not screenshots of a running desktop.
    shade=Image.new('RGBA',im.size,(0,0,0,0));ImageDraw.Draw(shade).rounded_rectangle((14,38,620,66),radius=8,fill=(26,24,38,220));im=Image.alpha_composite(im.convert('RGBA'),shade)
    ImageDraw.Draw(im).text((24,45),'DESKTOP PREVIEW  /  '+suffix,font=font(13,True),fill=(248,241,255,245))
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True);im.convert('RGB').save(dest,quality=88,optimize=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('destination',type=Path);a=p.parse_args()
    for desktop in ('gnome','kde'):make(desktop,a.destination/(desktop+'.jpg'))
