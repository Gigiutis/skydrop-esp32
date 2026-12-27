"""SkyDrop illustrated assembly addendum. Developer source, not firmware.

Render with Python 3.10+, ReportLab 4.4.10 and Inter (same fonts as the
v1.0.0 field guide). Usage: python render_assembly.py FONT_DIR [OUTPUT.pdf]
Inter_400Regular.ttf and Inter_700Bold.ttf must be in FONT_DIR.
The finished PDF is already in the kit. No extra software is needed to read it.
"""
from pathlib import Path
import math
import sys
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

for key, f in [('R','Inter_400Regular.ttf'),('B','Inter_700Bold.ttf')]:
    fm.registerFont(TTFont(key, str(Path(sys.argv[1])/f)))
W, H = 595.28, 841.89
L, M = 36, 523
N = 17
c=Canvas(sys.argv[2] if len(sys.argv)>2 else 'SkyDrop-Illustrated-Assembly.pdf',
         pagesize=(W,H), pageCompression=1, invariant=1)
c.setAuthor('SkyDrop physics expo project')
c.setTitle('SkyDrop | Illustrated assembly • v1.0.0')
c.setSubject('Passive school model, USB logger and separate tabletop demonstration')
ink='#123145'
body='#243F50'
grey='#435D6D'
teal='#006D68'
mint='#D8F2EA'
lagoon='#9BDCCF'
pale='#EFF5F6'
navy='#103648'
ocean='#195A9A'
blue='#D7E9FA'
purple='#604496'
lilac='#EDE9FB'
rust='#97390E'
orange='#E9772E'
amber='#FFE8D1'
cream='#FFF4E7'
gold='#FDB953'
sand='#EAC292'
tan='#FFE4BB'
foam='#F3C78D'
foamEdge='#A55A22'
rule='#B5C9CF'
white='#FFFFFF'
red='#A13236'
ox=oy=0
page=0
issues=[]
alltext=[]


def col(s):
    return HexColor(s)


def xy(x,y):
    return ox+x,H-oy-y


def style(fill,edge,lw):
    c.setLineCap(1)
    c.setLineJoin(1)
    c.setLineWidth(lw)
    if fill: c.setFillColor(col(fill))
    if edge: c.setStrokeColor(col(edge))


def rect(x,y,w,h,fill=white,edge=None,lw=1,r=0):
    style(fill,edge,lw)
    c.roundRect(*xy(x,y+h),w,h,r,fill=int(bool(fill)),stroke=int(bool(edge)))


def circ(x,y,r,fill=white,edge=None,lw=1):
    style(fill,edge,lw)
    c.circle(*xy(x,y),r,fill=int(bool(fill)),stroke=int(bool(edge)))


def poly(points,fill=None,edge=ink,lw=1.3,close=True):
    style(fill,edge,lw)
    p=c.beginPath()
    p.moveTo(*xy(*points[0]))
    for v in points[1:]: p.lineTo(*xy(*v))
    if close: p.close()
    c.drawPath(p,fill=int(bool(fill)),stroke=int(bool(edge)))


def line(x,y,x2,y2,color=ink,lw=1.3,dash=None):
    if dash: c.setDash(*dash)
    poly([(x,y),(x2,y2)],None,color,lw,False)
    if dash: c.setDash()


def curve(start,segments,edge=ink,lw=1.4,fill=None):
    style(fill,edge,lw)
    p=c.beginPath()
    p.moveTo(*xy(*start))
    for x1,y1,x2,y2,x3,y3 in segments:
        p.curveTo(*xy(x1,y1),*xy(x2,y2),*xy(x3,y3))
    if fill: p.close()
    c.drawPath(p,fill=int(bool(fill)),stroke=int(bool(edge)))


def arrow(x,y,x2,y2,color=teal,lw=1.8,tip=6):
    d=math.atan2(y2-y,x2-x)
    dx,dy=tip*math.cos(d),tip*math.sin(d)
    line(x,y,x2-dx*.5,y2-dy*.5,color,lw)
    poly([(x2,y2),(x2-dx+.53*dy,y2-dy-.53*dx),
          (x2-dx-.53*dy,y2-dy+.53*dx)],color,None)


def txt(x,y,t,size=10,color=body,font='R',align='l',limit=None):
    width=fm.stringWidth(t,font,size)
    a=x-{'l':0,'r':1,'c':.5}[align]*width
    if limit and width>limit+.3: issues.append((page,'width',t,round(width,1),limit))
    if ox+a<L-2 or ox+a+width>W-L+2:
        issues.append((page,'margin',t,round(ox+a,1),round(ox+a+width,1)))
    if ox>0 and (y>222 or y<5): issues.append((page,'y',t,y))
    alltext.append((page,t,ox+a,oy+y,width,size))
    c.setFillColor(col(color))
    c.setFont(font,size)
    c.drawString(*xy(a,y),t)


def mid(x,y,t,size=10,color=ink,limit=None,font='B'):
    txt(x,y,t,size,color,font,'c',limit)


def wrap(t,w,size=10.7,font='R'):
    rows=[]
    value=''
    for word in t.split():
        temp=(value+' '+word).strip()
        if value and fm.stringWidth(temp,font,size)>w:
            rows.append(value)
            value=word
        else:
            value=temp
    return rows+[value]


def para(x,y,t,w,size=10.7,lead=15,color=body,font='R',maxlines=5):
    rows=wrap(t,w,size,font)
    if len(rows)>maxlines: issues.append((page,'wrap',t,len(rows),maxlines))
    for i,row in enumerate(rows): txt(x,y+lead*i,row,size,color,font,limit=w)
    return len(rows)


def marker(x,y,t,color=teal,r=9):
    circ(x,y,r,color)
    mid(x,y+3.35,str(t),9.5,white,r*1.85)


def measure(x,y,w,t):
    line(x,y,x+w,y,grey,.9)
    for a in (x,x+w): line(a,y-4,a,y+4,grey,1)
    mid(x+w/2,y-6,t,9.5,grey)


def guide(x,y,points,t,align='l',color=grey):
    poly(points,None,color,1.1,False)
    circ(*points[0],2.3,color)
    txt(x,y,t,9.3,color,'B',align)


def cap_icon(x,y,scale=1):
    def p(a,b):return (x+a*scale,y+b*scale)
    for a in (0,10,20,30):line(*p(a,12),*p(15,24),ink,.9*scale)
    curve(p(0,12),[(*p(2,-4),*p(28,-4),*p(30,12)),
                   (*p(27,9),*p(23,9),*p(20,12)),
                   (*p(17,9),*p(13,9),*p(10,12)),
                   (*p(7,9),*p(3,9),*p(0,12))],None,0,teal)
    rect(*p(12,22),6*scale,5*scale,orange,None,1,1)


def intro(section,title,sub):
    global page,ox,oy,accent
    page+=1
    ox=oy=0
    accent={'A':teal,'B':ocean,'C':purple,'D':ink}[section[0]]
    c.bookmarkPage('p'+str(page))
    c.addOutlineEntry(f'{page:02d}   {title}','p'+str(page),level=0,closed=False)
    cap_icon(L,20,.9)
    txt(L+35,38,'SkyDrop',15,ink,'B')
    txt(L+M,37,section,9.5,accent,'B','r')
    line(L,54,L+M,54,accent,1.5)
    txt(L,89,title,25,ink,'B',limit=M)
    para(L,111,sub,M,11.1,15,grey,maxlines=2)
    line(L,793,L+M,793,rule,.9)
    txt(L,812,'SkyDrop  /  v1.0.0    •    Illustrated assembly    /    Teacher-supervised school model',8.7,grey)
    txt(L+M,812,f'{page:02d}   /   {N}',9.4,accent,'B','r')
    rect(L,148,M,223,pale,None,1,9)
    ox,oy=L,148


