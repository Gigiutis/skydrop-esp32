"""SkyDrop power supplement. Recreate with Python 3.10+, ReportLab 4.4.10
and Inter_400Regular.ttf + Inter_700Bold.ttf in one folder.
    python render_power.py FONT_DIR [OUTPUT.pdf]
The kit already includes the rendered PDF and source/docs/Inter-OFL.txt.
All diagrams show functions only. No wiring diagrams or external images.
"""
from pathlib import Path
import sys
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

for key, f in [('R','Inter_400Regular.ttf'),('B','Inter_700Bold.ttf')]:
    fm.registerFont(TTFont(key, str(Path(sys.argv[1])/f)))
W, H = 595.28, 841.89
L, M = 36, 523
N = 2
c=Canvas(sys.argv[2] if len(sys.argv)>2 else 'SkyDrop-Power-Options.pdf',
         pagesize=(W,H), pageCompression=1, invariant=1, initialFontName="R")
c.setAuthor('SkyDrop physics expo project')
c.setTitle('SkyDrop | Power options for the tabletop • v1.0.0-docs.2')
c.setSubject('A comparison of two unverified servo supplies for a stationary school display')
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


def txt(x,y,t,size=10,color=body,font='R',align='l',limit=None):
    width=fm.stringWidth(t,font,size)
    a=x-{'l':0,'r':1,'c':.5}[align]*width
    if limit and width>limit+.3: issues.append((page,'width',t,round(width,1),limit))
    if ox+a<L-2 or ox+a+width>W-L+2:
        issues.append((page,'margin',t,round(ox+a,1),round(ox+a+width,1)))
    if y<18 or y>H-20: issues.append((page,'y',t,y))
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


def cap_icon(x,y,scale=1):
    def p(a,b):return (x+a*scale,y+b*scale)
    for a in (0,10,20,30):line(*p(a,12),*p(15,24),ink,.9*scale)
    curve(p(0,12),[(*p(2,-4),*p(28,-4),*p(30,12)),
                   (*p(27,9),*p(23,9),*p(20,12)),
                   (*p(17,9),*p(13,9),*p(10,12)),
                   (*p(7,9),*p(3,9),*p(0,12))],None,0,teal)
    rect(*p(12,22),6*scale,5*scale,orange,None,1,1)




def header(title,section):
    global page
    page+=1
    c.bookmarkPage(f'P{page}')
    c.addOutlineEntry(title,f'P{page}')
    cap_icon(L,20,.9)
    txt(L+35,38,'SkyDrop',15,ink,'B')
    txt(L+M,37,section,9.4,teal,'B','r')
    line(L,54,L+M,54,teal,1.6)
    txt(L,89,title,25,ink,'B',limit=M)
    line(L,793,L+M,793,rule,.85)
    txt(L,812,'SkyDrop   /   v1.0.0-docs.2     •     Power options     /     Teacher-supervised school display',8.6,grey)
    txt(L+M,812,f'{page:02d}   /   {N:02d}',9.4,teal,'B','r')


def holder(x,y):
    # Cutaway of a closed holder, no terminals or connection details.
    rect(x+4,y+4,147,84,rule,None,1,9)
    rect(x,y,147,84,navy,None,1,9)
    rect(x+9,y+8,129,68,'#476271',None,1,5)
    for i in range(3):
        v=y+11+22*i
        rect(x+14,v,119,18,white,ink,.8,6)
        rect(x+20,v,22,18,gold,None,1,2)
        rect(x+105,v,17,18,amber,None,1,1)
        mid(x+74,v+12.5,'AAA',9.7,ink)
    for a in [5,142]:
        for b in [8,76]:circ(x+a,y+b,1.3,rule)


def commercial(x,y):
    # Sealed commercial product, no illustration of internal cells.
    rect(x+4,y+4,155,84,rule,None,1,10)
    rect(x,y,155,84,navy,None,1,10)
    rect(x+7,y+7,141,70,blue,None,1,6)
    poly([(x+18,y+28),(x+36,y+20),(x+54,y+28),(x+51,y+48),
          (x+45,y+57),(x+36,y+64),(x+27,y+57),(x+21,y+48)],teal,None)
    rect(x+28,y+39,16,12,white,None,1,2)
    curve((x+31,y+40),[(x+30,y+30,x+42,y+30,x+41,y+40)],white,2.4)
    txt(x+64,y+35,'SEALED',10.6,ink,'B')
    txt(x+64,y+50,'SUPPLY',10.6,ink,'B')
    for j in range(4):rect(x+64+j*14,y+58,10,3,teal,None,1,.8)


