"""Generate og-image.png (the link preview image). Re-run after changing profile.jpeg:
    pip install pillow
    python tools/make_og_image.py profile.jpeg og-image.png
Uses the Inter font; change F below if it is installed elsewhere."""
from PIL import Image, ImageDraw, ImageFont, ImageOps
import sys, random
src, out = sys.argv[1], sys.argv[2]
W,H=1200,630
img=Image.new('RGB',(W,H),'#0b1120')
d=ImageDraw.Draw(img)
# soft network motif on the right
random.seed(7)
pts=[(random.randint(930,1180),random.randint(20,610)) for _ in range(26)]
for i,a in enumerate(pts):
    for b in pts[i+1:]:
        dist=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
        if dist<150: d.line([a,b],fill=(37,70,140),width=1)
for p in pts: d.ellipse([p[0]-3,p[1]-3,p[0]+3,p[1]+3],fill=(96,165,250))
d.rectangle([0,0,10,H],fill='#2563eb')
# photo
ph=ImageOps.fit(Image.open(src).convert('RGB'),(260,260))
mask=Image.new('L',(260,260),0); ImageDraw.Draw(mask).ellipse([0,0,259,259],fill=255)
d.ellipse([80-6,185-6,340+6,445+6],fill='#60a5fa')
img.paste(ph,(80,185),mask)
F='/usr/share/fonts/opentype/inter/'
big=ImageFont.truetype(F+'Inter-ExtraBold.otf',72)
mid=ImageFont.truetype(F+'Inter-SemiBold.otf',32)
sm=ImageFont.truetype(F+'Inter-Medium.otf',26)
x=400
d.text((x,200),'Rasel Ahmed',font=big,fill='#f1f5f9')
d.text((x,300),'Prospective PhD Researcher in AI',font=mid,fill='#60a5fa')
d.text((x,360),'Explainable AI · Agentic AI',font=sm,fill='#cbd5e1')
d.text((x,398),'Healthcare Informatics',font=sm,fill='#cbd5e1')
d.text((x,470),'raselahmed1337.vercel.app',font=sm,fill='#94a3b8')
img.save(out,optimize=True)