def finish(steps,good,stop,first=1):
    global ox,oy
    ox=oy=0
    tops=399
    sz=10.65
    lead=14.3
    hs=[19+lead*len(wrap(s,M-36,sz)) for _,s in steps]
    gap=(694-tops-sum(hs)+lead*.85)/(len(hs)-1)
    if gap<6.5: issues.append((page,'vertical gap',gap,hs))
    gap=min(31,gap)
    y=tops
    for i,((title,text),h) in enumerate(zip(steps,hs)):
        marker(L+12,y-4,first+i,accent,11.4)
        txt(L+34,y,title,12.3,ink,'B',limit=M-36)
        para(L+34,y+18,text,M-36,sz,lead,maxlines=4)
        y+=h+gap
    rect(L,709,M,71,mint,None,1,6)
    rect(L,745,M,35,cream,None,1,6)
    rect(L,744,M,6,cream)
    for idx,(label,t,color) in enumerate([('CHECK',good,teal),('IF STUCK',stop,rust)]):
        y=725+idx*35
        txt(L+11,y,label,8.7,color,'B')
        para(L+70,y,t,M-81,9.65,12,color,'R',2)
    c.showPage()


def card(x,y,w,h,title,tagcolor=teal):
    rect(x,y,w,h,white,None,1,6)
    mid(x+w/2,y+19,title,9.2,tagcolor,w-7)


def plate(x,y,w,h,depth=8,top=tan):
    poly([(x,y+h),(x+w,y+h),(x+w+8,y+h-7),(x+w+8,y+h-7+depth),
          (x+w,y+h+depth),(x,y+h+depth)],foam,foamEdge,1)
    poly([(x,y),(x+8,y-7),(x+w+8,y-7),(x+w,y)],cream,foamEdge,1)
    poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],top,foamEdge,1)
    poly([(x+w,y),(x+w+8,y-7),(x+w+8,y+h-7),(x+w,y+h)],sand,foamEdge,1)


def topview(x,y,w,h,kind='canopy',tabs=True,labels=True,bands=False):
    color=teal if kind=='canopy' else foamEdge
    rect(x,y,w,h,mint if kind=='canopy' else tan,color,1.3,2)
    if kind=='canopy':
        line(x,y,x+w,y+h,lagoon,.9,[3,3])
        line(x+w,y,x,y+h,lagoon,.9,[3,3])
    if bands:
        rect(x+w*.21,y+h*.21,w*.58,h*.58,foam,foamEdge,1,3)
        rect(x+w*.48,y-1,w*.047,h+2,gold,rust,.7,1)
        rect(x-1,y+h*.48,w+2,h*.047,gold,rust,.7,1)
    pts=[]
    for a,b,k in [(0,0,'A'),(1,0,'B'),(1,1,'C'),(0,1,'D')]:
        sy=y+h*(.13+.74*b)
        sx=x+w*a
        side=1 if a else -1
        if tabs:
            rect(sx-11,sy-6,22,12,amber,foamEdge,.8,1)
            circ(sx+side*6,sy,2.4,white,ink,.85)
        if labels: mid(sx-side*19,sy+3.2,k,9.2,ink)
        pts.append((sx+side*6,sy))
    return pts


def divider(x=261.5):
    line(x,19,x,204,rule,.9)


def smallchip(x,y,w,txt1,txt2='',fill=white,color=ink):
    rect(x,y,w,38 if txt2 else 25,fill,color,.8,4)
    mid(x+w/2,y+16,txt1,10,color,w-6)
    if txt2:mid(x+w/2,y+30,txt2,8.6,grey,w-6,'R')


# A. The no-power model
intro('A   /   PASSIVE MODEL     •     01–06','Build the parachute first',
      'This addendum goes with the original Windows kit. Start here, leave every battery disconnected and use the printed trial sheet. The model works without a computer.')
# View of the assembled passive model. Four visible suspension lines.
curve((40,91),[(55,15,219,15,236,91),(194,75,82,75,40,91)],teal,1.6,lagoon)
curve((40,91),[(87,76,178,73,236,91),(206,100,67,100,40,91)],teal,1,mint)
curve((86,84),[(89,57,119,34,138,34),(162,37,190,58,191,84)],teal,1.1)
line(138,35,138,81,teal,1.1)
for x,y,xx in [(40,91,103),(85,85,110),(187,85,166),(236,91,174)]:
    circ(x,y,2.3,rust)
    line(x,y,xx,164,ink,1.25)
plate(102,165,67,13,6)
plate(115,156,41,9,3)
rect(131,154,6,31,gold,rust,.7)
guide(18,31,[(65,59),(48,39),(18,39)],'Canopy')
guide(20,135,[(82,138),(67,142),(20,142)],'4 lines')
guide(186,193,[(169,178),(180,190)],'Foam')
divider(258)
for y,key,title,subtitle,color,dest in [
    (24,'A','Make the model','01–06   •   Manual trials + video',teal,2),
    (89,'B','Try the USB logger','07–11   •   Optional tabletop test',ocean,7),
    (154,'C','Show the servo idea','12–16   •   Restrained bench only',purple,12)]:
    marker(286,y+11,key,color,11)
    txt(306,y+9,title,12,ink,'B')
    txt(306,y+27,subtitle,9.4,grey)
    c.linkRect('', 'p'+str(dest), (L+267,H-oy-y-40,L+M-10,H-oy-y+6),relative=0,thickness=0)
finish([
 ('Set up a clear work surface.',
  'Ask your teacher to approve the lightweight model and the test area. Use a clean table, a soft mat and a camera for video. Keep the electronics on a separate table.'),
 ('Gather the parts for one parachute.',
  'Gather 0.5 cm foam, 2.4 m of 0.4 mm braided fishing line plus practice scraps and two loose rubber bands. Add thin sheet material, strong tape, tissue, paper, ruler, pen, scissors and a small hole punch.'),
 ('Keep these parts out of both circuits.',
  'Leave both 3.7 V lithium-ion cells of unknown type and protection disconnected. Do not charge, join or test them. Keep them away from metal and ask an adult to store them safely. Set aside the MT3608 Type-C converter and the 470 µF, 25 V capacitor. No AAA cells are needed.'),
 ('Keep the three activities separate.',
  'Only soft craft materials go in the drop model. The USB logger and the optional servo display stay on the bench. Never attach a servo, live cable, battery, person, animal or valuable item to the drop model.')
], 'You can complete the passive experiment even if none of the electronics work.',
   'Missing a cable, power supply or sensor? Finish pages 2–6 first. Page 12 also works by hand.')

intro('A   /   PASSIVE MODEL     •     CUT & FIT','Cut a canopy and two foam pads',
      'The canopy is the sheet that catches air. The two pads form a soft body beneath it. The dimensions below are a starting example. Check the fit on your actual materials.')
card(10,10,236,203,'THIN SHEET   /   TOP VIEW')
rect(62,56,131,131,mint,teal,1.5)
line(62,56,193,187,lagoon,1,[3,3])
line(193,56,62,187,lagoon,1,[3,3])
measure(62,48,131,'30 cm')
rect(79,106,98,36,mint)
mid(128,119,'One square',11,teal)
mid(128,135,'No vent or folds',9,grey,font='R')
card(255,10,258,203,'FOAM   /   LAYERS',rust)
plate(298,147,128,22,9)
plate(319,54,86,22,8)
measure(320,45,86,'5 cm')
measure(299,201,126,'8 cm')
arrow(359,91,359,106)
curve((334,122),[(322,115,341,104,359,114),(377,103,405,122,380,129),
                 (361,131,336,129,334,122)],grey,1.1,white)