def boost(x,y):
    # Recognition sketch, deliberately without connector pin assignments.
    rect(x+3,y+3,124,60,rule,None,1,6)
    rect(x,y,124,60,ocean,ink,1,6)
    for a in (x+6,x+118):
        for b in (y+7,y+53):circ(a,b,2,tan,ink,.5)
    rect(x-6,y+18,28,24,pale,grey,.9,4)
    rect(x-5,y+22,8,16,ink,None,1,3)
    rect(x+34,y+12,35,36,navy,None,1,4)
    circ(x+51.5,y+30,13,grey,rule,1)
    for r in (6,9):circ(x+51.5,y+30,r,None,foam,1.2)
    rect(x+80,y+9,28,25,blue,ink,.8,2)
    circ(x+94,y+21,7,gold,foamEdge,.9)
    line(x+90,y+25,x+98,y+17,ink,1.1)
    rect(x+81,y+40,25,12,navy,None,1,1)
    for x0 in (85,92,99):
        for y0 in (37,52):rect(x+x0,y+y0,3,3,white)


def capacitor(x,y):
    # Typical polarised radial can. Body markings vary between products.
    line(x+19,y+80,x+19,y+100,grey,2.4)
    line(x+48,y+80,x+48,y+100,grey,2.4)
    rect(x,y,68,85,navy,ink,1,8)
    rect(x+53,y+3,10,79,lagoon,None,1,2)
    for b in (18,32,46,60,74):line(x+56,y+b,x+60,y+b,ink,1.3)
    style(pale,grey,.8)
    c.ellipse(*xy(x+2,y+9),*xy(x+66,y-3),fill=1,stroke=1)
    line(x+23,y+2,x+45,y+5,grey,.8)
    line(x+23,y+5,x+45,y+2,grey,.8)
    mid(x+27,y+40,'470 µF',10.3,white)
    mid(x+27,y+57,'25 V',10.3,white)


header('Two power options for the tabletop','01   /   COMPARE     •     BOTH UNVERIFIED')
rect(L,106,M,68,mint,None,1,8)
txt(50,127,'The school drop needs no battery.',12.3,teal,'B')
para(50,145,'Use the lightweight, passive model and video with teacher approval. Both proposals are only for the optional SG90 servo, a small motor that turns an arm in a fixed tabletop display.',495,10.5,14,ink,maxlines=2)
txt(L,196,'Volts (V)',10.6,ink,'B')
txt(86,196,'measure electrical push.',10.6)
txt(226,196,'Amps (A)',10.6,ink,'B')
txt(282,196,'measure how much current flows.',10.6)

def compare(x,title,subtitle,fill,colour,draw,rows):
    w=254
    rect(x,211,w,417,white,rule,.85,8)
    rect(x+1,212,w-2,161,fill,None,1,7)
    rect(x+1,360,w-2,13,fill)
    mid(x+127,236,title,13.8,colour,241)
    mid(x+127,253,subtitle,9.6,ink,238,'R')
    draw(x+(53 if draw==holder else 49),267)
    for i,((key,s),y) in enumerate(zip(rows,[394,475,556])):
        if i:line(x+13,y-16,x+w-13,y-16,rule,.65)
        txt(x+13,y,key,10.6,colour,'B')
        para(x+13,y+16,s,w-26,10.05,13.2,body,maxlines=4)


compare(36,'3 × alkaline AAA','Matching cells in a proper holder',cream,rust,holder,[
    ('What the label means','In a proper three-cell series holder, the voltages add. Three matching 1.5 V alkaline AAAs give a nominal (label) value of 4.5 V.'),
    ('What could go wrong','The holder cannot keep the voltage steady. It falls as cells run down and can dip when the motor starts. The servo may stop or twitch.'),
    ('What to decide','4.5 V is already below the 4.8 V example on page 2. The proposed MT3608 could raise voltage, but the cells may still struggle to supply the motor.')
])
compare(305,'Protected 18650 supply','Complete, factory-enclosed unit',blue,ocean,commercial,[
    ('What the label means','Look for a commercial unit with built-in protection and regulated output. Regulation keeps the output near a stated voltage.'),
    ('What could go wrong','Protection can cut power if the motor draws too much current. Some units also switch off when a device draws very little at rest.'),
    ('What to decide','Only consider a unit rated for your exact servo. Check voltage, peak current and plug. A USB socket alone cannot confirm compatibility.')
])
rect(L,641,M,86,cream,None,1,8)
txt(50,662,'Leave the two green cells disconnected.',12.1,rust,'B')
para(50,681,'The markings you reported indicate 3.7 V rechargeable lithium-ion cells in the 18650 size. Their protection, condition and safe current are unknown. Keep them separate, away from metal. Do not use or charge them. The sealed product above is a different item.',495,10.4,14,ink,maxlines=3)
txt(L,751,'Without a verified supply',11.2,teal,'B')
para(L,769,'Use the paper arm on page 12 of SkyDrop-Illustrated-Assembly.pdf. It works without power.',M,10.6,14,body,maxlines=1)
c.showPage()


