"""Recreate the print masters with ReportLab 4.4.10 and the Inter TTF files.

python docs/render.py /path/to/inter
The folder supplies Inter_400Regular.ttf and Inter_700Bold.ttf (see Inter-OFL.txt).
This developer-only step is unnecessary for opening the PDFs or using the kit.
"""
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
FONT_DIR = Path(sys.argv[1])
for face, filename in [("Inter", "Inter_400Regular.ttf"), ("Bold", "Inter_700Bold.ttf")]:
    metrics.registerFont(TTFont(face, str(FONT_DIR / filename)))
W, H = A4
X, R = 40, W-40
WIDTH = R-X
INK, BODY, GREY = "#102D41", "#243F50", "#466072"
TEAL, MINT, ICE = "#006C67", "#E1F4EF", "#EEF4F8"
RUST, CREAM, RULE, WHITE = "#93411B", "#FFF1E1", "#BDCFD5", "#FFFFFF"
URL = "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html"
REPO = "https://github.com/Gigiutis/skydrop-esp32/releases/tag/v1.0.0"


def start(filename, title):
    global c
    c = Canvas(str(HERE / filename), pagesize=A4, pageCompression=1, invariant=1)
    c.setTitle("SkyDrop 1.0.0 | " + title)
    c.setAuthor("SkyDrop physics expo project")
    c.setSubject("Teacher-supervised passive school-model trials | Classic ESP32")


def line(x, y, xx, yy, col=RULE, thick=0.8):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(thick)
    c.line(x, H-y, xx, H-yy)


def box(x, y, w, h, col, radius=0):
    c.setFillColor(HexColor(col))
    c.roundRect(x, H-y-h, w, h, radius, stroke=0, fill=1)


def dot(x, y, r, fill, edge=None):
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(HexColor(edge or fill))
    c.setLineWidth(1.3)
    c.circle(x, H-y, r, stroke=1 if edge else 0, fill=1)


def txt(x, y, s, size=11, col=BODY, face="Inter", align="left", limit=None):
    width = metrics.stringWidth(s, face, size)
    if limit is not None:
        assert width <= limit + .2, (s, width, limit)
    left = x - width * {"left": 0, "center": .5, "right": 1}[align]
    assert left >= X-2 and left+width <= R+2, (s, left, width, "margin")
    c.setFillColor(HexColor(col))
    c.setFont(face, size)
    c.drawString(left, H-y, s)


def paragraph(x, y, s, w=WIDTH, size=11, lead=16, col=BODY, face="Inter", lines=4):
    rows = []
    buf = ""
    for word in s.split():
        candidate = (buf + " " + word).strip()
        if metrics.stringWidth(candidate, face, size) > w and buf:
            rows.append(buf)
            buf = word
        else:
            buf = candidate
    rows.append(buf)
    assert len(rows) <= lines, (s, len(rows), lines)
    for i, row in enumerate(rows):
        txt(x, y+i*lead, row, size, col, face, limit=w)
    return y + len(rows)*lead


def canopy(x, y):
    p = c.beginPath()
    p.moveTo(x, H-y-14)
    p.curveTo(x+1,H-y-3,x+9,H-y,x+17,H-y)
    p.curveTo(x+25,H-y,x+33,H-y-3,x+34,H-y-14)
    for a in (34, 23, 11):
        b = {34:23,23:11,11:0}[a]
        p.curveTo(x+a-3,H-y-10,x+b+3,H-y-10,x+b,H-y-14)
    p.close()
    c.setFillColor(HexColor(TEAL))
    c.drawPath(p, fill=1, stroke=0)
    for a in (0, 11, 23, 34):
        line(x+a, y+14, x+17, y+27, INK, .85)
    box(x+14, y+25, 6, 5, RUST, 1)


def header(section, title, sub, page, total=4):
    canopy(X, 27)
    txt(X+43, 48, "SkyDrop", 17, INK, "Bold")
    txt(R, 46, section.upper() + "   /   CLASSIC ESP32", 9, TEAL, "Bold", "right")
    line(X, 67, R, 67, INK, 1.2)
    txt(X, 109, title, 30, INK, "Bold")
    paragraph(X, 135, sub, size=11.4, lead=16, lines=2, col=GREY)
    line(X, 791, R, 791)
    txt(X, 811, "SkyDrop   /   v1.0.0     •     Teacher-supervised school model only", 9, GREY)
    txt(R, 811, f"{page:02d}   /   {total:02d}", 9, TEAL, "Bold", "right")
    c.linkURL(REPO, (X, H-57, X+121, H-24), relative=0, thickness=0)