arrow(359,133,359,143)
guide(429,65,[(400,68),(420,62)],'Top pad')
guide(413,114,[(383,121),(405,112)],'Tissue')
guide(441,160,[(410,164),(434,157)],'Base')
finish([
 ('Make a paper pattern first.',
  'Draw an 8 × 8 cm base and a 5 × 5 cm lid on scrap paper. Centre the small square on the large one. You should see a border on every side. Adjust both together if your foam is smaller.'),
 ('Cut the foam.',
  'Trace the two shapes onto the 0.5 cm sheet. Cut with scissors suited to the material. Ask an adult for help if it resists. Round any sharp corners. Do not cut a cavity for electronics.'),
 ('Make a soft test piece.',
  'Loosely fold one small piece of tissue. Centre it between the pads. The lid should lie flat without squeezing the tissue out. Lift the lid and put both pieces aside for now.'),
 ('Cut one thin square for the canopy.',
  'Use light tissue paper or a single sheet of thin, flexible film. Lay it flat, mark four equal sides and cut along the outline. For the example use 30 × 30 cm. Keep the centre intact. Smooth creases gently.')
], 'The base has four clear corner areas. The canopy has four straight sides and no tears.',
   'If the lid rocks, make the tissue thinner. If the sheet tears when taped, try a stronger scrap before cutting again.')

intro('A   /   PASSIVE MODEL     •     JOINTS','Make eight reinforced tabs',
      'A tab is a little folded strip of tape with a hole. Threading the line through the tape spreads the pull over a larger area. The line stays clear of the soft material.')
card(10,10,159,202,'1   /   FOLD')
# Side cutaway. Two tape layers meet beyond the material.
rect(22,91,79,20,foam,foamEdge,1)
poly([(36,86),(102,86),(113,98),(151,98)],None,rust,4,False)
poly([(36,116),(102,116),(113,102),(151,102)],None,orange,4,False)
line(151,98,151,102,rust,3)
mid(62,105,'Edge',9.2,ink)
guide(23,58,[(58,85),(58,65),(23,65)],'Tape on top')
guide(24,155,[(63,117),(63,142),(24,142)],'Underneath')
mid(89,186,'Sticky faces meet',9.3,rust,146)
card(181,10,158,202,'2   /   PUNCH')
rect(196,64,65,94,mint,teal,1)
rect(219,87,102,46,amber,foamEdge,1.1,2)
line(261,87,261,133,rust,1,[3,3])
circ(292,110,6.5,white,ink,1.4)
measure(263,79,57,'~2 cm')
guide(200,169,[(292,118),(292,151),(200,151)],'Hole in tape only')
mid(261,186,'Keep a solid rim',9.4,rust)
card(351,10,162,202,'3   /   REPEAT')
topview(380,54,103,96)
mid(432,172,'4 on the canopy',9.3,teal)
mid(432,188,'4 on the base',9.3,rust)
finish([
 ('Cut a test strip.',
  'Start with strong tape about 2 cm wide and 10 cm long. Use a piece of scrap first. Fold the strip loosely in half with its sticky faces toward each other.'),
 ('Fold the tape around the edge.',
  'Place the fold about 2 cm beyond a side edge, near a corner. Stick one end on top and the other underneath. Pinch the projecting tape together. Press firmly along both faces.'),
 ('Punch the hole.',
  'Make one small round hole in the middle of the projecting tape. Leave tape all around the hole. Keep the punch clear of the actual foam or canopy. Gently pull the tab by hand.'),
 ('Copy the four positions.',
  'Use two tabs on the left side and two on the right, one near each corner. Mark A, B, C and D clockwise as shown. Repeat on the base pad. Keep the top pad free of tabs.')
], 'You have eight smooth holes. Pulling a tab gently does not peel its tape or split its rim.',
   'If tape lifts from the foam, change tape or use a wider wrap. Re-test on scrap. Never depend on a torn hole.')

intro('A   /   PASSIVE MODEL     •     KNOT PRACTICE','Tie the braided line',
      'The long part runs between the canopy and the body. The tail is the short, free end you move. Orange marks the tail in this drawing. Practise on a spare tab first.')
card(10,10,156,202,'1   /   TWO PASSES')
rect(49,133,77,50,amber,foamEdge,1.2,3)
circ(87,148,8,white,ink,1)
line(66,45,80,146,teal,3)
# The back of the wrap is dashed.
curve((81,148),[(48,162,48,108,77,107),(100,104,108,132,87,148)],rust,2.8)
c.setDash(3,3)
curve((88,148),[(121,160,132,108,104,106)],rust,2.6)
c.setDash()
arrow(104,106,114,57,rust,2.6)
mid(46,53,'Long',8.8,teal)
mid(132,52,'Tail',8.8,rust)
mid(88,199,'Around the rim',9.2,ink)
card(178,10,167,202,'2   /   ONE HITCH')
line(241,62,241,172,teal,3)
# In front, behind the long part, under its own earlier crossing and up.
curve((285,173),[(285,138,211,135,211,101),(211,70,298,63,303,103),
                 (307,140,284,158,266,154),(246,150,260,122,271,112)],rust,2.9)
line(241,69,241,87,white,6.6)
line(241,69,241,87,teal,3)
curve((285,173),[(285,138,211,135,211,101)],white,6.5)
curve((285,173),[(285,138,211,135,211,101)],rust,2.9)
arrow(271,112,282,101,rust,2.7,6)
mid(261,54,'Long part',9,teal)
mid(260,191,'Pass tail through',9.1,rust)
mid(260,203,'its own loop',9.1,rust)
card(357,10,156,202,'3   /   REPEAT')
rect(399,151,71,35,amber,foamEdge,.9,2)
circ(434,162,6,white,ink,1.2)
line(428,46,430,162,teal,2.8)
line(439,63,439,162,rust,2.8)
for y in (105,119,133):
    curve((440,y+3),[(450,y-6,416,y-8,423,y+2),(426,y+7,443,y+8,440,y+3)],rust,2.4)
rect(423,74,22,10,gold,foamEdge,.9)
guide(453,60,[(441,78),(453,65)],'Flag')
mid(435,200,'3 snug hitches',9.2,ink)
finish([
 ('Prepare four equal pieces.',
  'For the example, cut four 60 cm lengths of 0.4 mm braid. Aim for 35 cm between holes after tying. Leave extra line for practice. Keep it away from your face and never wind it around fingers.'),
 ('Pass the tail through the tab twice.',
  'Feed about 12 cm through the hole. Bring the tail over the nearest outer edge and through the hole again in the same direction. The line now wraps the tape rim.'),
 ('Make one half hitch, then two more.',
  'Cross the tail over the long part. Take it behind that part and bring the tip through the small loop you just made. Pull it snug beside the tab. Repeat twice in the same direction.'),
 ('Mark and test each knot.',
  'Leave at least 4 cm of tail. Mark the tail beside the knot with a pen. Add a tiny tape flag to the free end. Gently tug the long part and watch the pen mark. Repeat at all four canopy tabs. Leave the four lower ends loose.')
], 'Each knot stays put under a gentle pull. The braid does not cut the rim. The mark stays beside the knot.',
   'If a knot creeps, undo and retie it. If it still slips, change to easier-to-grip craft thread and check again.')

intro('A   /   PASSIVE MODEL     •     FINAL FIT','Match the lines and fit the bands',
      'Keep both squares facing the same way. Match each letter to itself. The two bands hold only the foam sandwich together. They never pull the parachute open.')
card(10,10,249,202,'1   /   MATCH THE LETTERS')
a=topview(67,53,135,114)
b=topview(109,85,51,51,'body',True,False,False)
for i,(p,q) in enumerate(zip(a,b)):
    line(*p,*q,teal,1.65)
    mid(q[0]+(21 if i in [0,3] else -21),q[1]+(11 if i<2 else -4),'ABCD'[i],8.6,ink)