header('What the two spare parts do','02   /   UNDERSTAND     •     NO WIRING NEEDED')
para(L,112,'Leave both parts disconnected. The drawings show typical shapes only. A USB-C socket tells you the plug shape. It cannot tell you the board’s function or safe voltage.',M,10.9,14.5,grey,maxlines=2)
rect(L,147,M,143,pale,None,1,8)
boost(60,179)
mid(121,265,'Boost only',10.5,ocean)
txt(211,171,'MT3608 voltage converter',13.2,ink,'B')
para(211,191,'A boost converter raises voltage. It cannot bring a higher voltage down to a safe lower one. Raising the voltage also asks more current from the batteries for the same output current.',334,10.4,13.9,body,maxlines=4)
para(211,249,'It may overheat or deliver too little current. It offers no substitute for battery protection. Leave it out of the regulated option.',334,10.4,13.9,body,maxlines=3)

rect(L,300,M,157,pale,None,1,8)
capacitor(87,323)
mid(121,442,'Example markings',9.5,grey)
txt(211,325,'470 µF, 25 V capacitor',13.2,ink,'B')
para(211,345,'A capacitor stores a little electrical charge. It can smooth a very short dip. It cannot keep a weak supply running. 470 µF (microfarads) tells you how much charge it stores per volt.',334,10.4,13.9,body,maxlines=4)
para(211,405,'25 V is the part’s voltage limit. It says nothing about the safe servo voltage. On a polarised part, plus and minus matter. Reversing it can cause damage or venting.',334,10.4,13.9,body,maxlines=4)

txt(L,486,'How to read a supply label',15.5,ink,'B')
for n,(head,detail) in enumerate([
    ('Voltage','Match the full output range to the exact SG90 manual. TowerPro lists 4.8 V for its SG90 Analog. That alone cannot confirm compatibility with a 5 V supply.'),
    ('Current','Check both steady current and the brief maximum (peak) the supply can deliver. A motor may draw much more at start-up or if it stalls (cannot turn). Never block it to test this.'),
    ('Fit and load','Confirm plug and polarity (plus and minus). A meter reading at rest can miss a brief dip. Battery capacity (mAh) cannot prove peak current. Use paper if power under load is uncertain.')
]):
    y=513+48*n
    marker(46,y-4,n+1,teal,9)
    txt(62,y,head,10.3,teal,'B',limit=85)
    para(147,y,detail,411,10.1,13,body,maxlines=3)
rect(L,655,M,65,mint,None,1,7)
txt(49,675,'If any rating is missing, keep the motor off.',11.6,teal,'B')
para(49,693,'Keep the ESP32 logger on USB alone. Never feed it from USB and a battery together or power the servo through it. Neither proposal has been tested with your hardware.',497,10.2,13.5,ink,maxlines=2)
txt(L,740,'Optional references   /   Open online',9.6,grey,'B')
links = [["Energizer  /  AAA alkaline","https://energizer.com/apac/hongkong/wp-content/uploads/sites/26/2024/05/e92-1119_AAA.pdf"],["US CPSC  /  Loose 18650s","https://www.cpsc.gov/Newsroom/News-Releases/2021/CPSC-Issues-Consumer-Safety-Warning-Serious-Injury-or-Death-Can-Occur-if-Lithium-Ion-Battery-Cells-Are-Separated-from-Battery-Packs-and-Used-to-Power-Devices"],["TowerPro  /  SG90 Analog","https://towerpro.com.tw/product/sg90-analog/"],["AeroSemi  /  MT3608","https://ullisroboterseite.de/undsonst-boards/MT3608-AEROSEMI.pdf"],["Nichicon  /  Capacitors","https://www.nichicon.co.jp/english/series_items/catalog_pdf/e-al_guide.pdf"],["Adafruit  /  Servo demand","https://learn.adafruit.com/adafruit-arduino-lesson-14-servo-motors/if-the-servo-misbehaves"]]
for i,(label,url) in enumerate(links):
    x=L+176*(i%3)
    y=758+18*(i//3)
    w=fm.stringWidth(label,'B',9.05)
    txt(x,y,label,9.05,ocean,'B',limit=166)
    line(x,y+2,x+w,y+2,ocean,.5)
    c.linkURL(url,(x,H-y-4,x+w,H-y+11),relative=0,thickness=0)
c.showPage()

if issues or page != N:
    raise RuntimeError((page,issues))
c.save()