def step(y, n, title, body, lines=3):
    dot(X+12, y-5, 12, TEAL)
    txt(X+12, y-1.5, str(n), 10.6, WHITE, "Bold", "center")
    txt(X+37, y, title, 13.1, INK, "Bold")
    paragraph(X+37, y+20, body, WIDTH-37, lines=lines)


def note(y, h, title, body, alert=False):
    tag, bg = (RUST, CREAM) if alert else (TEAL, MINT)
    box(X, y, WIDTH, h, bg, 6)
    box(X, y+6, 3, h-12, tag)
    txt(X+15, y+22, title, 11.8, tag, "Bold")
    bottom = paragraph(X+15, y+41, body, WIDTH-30, 10.6, 15, lines=6)
    assert bottom-15 <= y+h-10, (title, bottom, y+h)


def label(y, s):
    txt(X, y, s.upper(), 9.6, TEAL, "Bold")


def pair(y, title, body, width=144, lines=2):
    line(X, y-14, R, y-14)
    txt(X, y+2, title, 10.1, INK, "Bold", limit=width-7)
    paragraph(X+width, y+2, body, WIDTH-width, 10.4, 14.4, lines=lines)


def setup():
    header("Field guide", "Set up the logger",
           "For lightweight models with passive recovery and teacher supervision only. The physical board, sensor, power and timing have not been verified.", 1)
    note(171, 84, "Before you connect anything",
         "Use a dedicated, unencrypted classic ESP32 with a 40 MHz crystal and recognized 4, 8 or 16 MiB flash. Installation replaces the program and partition table. Stop if the exact board or its pin labels are uncertain.", True)
    step(282, 1, "Extract the complete Windows x64 kit",
         "Choose Extract All into a writable folder. Keep SkyDrop.exe beside the firmware folder. Open the app, type 7 and press Enter. Look for five OK lines. If any check fails, extract a fresh copy of the whole kit.")
    step(380, 2, "Wire the sensor with the power off",
         "Use SkyDrop-Wiring.pdf. Keep GPIO27 open. Disconnect the battery, converter and servo. Use only a USB data cable. In Device Manager > Ports, find the COM number that appears when you plug the board in.")
    step(478, 3, "Choose 1 to install LOGGER",
         "Close other serial programs. Enter your COM number, confirm the board and type INSTALL. Press Enter for normal USB. Wait for “Image written and verified”. Release BOOT and tap EN once.")
    step(576, 4, "Choose 2 to check the sensor",
         "Enter the same port and tap EN when prompted. Keep the board still. Look for IDLE, mode=logger, mg near 1000, still=true and grounded=false. If you see STOP or a sensor error, disconnect power and check the wiring.")
    note(663, 105, "No board yet? Try the sample first",
         "Close the app with 0. Drag Example/Synthetic-backup.bin onto SkyDrop.exe and press Enter when finished. Open the new Exports batch. Expect two saved runs of 2,400 rows each and one incomplete run of 500 rows. All three are simulated. Keep them separate from your measurements.")
    c.showPage()


def record():
    header("Field guide", "Make a tabletop recording",
           "Keep the model on the table for this check. The logger records without driving a servo. Use USB power only for the tabletop test.", 2)
    label(187, "One recording per reset   /   GPIO27 jumper")
    columns = [(0, "5 s or more", "Leave open"), (1, "2 s", "Connect to GND"),
               (2, "4 s", "Remove and hold still"), (3, "30 s or more", "Keep power on")]
    for i, timing, action in columns:
        x = X + i*(WIDTH/4)
        box(x, 201, WIDTH/4-2, 68, MINT if i != 1 else ICE, 4)
        txt(x+WIDTH/8-1, 227, timing, 13.4, INK, "Bold", "center")
        txt(x+WIDTH/8-1, 248, action, 9.3, TEAL, "Bold", "center", WIDTH/4-7)
    paragraph(X, 292, "Count the 30 seconds from jumper removal. The first 4 seconds of stillness are part of that wait. Leave GPIO27 open. Do not press EN, unplug or start a USB export during recording.", size=10.9, lines=3)
    step(367, 1, "Check that the run survived a restart",
         "After the wait, reconnect USB. Choose 3 to export all runs as shown on page 3. Confirm a new Saved row and open its CSV. Keep the backup. If the run is missing, partial or damaged, investigate on the table.")
    step(467, 2, "Keep the classroom trial passive",
         "Get teacher approval for the model, release point and clear, soft landing area. Use an open passive parachute that works with all electronics off. Keep people, animals and valuables outside the drop area. Never drop a model with a cable attached.", lines=4)
    step(578, 3, "Record what you can actually observe",
         "Use fixed video to identify release and first contact. Use the same method for each trial. Record every attempt on page 4. If portable power or electronics are uncertain, leave them off the model and use video alone.", lines=4)
    note(667, 103, "The other images are optional",
         "Options 4 and 5 are the existing BENCH and AUTO variants. Leave them unused for passive trials. Keep any servo checks on a restrained bench with a teacher, starting unloaded. A software command cannot confirm a latch moved or a canopy opened. Never rely on powered recovery.", True)
    c.showPage()