mid(135,193,'Top view   •   Four equal spans',9.5,teal)
card(271,10,242,202,'2   /   CROSS THE BANDS',rust)
topview(326,51,131,117,'body',True,True,True)
mid(393,192,'Clear tabs   •   No tight squeeze',9.2,rust)
finish([
 ('Lay the canopy flat and centre the base on it.',
  'Keep A at the upper left on both pieces. Follow line A to its loose end. Thread it into base tab A. Keep B, C and D separate. Do not run a line through another loop.'),
 ('Match the distance between holes.',
  'Mark two points 35 cm apart on a paper strip. Stretch the line straight beside it without pulling the tape. Tie the base end as on page 4. Repeat for B, C and D. Check all four finished spans.'),
 ('Sandwich the tissue.',
  'Set the base flat with the lines outside it. Centre the tissue and lid. Slip one band around the middle of both pads. Slip the other around the other direction. Keep both between the tabs.'),
 ('Check the hang above a soft mat.',
  'With a helper supporting the four canopy corners at equal height, lift just enough for the body to hang. Check for a level body, equal tension, clear lines and stable knots. Set it down before adjusting.')
], 'The body hangs level. Both pads stay flat, the tissue stays inside and all four lines run freely.',
   'Shorten or retie uneven lines. If bands bend the foam, use looser bands or a paper wrap taped to itself. Never stretch and launch.')

intro('A   /   PASSIVE MODEL     •     EXPERIMENT','Record all 15 classroom trials',
      'Use the included SkyDrop trial sheet.pdf. It has five rows for each group. Page 4 of the original field guide is a separate, shorter record. The example CSVs are simulated.')
card(10,10,234,203,'A FAIR COMPARISON')
for yy,s,k,co in [(49,'Baseline parachute',1,teal),(99,'Improved parachute',2,teal),(149,'Paper helicopter',3,ocean)]:
    txt(23,yy,s,10,ink,'B')
    for i in range(5):
        rect(23+i*41,yy+7,34,22,mint if co==teal else blue,None,1,3)
        mid(40+i*41,yy+22,str(i+1),9.5,co)
card(255,10,258,203,'VIDEO   /   TWO FRAMES')
for xx,y,title in [(272,64,'Fingers clear'),(397,120,'First contact')]:
    rect(xx,47,99,116,pale,rule,.9,4)
    line(xx+9,145,xx+90,145,foamEdge,3)
    cap_icon(xx+30,y-7,1.2)
    mid(xx+49,184,title,9.5,ink)
arrow(372,103,393,103,teal,1.6,5)
finish([
 ('Agree on the controls before you start.',
  'Get teacher approval for a low release point and an empty, soft landing area. Feet stay on the floor. Mark a reference centre and agree on a landing tolerance. Record frames per second. Count the tissue as protected only if it stays inside and intact.'),
 ('Choose one change to test.',
  'For example, compare the 30 cm canopy with a 36 cm square of the same material. Keep the line spans and body design the same. “Improved” is a hypothesis. Check total masses and record differences.'),
 ('Use one gentle hand release throughout.',
  'Spread the canopy fully, lines clear, with no packing or latch. Pinch the centre lightly, let the body settle, then open your fingers without a push. Measure from the model’s lowest point to the mat. Use the same height for each system. Film from the side.'),
 ('Enter every attempt, including failures.',
  'Use five rows per design, including your team’s paper helicopter. Subtract the release frame number from the first contact frame number. Divide by the camera’s constant frame rate. Record first-contact distance from the reference centre, tissue condition and notes. Leave missing values marked as missing.')
], 'For each trial divide height in metres by seconds. Compare mean speed and mean landing error by group. Count protected tissue separately.',
   'If anything tangles, splits or drifts out of the clear area, stop. Record the failure, repair at the table and ask for a fresh safety check.')


# B. Separate USB logger
def wire_end(x,y,plug=True,color=ocean):
    line(x,y,x+31,y,color,4)
    rect(x+29,y-6,21,12,ink,None,1,1)
    if plug:
        rect(x+50,y-1.5,12,3,sand,foamEdge,.7)
    else:
        rect(x+45,y-3,5,6,white,grey,.6)


def meter(x,y):
    rect(x,y,87,132,gold,foamEdge,1.4,9)
    rect(x+7,y+8,73,35,ink,None,1,4)
    rect(x+12,y+13,63,24,mint,None,1,2)
    mid(x+43,y+29,'+3.30 V',11,ink)
    circ(x+44,y+72,22,ink)
    line(x+44,y+72,x+53,y+58,white,3)
    for xp,tc,t in [(14,grey,'A'),(43,ink,'COM'),(72,red,'VΩ')]:
        mid(x+xp,y+108,t,8,ink)
        circ(x+xp,y+119,6,tc)
    line(x+7,y+113,x+21,y+125,white,1.7)
    line(x+7,y+125,x+21,y+113,white,1.7)


def wire_row(x1,x2,y,src,dst,detail,color):
    txt(x1-12,y+3.5,src,10.4,color,'B','r')
    txt(x2+12,y+3.5,dst,10.4,color,'B')
    line(x1,y,x2,y,color,1.8)
    for a in [x1,x2]:
        circ(a,y,3,color)
    mid((x1+x2)/2,y-5,detail,8.5,grey)


def comp(x,y,w,h,key,name,fill=white,color=ink):
    rect(x,y,w,h,fill,rule,.8,5)
    mid(x+w/2,y+18,key,10.2,color,w-5)
    mid(x+w/2,y+32,name,8.5,grey,w-4,'R')


intro('B   /   USB LOGGER     •     TABLE ONLY','Identify the parts by their labels',
      'The ESP32 is the recorder. The MPU-6050 measures motion. GPIO means a numbered signal pin. Use the printed labels on your parts. Every diagram shows connections, never pin positions.')
card(10,10,242,203,'READ THE PRINTED NAMES',ocean)
smallchip(25,47,99,'ESP32','Classic 32D',blue,ocean)
smallchip(137,47,100,'MPU-6050','Sensor module',mint,teal)
mid(130,108,'Find each of these names',9.6,ink)
for y,key,val in [(133,'Board','3V3   GND   21   22   27'),(157,'Sensor','VCC   GND   SDA   SCL   AD0')]:
    txt(24,y,key,9,grey,'B')
    txt(70,y,val,9.2,ink,'B')
mid(131,190,'GPIO18 is for the bench servo only.',9,grey,220,'R')
card(264,10,249,203,'MATCH THE ENDS',ocean)
wire_end(284,63,True)
txt(363,67,'Pin end',11,ink,'B')
txt(363,83,'Goes into a hole',9.4,grey)
wire_end(284,123,False)
txt(363,127,'Socket end',11,ink,'B')
txt(363,143,'Fits over a pin',9.4,grey)
line(278,163,498,163,rule,.9)
mid(388,187,'No loose wires in bare board holes.',9.3,rust)
finish([
 ('Read the ESP32 markings with the power off.',
  'Use the exact board listing or manual to confirm a classic ESP32, 40 MHz crystal and 4, 8 or 16 MiB flash. Use a dedicated, unencrypted board. USB-C alone proves none of this. Exclude C3, S2 and S3. Set the expansion board aside.'),
 ('Find the sensor and its pins.',
  'Use a 3.3 V-compatible MPU-6050 module such as a verified GY-521 with fitted header pins. AD0 ends in zero. Check the exact module documentation. If a pin is missing or the labels differ, stop before connecting power.'),
 ('Match your jumper leads.',
  'Jumpers are short wires. A header is a row of pins. With pins on both boards, use six socket-to-pin jumpers for the breadboard and two socket-to-socket jumpers between boards. Press each socket over one pin. Never force it.'),
 ('Try the kit with no board connected.',
  'On Windows x64, right-click the ZIP and choose Extract All. Use a writable folder. Keep the firmware folder beside SkyDrop.exe. Run the app, press 7 then Enter and look for five OK lines. Press 0 then Enter to exit. Follow school software policy for the unsigned app.')
], 'You can point to each named pin and both ends of every jumper. The app reports five OK lines.',
   'If only the expansion board has usable sockets, confirm its exact pin mapping and voltage selection first. Otherwise leave it out.')

intro('B   /   USB LOGGER     •     METER CHECKS','Find two separate breadboard strips',
      'A strip is a group of holes joined under the plastic by one metal contact. Get a multimeter with insulated clips from your teammate and two spare pin-to-pin jumpers.')
card(10,10,261,203,'EMPTY BOARD   /   POWER OFF',ocean)
for yy,key,colr,bg in [(70,'G',teal,mint),(132,'V',rust,amber)]:
    rect(54,yy-15,180,30,bg,colr,.9,5)
    marker(34,yy,key,colr,10)
    line(69,yy,219,yy,colr,2.5)
    for j in range(5):
        xx=69+j*37.5
        rect(xx-4,yy-4,8,8,white,colr,.9,1)
        mid(xx,yy+29,str(j+1),8,colr)
mid(141,46,'One group beeps end to end',9.5,grey)
mid(143,114,'No beep between groups',9.6,ink)
mid(140,186,'G and V are your own tape labels.',9.1,grey,font='R')
card(282,10,231,203,'DC VOLTAGE   /   EXAMPLE',ocean)
meter(297,44)
poly([(340,164),(340,189),(466,189),(466,149)],None,ink,2,False)
poly([(369,164),(369,179),(416,179),(416,149)],None,red,2,False)
marker(466,140,'G',teal,10)
marker(416,140,'V',rust,10)
mid(448,66,'Black to COM',9.6,ink)
mid(448,84,'Red to VΩ',9.6,red)
mid(448,106,'Select DC volts',9.1,ink)
finish([
 ('Start with all power unplugged.',
  'On the meter, put black in COM and red in V/Ω. Select continuity (the sound symbol). Never use A or mA. Touch the probe tips together to hear a beep. Separate them to hear silence. Use this mode only on unpowered parts.'),
 ('Pick two groups of five holes.',
  'On the empty breadboard, plug in two spare wires. Touch one probe to each free pin. In each group the first and last should beep together. Test every hole you will use. Between groups, expect silence. Label the groups G for ground and V for 3.3 V. Avoid the long power rails.'),
 ('Connect only two jumpers with USB unplugged.',
  'Run ESP32 GND (ground) to G1 and 3V3 (positive) to V1. Switch to DC volts, using a range above 3.3 V such as 20 V if manual. With power still off, put the spare jumpers in G2 and V2. Clip black to the G2 wire and red to V2. Keep bare tips apart.'),
 ('Check, then unplug.',
  'Use only the board’s USB cable for power. Look for a steady positive reading near 3.3 V. Unplug USB before removing clips and both test jumpers. Measure only these low-voltage points. Never probe wall power or the lithium cells.')
], 'G and V are separate. You saw about +3.3 V. USB is now unplugged and the two board jumpers remain.',
   'Zero, negative, near 5 V, unstable or unsure? Unplug. Recheck labels and meter mode. Leave the sensor disconnected until resolved.')

intro('B   /   USB LOGGER     •     WIRING','Connect the sensor one wire at a time',
      'Unplug USB. G1 to G5 share ground. V1 to V5 share 3.3 V. Use the signal names on the hardware. GPIO21 may be marked IO21 or simply 21. Check the manual if unsure.')
comp(12,11,137,200,'ESP32','Read labels')
comp(374,11,137,200,'MPU-6050','Read labels')
wire_row(149,374,67,'3V3','VCC','V1   •   V2',rust)
wire_row(149,374,98,'GND','GND','G1   •   G2',teal)
line(339,98,339,123,teal,1.8)
line(339,123,374,123,teal,1.8)
circ(339,98,3,teal)
circ(374,123,3,teal)
txt(386,127,'AD0',10.4,teal,'B')
txt(329,126,'G3',9,teal,'B','r')
wire_row(149,374,151,'GPIO21','SDA','Data',ocean)
wire_row(149,374,180,'GPIO22','SCL','Clock',purple)
txt(137,202,'GPIO27',10,ink,'B','r')
line(149,199,203,199,ink,1.4)
line(203,199,226,189,ink,1.4)
line(235,199,257,199,ink,1.4)
for a in (203,235):circ(a,199,2.4,white,ink,1.3)
txt(263,202,'G4   •   leave open',9.2,ink,'B')
finish([
 ('Connect sensor power.',
  'Confirm the board wires still go from GND to G1 and 3V3 to V1. Run a wire from V2 to the module’s VCC. Leave the board’s 5V, VIN and any external power sockets unused.'),
 ('Join both sensor ground connections.',
  'Connect G2 to sensor GND. Use another wire from G3 to AD0. AD0 on ground selects the sensor address 0x68 that SkyDrop expects. All G holes share the same electrical return.'),
 ('Add the two communication wires.',
  'Connect board GPIO21 to sensor SDA. Connect board GPIO22 to sensor SCL. Leave XDA, XCL and INT unused. Do not swap the two active wires or guess from a matching colour.'),
 ('Make a removable start wire.',
  'Fit one end onto GPIO27. Park its other end in an isolated empty strip, away from G and V. “Open” means it touches neither power nor ground. Hold its plastic sleeve. Move only this end to G4 when instructed. Keep GPIO18 free.')
], 'Trace every wire from its printed name to the other end. The start wire is parked and all plugs sit firmly.',
   'If a plug hides a label, unplug power and check again. Keep the parking strip physically well away from V. Never put the start wire into V.')

intro('B   /   USB LOGGER     •     WINDOWS','Install LOGGER and check for stillness',
      'Installation replaces the program and partition table. Use USB only, disconnect the servo and park GPIO27. Press Enter after each typed choice.')
rect(12,12,315,198,navy,None,1,6)
for n,t in enumerate(['SkyDrop   /   offline tool','1    Install LOGGER','2    Check live sensor and status','3    Save ALL runs to CSV','7    Check the five firmware files','0    Exit']):
    txt(30,40+n*26,t,11.2 if not n else 10.7,white if n not in [1,2] else '#8BF4D4','B' if n<3 else 'R')
txt(30,195,'Selected menu items, shown in brief',8.6,'#BBD5DD')
card(338,12,173,198,'HEALTHY EXAMPLE',teal)
for i,t in enumerate(['IDLE','mode=logger','mg=1000','still=true','grounded=false']):
    mid(424,60+22*i,t,11,teal)
line(353,161,496,161,rule,.8)
mid(424,179,'Your numbers will vary.',8.9,grey,font='R')
mid(424,195,'No physical test claimed.',8.9,grey,font='R')
finish([
 ('Find the correct port.',
  'Close other serial tools. Open Windows Device Manager and expand Ports (COM & LPT). Plug the board into the PC with a USB data cable. Note the new port name, such as COM5. Unplug and reconnect once to confirm which entry belongs to it.'),
 ('Install the logger.',
  'Run SkyDrop.exe. Choose 1, enter your port, and check that it says logger and the correct port. Type INSTALL and press Enter. Press Enter again for normal USB. Do not unplug while it writes.'),
 ('Reset the board.',
  'Wait for “Image written and verified”. With BOOT released, press and release EN once. EN restarts the board. BOOT is a different button. Keep the sensor and board fixed on the table.'),
 ('Read the live status.',
  'Choose 2, enter the same port and tap EN when prompted. Leave the jumper open. Look for IDLE, mode=logger, still=true, grounded=false and mg near 1000. 1000 mg means 1 g of acceleration at rest. Let the check end, then exit with 0.')
], 'You see a stable idle reading on the correct board. Keep everything on the bench for the next page.',
   'For STOP or a missing port use page 17. If you cannot identify the board, do not type INSTALL. The passive trials still work.')