def export():
    header("Field guide", "Save and read your data",
           "Wait for recording to finish. With power off, remove the jumper, battery, converter and servo. Reconnect only the USB data cable.", 3)
    step(191, 1, "Choose 3 to save all runs",
         "Enter the COM number, then press Enter for normal USB. Keep the cable connected until “Saved and checked” appears. Each export creates a new Exports/Batch-... folder beside the app.")
    step(286, 2, "Keep the entire batch together",
         "Read Summary.csv first. Match the batch and log_id to your notes. Open Run-001.csv or the matching run. Keep SkyDrop-backup.bin. To recover another copy, drag the backup onto SkyDrop.exe.")
    label(374, "Reading a run   /   use a comma as the CSV separator")
    pair(403, "time_us", "Time since recording began, in microseconds. Divide by 1,000,000 for seconds. Use actual timestamps for plots.")
    pair(449, "magnitude_g", "A still, supported sensor should read about 1 g. Columns ending in _deg_s show rotation rate in degrees per second.")
    pair(495, "data_fault / timing_gap", "Blank measurements are missing, never zero. Flag gaps and accel_clip or gyro_clip before comparing peaks.")
    pair(541, "detection_us", "The software saw a low-g pattern. Use video to identify actual release, opening and first contact. Command fields only describe software.")
    pair(587, "Incomplete / Damaged", "Only intact pages are exported. Keep -PARTIAL files and record the failed attempt. Saved describes storage, not measurement quality.")
    note(629, 83, "Protect the originals",
         "Option 6 backs up all 48 slots. Press Enter to keep the runs. Save a second copy of the entire batch first. Typing CLEAR ALL permanently erases every on-board run. The next run is 001, so keep the batch name with each run ID.", True)
    paragraph(X, 734, "USB trouble? Close other serial apps. Check the cable, port and bridge driver. Retry with S for slow USB or M for manual BOOT and follow the prompt. Never erase to fix a connection.", size=10.4, lead=15, lines=3)
    c.showPage()


def worksheet():
    header("Trial record", "Passive parachute trials",
           "Print one sheet per set of conditions. A video-only trial is valid. Keep failed attempts and mark missing observations clearly.", 4)
    for y, fields in [(194, [("Date", 0, 158), ("Group", 183, 338), ("Teacher", 362, WIDTH)]),
                      (233, [("Mass (g)", 0, 158), ("Height (m)", 183, 338), ("Video (fps)", 362, WIDTH)]),
                      (272, [("Release method", 0, WIDTH)])]:
        for key, a, b in fields:
            txt(X+a, y, key, 10.5, INK, "Bold")
            line(X+a+metrics.stringWidth(key, "Bold", 10.5)+8, y+1, X+b, y+1, GREY)
    xs = [X, X+33, X+163, X+242, X+322, X+382, R]
    top = 304
    box(X, top, WIDTH, 40, INK, 3)
    for i, (a,b) in enumerate([("No.", ""), ("Setup / batch", "and run ID"), ("Release", "frame"),
                               ("Contact", "frame"), ("Time", "(s)"), ("Observation", "or failure")]):
        mid = (xs[i]+xs[i+1])/2
        txt(mid, top+(24 if not b else 17), a, 9.4, WHITE, "Bold", "center")
        if b:
            txt(mid, top+30, b, 9.4, WHITE, "Bold", "center")
    for i in range(7):
        y = top+40+i*35
        if i%2 == 0:
            box(X, y, WIDTH, 35, ICE)
        txt(X+16.5, y+22, str(i+1), 10, GREY, "Bold", "center")
        line(X, y+35, R, y+35)
    for x in xs:
        line(x, top+40, x, top+40+7*35)
    note(610, 88, "From video to average descent speed",
         "For constant-rate video, elapsed seconds = (first contact frame - release frame) / frames per second. Divide height in metres by elapsed seconds to find average speed in m/s. This does not measure terminal speed.")
    paragraph(X, 725, "What changed? Note unclear frames, wind or other sources of uncertainty.", size=10.4, lines=2)
    line(X, 745, R, 745, GREY)
    line(X, 770, R, 770, GREY)
    c.showPage()