intro('B   /   USB LOGGER     •     FIRST EXPORT','Record one run on the table',
      'This is a bench recording in LOGGER mode. No drop or moving mechanism is needed. Keep USB power connected while recording. All times below are instructions for a software test.')
card(11,11,501,98,'ONE START GESTURE   /   LOGGER',ocean)
for i,(key,tit,sub,co) in enumerate([('1','Open ≥ 5 s','After reset',ocean),('2','Ground 2 s','GPIO27 to G4',teal),('3','Open 4 s','Keep still',ocean),('4','Wait ≥ 30 s','From removal',teal)]):
    x=78+i*123
    marker(x,48,key,co,9)
    if i<3:arrow(x+18,48,x+103,48,rule,1.2,4)
    mid(x,78,tit,10.5,co)
    mid(x,95,sub,9.2,grey,font='R')
rect(11,118,501,94,white,None,1,6)
txt(25,140,'Exports / Batch-…',11,ink,'B')
line(37,151,37,197,rule,1.3)
for i,(file,role) in enumerate([('Summary.csv','Check the run status first'),('Run-001.csv','Data for the matching run ID'),('SkyDrop-backup.bin','Keep this original backup')]):
    yy=158+19*i
    line(37,yy-3,53,yy-3,rule,1.3)
    txt(62,yy,file,9.7,ink,'B')
    txt(246,yy,role,9.5,grey)
finish([
 ('Start with the jumper parked.',
  'With the app closed, tap EN. Leave GPIO27 open for at least 5 seconds. Move the loose end to G4 for 2 seconds, then put it back in its isolated parking strip. Start your timer at removal.'),
 ('Let it save.',
  'Keep everything still for at least 4 seconds. Wait at least 30 seconds from removal before touching USB or EN. The 4 seconds are part of that wait. Leave GPIO27 open for the rest of the run.'),
 ('Export all runs.',
  'Disconnect and reconnect USB after the wait. Open SkyDrop.exe, choose 3, enter the COM number and press Enter for normal USB. Keep it connected until “Saved and checked”. Open the newest Exports batch beside the app.'),
 ('Inspect and preserve the batch.',
  'Find the new log_id in Summary.csv. Open its matching Run file. Keep the entire batch in a second location. A -PARTIAL file contains only recovered data. Keep it and mark that attempt incomplete. Never clear logs to fix USB trouble.')
], 'A new Saved row and its CSV survive a restart. Saved confirms the record was stored. Check accuracy separately.',
   'No board? Drag Example/Synthetic-backup.bin onto SkyDrop.exe. Compare with Example/CSV. Keep those three simulated runs out of the trial results.')


# C. A separate tabletop display. No actual parachute is attached.
def pointer(x,y,length,degrees,color=purple):
    th=math.radians(degrees)
    a,b=math.cos(th),math.sin(th)
    fx,fy=x+a*length,y+b*length
    line(x,y,fx,fy,color,9)
    circ(fx,fy,4.5,color)
    circ(x,y,10,color)
    circ(x,y,4,white)
    for d in (.5,.72,.92):
        circ(x+d*length*a,y+d*length*b,1,white)


def display(x,y,angle=180,open_lid=False):
    rect(x,y,208,113,cream,foamEdge,1,4)
    for a in [x-4,x+196]:
        for b in [y+7,y+91]:rect(a,b,16,13,sand,None,1,2)
    rect(x+33,y+24,90,69,white,grey,.8,2)
    cap_icon(x+54,y+37,1.5)
    if not open_lid:
        rect(x+33,y+24,90,69,blue,ocean,1.4,1)
        mid(x+71,y+65,'Cover',10,ocean)
    else:
        poly([(x+33,y+24),(x+7,y+12),(x+7,y+81),(x+33,y+93)],blue,ocean,1.3)
    rect(x+28,y+30,10,56,lagoon,teal,.8,1)
    pointer(x+167,y+29,56,angle)
    mid(x+167,y+69,'Pivot',9.1,purple)


intro('C   /   SERVO MOCK-UP     •     BY HAND','Make a paper cover that swings free',
      'This tabletop model shows the idea of moving a latch out of the way. A paper arm represents the servo arm. A drawing stays under the flap. Nothing is packed or launched.')
for x,t,a,opened in [(10,'1   /   TIP OVER THE CORNER',180,False),(264,'2   /   SWING CLEAR, THEN LIFT',202,True)]:
    card(x,10,249,203,t,purple)
    display(x+20,58,a,opened)
guide(34,195,[(53,141),(53,181),(34,181)],'Tape hinge',color=teal)
guide(137,195,[(142,94),(155,181),(137,181)],'Free corner',color=ocean)
mid(386,195,'Reveal the paper parachute by hand.',9.3,ink)
finish([
 ('Tape a card base flat on the table.',
  'Use scrap card about the size of a postcard. Tape all four corners down. Draw a small parachute on the left half. Keep it separate from the real canopy and foam body.'),
 ('Add a hinged flap.',
  'Cut paper just large enough to cover the drawing. Place it flat over the drawing. Tape only the left edge to the card. Fold the flap left and back again. Its right edge should lift freely.'),
 ('Make a paper pointer.',
  'Cut a short, narrow strip of card. Mark a pivot dot to the right of the flap. Hold one end on the dot with a fingertip. Aim the other end so the tip just overlaps the flap’s top right corner.'),
 ('Demonstrate the movement.',
  'Keeping the dot end still, swing the tip past the top edge. Lift the flap by hand to reveal the drawing. Close it by hand, then swing the pointer back. Never add a rubber band, spring, line or weight.')
], 'The arm can block the corner and move clear. The flap opens by hand. You can use this display without any power.',
   'Move the paper pivot closer or shorten the flap until the tip just overlaps. Use this version if the powered checks are uncertain.')

intro('C   /   SERVO MOCK-UP     •     PREPARATION','Check the servo before connecting it',
      'Optional, teacher-supervised bench only. Keep the servo unplugged through this page. A servo is a small motor that turns its arm to a requested position. With only the listed parts, use page 12.')
card(10,10,244,203,'RESTRAIN THE CASE   /   SIDE VIEW',purple)
rect(25,178,214,13,sand,foamEdge,1,2)
rect(96,86,69,90,blue,ocean,1.4,4)
rect(90,100,81,8,ocean,None,1,2)
rect(105,75,23,11,white,grey,1,2)
rect(111,68,11,7,white,grey,.9,1)
rect(102,59,79,9,purple,None,1,3)
rect(113,54,7,6,ink)
line(78,47,197,47,purple,1,[3,3])
rect(61,113,35,65,tan,foamEdge,.9,2)
rect(165,113,34,65,tan,foamEdge,.9,2)
poly([(35,177),(53,177),(61,138),(199,138),(207,177),(225,177)],None,rust,5,False)
mid(131,128,'SG90',9.1,ocean)
guide(34,72,[(106,64),(64,69)],'Horn',color=purple)
guide(194,83,[(119,72),(155,80),(188,80)],'Shaft')
mid(131,159,'Tape + blocks',9.3,ink)
mid(132,205,'Keep the full circle above the case clear.',8.9,grey,232,'R')
card(264,10,249,203,'BENCH INSTALL   /   USB ONLY',purple)
for i,(a,b) in enumerate([('4','Install BENCH'),('+','Start with PLUS'),('2','Check mode=bench-plus'),('0','Exit and unplug USB')]):
    marker(289,58+33*i,a,purple,10)
    txt(308,62+33*i,b,10.2,ink,'B')