def wiring():
    header("Wiring sheet", "Logger wiring",
           "Power off before changing any wire. Match printed pin labels on your board. This diagram groups signals by function and does not show physical pin positions.", 1, 1)
    box(X, 175, WIDTH, 260, ICE, 7)
    a, b = X+16, R-16
    left, right = a+127, b-127
    box(a, 192, 127, 220, WHITE, 6)
    box(right, 192, 127, 220, WHITE, 6)
    txt(a+63.5, 215, "Classic ESP32", 12.2, INK, "Bold", "center")
    txt(right+63.5, 215, "GY-521", 12.2, INK, "Bold", "center")
    txt(a+63.5, 232, "Development board", 9.3, GREY, "Inter", "center")
    txt(right+63.5, 232, "MPU-6050 sensor", 9.3, GREY, "Inter", "center")
    for y, src, dst, name, color in [
        (258,"3V3","VCC","3.3 V supply", RUST),
        (293,"GND","GND","Common return", INK),
        (363,"GPIO21","SDA","I2C data", TEAL),
        (395,"GPIO22","SCL","I2C clock", "#4C5196")]:
        txt(left-14, y+4, src, 11.1, color, "Bold", "right")
        txt(right+14, y+4, dst, 11.1, color, "Bold")
        line(left, y, right, y, color, 1.6)
        dot(left, y, 3.3, color)
        dot(right, y, 3.3, color)
        txt(W/2, y-6, name, 9.3, color, "Bold", "center")
    split = right-35
    dot(split, 293, 3, INK)
    line(split, 293, split, 326, INK, 1.6)
    line(split, 326, right, 326, INK, 1.6)
    dot(right, 326, 3.3, INK)
    txt(right+14, 330, "AD0", 11.1, INK, "Bold")
    txt(split-9, 330, "Tie to GND for address 0x68", 9.6, INK, "Inter", "right")
    label(465, "Removable jumper   /   on the ESP32")
    box(X, 478, WIDTH, 54, MINT, 5)
    txt(X+15, 509, "GPIO27", 11.5, INK, "Bold")
    j = X+112
    line(X+70, 505, j, 505, INK, 1.5)
    line(j, 505, j+31, 489, INK, 1.5)
    dot(j, 505, 3.3, WHITE, INK)
    line(j+36, 505, j+74, 505, INK, 1.5)
    dot(j+36, 505, 3.3, WHITE, INK)
    txt(j+81, 509, "GND", 11.5, INK, "Bold")
    paragraph(X+260, 501, "Normally open. Connect only for the start gesture on page 2 of the field guide.", 240, 10, 14, lines=2)
    pair(568, "USB bench check", "Use the USB data cable as the only power source. Leave GPIO18 and the sensor’s XDA, XCL and INT pins disconnected.", 134)
    pair(620, "Optional bench servo", "GPIO18 is signal only. A positional SG90 needs its own suitable regulated supply branch and a common ground. Never power it from the ESP32.", 134, 3)
    note(665, 89, "Stop if power or pin labels are uncertain",
         "Never connect USB and external board power together. Check polarity and voltage with a meter and a teacher. Verify the exact sensor board supports 3.3 V. The proposed AAA / MT3608 supply has not been load-tested. Use video alone if in doubt.", True)
    txt(X, 776, "Reference: Espressif ESP32-DevKitC V4 power options", 9, TEAL, "Bold")
    txt(R, 776, "Type-C clones may differ.", 9, GREY, "Inter", "right")
    c.linkURL(URL, (X, H-781, X+272, H-764), relative=0, thickness=0)
    c.showPage()


if __name__ == "__main__":
    start("SkyDrop-Field-Guide.pdf", "Field guide and passive trial record")
    setup()
    record()
    export()
    worksheet()
    c.save()
    start("SkyDrop-Wiring.pdf", "Wiring sheet")
    wiring()
    c.save()