line(280,177,498,177,rule,1)
mid(388,196,'Leave option 5 (AUTO) unused.',9.3,rust)
finish([
 ('Confirm that the exact servo is suitable.',
  'Use a positional SG90 with documented 3.3 V signal compatibility. A 90–180° listing cannot tell you the actual angle here. Check the maker’s pin order, 50 Hz support, pulse limits (page 15), supply voltage and stall current. Reject a continuous-rotation unit.'),
 ('Check the separate power equipment.',
  'Use a separate protected, regulated servo supply with a switch. Match the voltage. Its current rating must cover the servo’s peak draw, even if stalled. A matching breakout exposes the three labelled servo contacts. It must allow a separate signal and ground reference. If unsure, use paper.'),
 ('Install BENCH with only the page 9 logger circuit attached.',
  'After pages 10–11, connect USB with GPIO27 open. Choose 4, type +, enter the port, check bench-plus and type INSTALL. Press Enter for normal USB. Wait for “Image written and verified”. Tap EN. Run 2 as on page 10, check stillness and mode, exit with 0 and unplug.'),
 ('Fix the motor with all power off.',
  'Tape the case upright between secured foam blocks on a fixed board. Fit one short, matching arm (horn) onto the toothed shaft with its centre screw. Leave space all around the arm. Do not force the shaft. Secure the sensor flat away from motor vibration.')
], 'The horn is secure and unloaded. The case cannot tip. Sensor and leads cannot move into the horn’s path.',
   'No matching horn, screw, supply, confirmed pin order or 3.3 V signal rating? Leave the servo unplugged and use the paper version.')

intro('C   /   SERVO MOCK-UP     •     WIRING','Give the servo its own supply',
      'Signal tells the servo where to turn. Plus supplies power. Minus is the common ground. Identify contacts by function, never by colour. Leave the page 9 sensor wired.')
comp(13,13,182,78,'ESP32 + breadboard','USB powers the logger only',blue,ocean)
comp(327,13,182,197,'Servo breakout','Match the actual connector',lilac,purple)
comp(13,132,182,78,'Regulated servo supply','Protected • switched',cream,rust)
wire_row(195,327,57,'GPIO18','Signal','One signal',purple)
wire_row(195,327,177,'Minus / −','Ground / −','Power return',teal)
wire_row(195,327,199,'Plus / +','Power / +','Servo only',rust)
txt(183,82,'G5',10.4,teal,'B','r')
poly([(195,79),(219,79),(219,177)],None,teal,1.8,False)
circ(195,79,3,teal)
circ(219,177,3.5,teal)
txt(228,106,'Ground',9.6,teal,'B')
txt(228,119,'reference',9.6,teal,'B')
mid(103,111,'G5 is on strip G beside G4.',9.6,teal)
mid(418,98,'The only connections',9.3,ink)
mid(418,112,'to the ESP32 are',9.3,ink)
mid(418,126,'signal and ground.',9.3,ink)
finish([
 ('Check the empty supply output first.',
  'Leave the servo and board disconnected. With the switch off, secure insulated meter leads to the low-voltage output. Use black COM on minus and red V/Ω on plus. Select DC volts above the rated voltage. Switch on. Expect a positive reading in the servo’s stated range.'),
 ('Switch off and disconnect the meter.',
  'An unloaded reading cannot prove the supply will hold under load. Use only a documented matched supply. With both sources off, seat the servo plug in the breakout, matching signal, plus and minus exactly.'),
 ('Route power straight to the servo.',
  'Use the rated breakout to connect supply plus to servo plus and supply minus to servo ground. Keep motor current off the breadboard. Never connect servo plus to the ESP32, a GPIO or either breadboard strip. Never power the servo from 3V3 or USB on the board.'),
 ('Add the two reference and control leads.',
  'Connect a separate reference lead from the same supply minus to G5. Connect GPIO18 to servo signal. Secure slack away from the arm. Leave GPIO27 parked. Keep USB unplugged and the supply off until page 15.')
], 'Trace four paths by label. The servo and ESP32 share ground. Each has its own positive supply.',
   'Wrong polarity, shared positive, unlabelled lead or missing ground terminal? Keep both sources off. Do not improvise adapters.')

intro('C   /   SERVO MOCK-UP     •     UNLOADED','Make one stationary BENCH recording',
      'Use the unloaded horn first, with no paper under it. The sensor must stay still. Two deliberate jumper gestures are required. These times are instructions based on the firmware.')
card(10,10,503,203,'GPIO27   /   MOVE ONLY THE FREE END',purple)
for x,w,co,tag,note in [(27,88,blue,'Open','≥ 5 s'),(115,78,mint,'G4','2 s'),(193,113,blue,'Open','6 s'),(306,71,mint,'G4','2 s'),(377,118,blue,'Open','Keep still')]:
    rect(x,63,w,48,co,white,1.2,2)
    mid(x+w/2,82,tag,11,ink)
    mid(x+w/2,99,note,9.6,ink,font='R')
for x,t in [(193,'0 s'),(306,'6 s'),(377,'8 s'),(494,'≥ 30 s')]:
    line(x,115,x,125,purple,1.3)
    mid(x if x!=494 else 476,139,t,9.6,purple)
arrow(193,47,193,60,purple,1.4,5)
mid(193,43,'Start timer here',9.3,purple)
mid(439,46,'Not to scale',8.7,grey,font='R')
mid(105,138,'Before timer',9.4,grey)
line(26,150,497,150,rule,.9)
mid(260,171,'Centre may start near 2 s. The second removal requests the move.',10,ink)
mid(260,192,'A recording may finish even if the servo never moves.',9.3,grey,font='R')
finish([
 ('Fix the camera and clear the area.',
  'Aim down at the horn. Put a paper grid well below it for reference. Keep hands, hair and sleeves away from the horn. Close the app. Connect USB, then switch on the separate servo supply. Be ready to switch off immediately.'),
 ('Make the first gesture.',
  'After power-up, leave GPIO27 parked for at least 5 seconds. Put its free end into G4 for 2 seconds. Park it again. Start the timer on removal. Do not bump the sensor. The firmware checks stillness before asking the horn to centre.'),
 ('Make the second gesture only in BENCH.',
  'At 6 seconds on the timer, put the loose end into G4 for 2 seconds. Park it again at about 8 seconds. The firmware checks for a valid gesture between about 3 and 13 seconds. Film the brief movement. Keep still until at least 30 seconds from the first removal.'),
 ('Power down and review the video.',
  'Switch off servo power, then unplug USB. Mark the observed centre and moved tip positions on a paper copy of the grid. PLUS requests 1500 then 1700 microsecond pulses. MINUS uses 1300 for the second position. These values do not specify angles.')
], 'Two tip positions are visible. The move signal lasts about 0.8 s by design. Do not assume the horn stays there or returns.',
   'Buzzing, binding, heat, a loose case or a reset? Switch off immediately, unplug and stop. Safety comes before finishing a recording.')

intro('C   /   SERVO MOCK-UP     •     FINAL FIT','Show how the tip clears the flap',
      'Work with both sources off. Keep the real parachute away. Use the two positions observed on page 15. The arm moves over the paper with a gap. It carries no load.')
card(10,10,250,203,'TOP VIEW   /   ALIGN THE CORNER',purple)
rect(33,75,107,86,blue,ocean,1,2)
rect(27,80,12,76,lagoon,teal,.7,1)
mid(78,123,'Paper flap',9.4,ocean)
line(193,81,129,81,purple,7)
circ(129,81,3.5,purple)
line(193,81,133,54,teal,6,[3,5])
circ(133,54,3,teal)
circ(193,81,9,purple)
circ(193,81,4,white)
guide(43,57,[(133,54),(117,54)],'Clear tip',color=teal)
guide(157,135,[(130,81),(154,126)],'Centre tip',color=purple)
mid(135,190,'Example only   •   Your turn may differ.',9.1,grey,font='R')
card(271,10,242,203,'SIDE VIEW   /   LEAVE A GAP',purple)
rect(281,172,220,13,sand,foamEdge,1,2)
rect(291,134,101,38,tan,foamEdge,1,2)
rect(289,129,104,5,blue,ocean,.9,1)
rect(424,96,55,76,blue,ocean,1.2,3)
rect(433,85,17,11,white,grey,.8,1)
rect(376,76,78,9,purple,None,1,3)
rect(438,70,6,6,ink)
arrow(385,106,385,89,teal,1.4,5)
arrow(385,107,385,124,teal,1.4,5)
mid(341,109,'Air gap',9.6,teal)
mid(339,153,'Fixed foam',9.4,rust)
mid(452,138,'Servo',9.4,ocean)
mid(408,60,'Horn',9.5,purple)
mid(391,201,'Paper stays below the moving arm.',9.1,grey,font='R')
finish([
 ('Match the paper to your measured swing.',
  'Use the paper pointer on the grid copy. Slide the drawing and hinged cover until one free corner is just under the centred tip and clear at the other position. Mirror the paper layout if needed. Leave the horn alone.'),
 ('Fit the card with power disconnected.',
  'Tape the card to the fixed base. If needed, use secured foam scraps beneath it. Leave a visible air gap under the horn over its entire path. Keep the hinge far away. If a paper edge could catch, use the hand version instead.'),
 ('Repeat page 15 once, then switch off.',
  'Repeat the two gestures with the case fixed and the air gap intact. Film the overlap and clear position. Keep hands out until both sources are off. Lift the flap manually only if the tip remains clear. If it moves back, use the paper pointer for the reveal. The sensor cannot confirm an opening.'),
 ('Read the record and restore LOGGER.',
  'With both sources off, disconnect the entire servo setup including GPIO18 and G5. Use USB only. Export with 3 as on page 11. For each commanded run, find BenchCommand and a time in bench_command_us in Summary.csv. The release_command_us field stays blank. Reinstall LOGGER with 1.')
], 'Use the video for physical movement and the CSV for the command. Neither proves a real parachute would open.',
   'No clear position or no command? Record what happened. Leave the rig disconnected, use page 12 and keep every trial passive.')


# D. Troubleshooting and references
intro('D   /   HELP     •     KEEP WITH THE KIT','Find the fault without guessing',
      'Start with the symptom in the left column. Stop if any label, voltage or instruction is unclear. The paper model and video need no functioning electronics.')
rect(0,0,M,31,navy,None,1,6)
rect(0,25,M,6,navy)
txt(13,20,'WHAT YOU SEE',9,white,'B')
txt(148,20,'WHAT TO DO NEXT',9,white,'B')
for i,(symptom,tip) in enumerate([
    ('No COM port','Try a known USB data cable and a direct PC port. Check the exact USB bridge driver. Ask school IT if a driver is needed.'),
    ('Cannot connect','Close serial apps. Retry with S for slow USB. For M, hold BOOT, tap EN, release BOOT, then press Enter when prompted.'),
    ('STOP … SENSOR','Unplug. Check 3V3, GND and AD0 to G, SDA to 21, SCL to 22. Check the sensor is a supported module at 0x68. Then retry with EN.'),
    ('FULL or PARTIAL','Export with 3. Keep two copies. A partial file cannot restore missing rows. Never erase first. Use video if the log is full.'),
    ('No servo movement','Switch off. Check for NotStill or Cancelled in the export. Follow pages 13–15 only if all checks pass. Never try AUTO as a fix.')
]):
    y=32+i*38
    if i%2==0:rect(1,y,M-2,38,'#F3F7F8')
    txt(13,y+22,symptom,9.9,ink,'B',limit=129)
    para(148,y+14,tip,364,9.1,12,body,maxlines=2)
ox=oy=0
txt(L,404,'Protect your records',13,ink,'B')
para(L,423,'Menu 6 backs up before offering to erase. Press Enter to keep the logs. CLEAR ALL permanently clears the log area and restarts numbering. File each batch under a unique date and trial name. Use menu 3 for routine exports.',M,10.5,14.4,maxlines=3)
txt(L,489,'Check the original instructions offline',13,ink,'B')
para(L,508,'Open SkyDrop-Field-Guide.pdf and SkyDrop-Wiring.pdf in the kit. For this build, leave the battery option unused. The original source is in source/. These links are optional references for when you are online.',M,10.5,14.4,maxlines=3)
repo='https://github.com/Gigiutis/skydrop-esp32/blob/v1.0.0/'
refs=[
    ('SkyDrop v1.0.0  /  README',repo+'README.md'),
    ('BENCH state checks  /  flight.rs',repo+'src/flight.rs'),
    ('Board outputs  /  main.rs',repo+'board/src/main.rs'),
    ('CSV columns  /  export.rs',repo+'desk/src/export.rs'),
    ('NASA JPL  /  Parachute design','https://www.jpl.nasa.gov/edu/resources/lesson-plan/parachute-design/'),
    ('Espressif  /  Reference DevKitC','https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html#power-supply-options'),
    ('SparkFun  /  Breadboard strips','https://learn.sparkfun.com/tutorials/how-to-use-a-breadboard/anatomy-of-a-breadboard'),
    ('InvenSense  /  MPU-6050','https://cdn.sparkfun.com/assets/a/4/6/8/e/MPU_6050.pdf'),
    ('Fluke  /  Continuity','https://www.fluke.com/en-gb/learn/blog/digital-multimeters/how-to-test-for-continuity'),
    ('Fluke  /  DC voltage','https://www.fluke.com/en-us/learn/blog/digital-multimeters/how-to-measure-dc-voltage-with-a-digital-multimeter'),
    ('Adafruit  /  Servo power','https://learn.adafruit.com/using-servos-with-circuitpython/hardware'),
    ('TowerPro  /  SG90 example','https://towerpro.com.tw/product/sg90-analog/'),
    ('US CPSC  /  Loose cell hazards','https://www.cpsc.gov/Newsroom/News-Releases/2021/CPSC-Issues-Consumer-Safety-Warning-Serious-Injury-or-Death-Can-Occur-if-Lithium-Ion-Battery-Cells-Are-Separated-from-Battery-Packs-and-Used-to-Power-Devices?language=en'),
    ('Windows prompts  /  main.rs',repo+'desk/src/main.rs')
]
for i,(label,url) in enumerate(refs):
    x=L+266*(i%2)
    y=560+(i//2)*20
    w=fm.stringWidth(label,'B',9.6)
    txt(x,y,label,9.6,ocean,'B',limit=254)
    line(x,y+2,x+w,y+2,ocean,.48)
    c.linkURL(url,(x,H-y-4,x+w,H-y+11),relative=0,thickness=0)
rect(L,709,M,71,cream,None,1,6)
txt(L+12,728,'WHAT STILL NEEDS PHYSICAL CHECKING',9.1,rust,'B')
para(L+12,746,'These are functional illustrations and example sizes. Fit, knots, electrical compatibility, power under load, timing, sensor readings, servo travel and canopy opening have not been verified on your parts. Keep every drop passive and teacher-approved.',M-24,9.8,12.6,rust,maxlines=3)
c.showPage()

if issues:
    raise RuntimeError(issues)
assert page == N
c.save()
