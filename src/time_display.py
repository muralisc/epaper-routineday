#!/usr/bin/python3
"""Routine day clock for the Waveshare 3.52" e-paper HAT (360x240, black/white).

All day it shows one big countdown to the next deadline (stop work 18:30,
wind-down 21:00, bed 22:00, wake 05:30 ...) plus a 24-hour bar of the day.
The day model lives in routine.py, shared with the web page, watch app
and tmux status line.

    sudo python3 src/time_display.py                  # run on the Pi
    python3 src/time_display.py --preview out.png --at 1915   # render a PNG anywhere
"""
import argparse
import datetime
import logging
import os
import sys
import time

from PIL import Image, ImageChops, ImageDraw, ImageFont

from routine import DAY, Schedule, duration, label, parse_hhmm

# Waveshare vendor library location.
# Override with WAVESHARE_EPD_HOME env var if yours is elsewhere.
_WAVESHARE_HOME = os.environ.get(
    'WAVESHARE_EPD_HOME',
    os.path.expanduser('~/waveshare-e-paper-352')
)
LIBDIR = os.path.join(_WAVESHARE_HOME, 'e-Paper/RaspberryPi_JetsonNano/python/lib')
PICDIR = os.path.join(_WAVESHARE_HOME, 'e-Paper/RaspberryPi_JetsonNano/python/pic')
FONT_PATH = os.path.join(PICDIR, 'Font.ttc')

W, H = 360, 240   # landscape

# From the end of work until exercise the screen gets a diagonal-line
# background and a thick black frame, so stopping work is easy to notice.
# Back to white at exercise.
LINED_PHASES = {'evening', 'wind', 'sleep'}
LINE = 2           # line thickness in pixels
PERIOD = 6         # one line every this many pixels
PAD = 4            # white margin around each line of text on the lines
FRAME = 6          # black frame thickness in pixels

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# Mornings and evenings get a rotating quote; these blocks get a reminder.
MESSAGES = {
    'sleep': "You should be asleep.",
    'exercise': "Thirty minutes. Just move.",
    'wind': "Screens off, lights low.",
}

QUOTES = [
    "Taking life one day at a time.\nCurrently on chapter: Today.",
    "Rest mode activated.\nEven computers need sleep.",
    "Achievement unlocked:\nSurvived another day.",
    "Off-hours detected.\nProceeding to do nothing. Expertly.",
    "Time to recharge\nyour human batteries.",
    "Even the sun clocks out.\nJoin the club.",
    "Brain.exe has stopped.\nRestart scheduled: tomorrow.",
    "Off duty. Emergency contact:\nyour couch.",
    "Work: complete. Now doing nothing.\nProfessionally.",
    "Secret to productivity?\nKnowing when to stop.",
    "Life is short, to-do list long.\nTake the break.",
    "Currently in:\nNot My Problem mode.",
]


def load_fonts(path):
    def f(size):
        return ImageFont.truetype(path, size)
    return {
        'big': f(70),      # countdown
        'med': f(20),      # message / quote
        'small': f(17),    # header
        'tiny': f(13),     # bar hour labels
        'time': f(22),     # footer time and date
    }


def text_h(draw, text, font):
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[3]


def centered(draw, text, font, y, plates=None):
    """Draw text centred horizontally with its top at y; return its height.

    If plates is a list, the text's box is added to it (kept white on the lines)."""
    bb = draw.textbbox((0, 0), text, font=font)
    x = (W - (bb[2] - bb[0])) // 2 - bb[0]
    draw.text((x, y), text, font=font, fill=0)
    if plates is not None:
        plates.append(draw.textbbox((x, y), text, font=font))
    return bb[3]


def draw_day_bar(draw, sched, phase, minute, y, fonts):
    """24-hour bar: one box per block, the current one filled, a marker at now."""
    x1, x2 = 14, W - 14
    bar_h = 14
    top = y + 7          # room for the marker above
    span = x2 - x1

    def x(m):
        return x1 + round(m / DAY * span)

    for p in sched.phases:
        parts = [(p.start, p.end)] if p.end > p.start else [(p.start, DAY), (0, p.end)]
        for a, b in parts:
            if b - a <= 0:
                continue
            xa, xb = x(a) + 1, x(b) - 1
            if xb <= xa:
                continue
            if p == phase:
                draw.rectangle([xa, top, xb, top + bar_h], fill=0)
            elif p.id == 'sleep':
                # Sleep: dotted, so the night reads differently from the day.
                draw.rectangle([xa, top, xb, top + bar_h], outline=0)
                for dx in range(xa + 3, xb - 1, 4):
                    for dy in range(top + 3, top + bar_h - 1, 4):
                        draw.point((dx, dy), fill=0)
            else:
                draw.rectangle([xa, top, xb, top + bar_h], outline=0)

    # Now marker: a small triangle pointing down at the bar.
    nx = x1 + minute / DAY * span
    draw.polygon([(nx - 6, y - 1), (nx + 6, y - 1), (nx, top - 1)], fill=0)

    # Hour labels.
    ly = top + bar_h + 3
    for h in (0, 6, 12, 18, 24):
        t = f"{h:02d}"
        bb = draw.textbbox((0, 0), t, font=fonts['tiny'])
        tx = x(h * 60) - (bb[2] - bb[0]) // 2
        tx = min(max(tx, FRAME + 2), W - FRAME - 2 - (bb[2] - bb[0]))   # clear of the frame
        draw.text((tx, ly), t, font=fonts['tiny'], fill=0)
    # Area kept white on the lines: marker, bar and hour labels.
    return (2, y - 1, W - 3, ly + text_h(draw, "00", fonts['tiny']))


def build_image(now, sched, fonts):
    image = Image.new('1', (W, H), 255)
    draw = ImageDraw.Draw(image)
    phase, left, elapsed = sched.status(now)
    minute = now.hour * 60 + now.minute + now.second / 60
    plates = []   # boxes kept white when the lines are on

    y = 8
    header = f"{phase.name}  ·  {phase.target} {label(phase.end)}".upper()
    y += centered(draw, header, fonts['small'], y, plates) + 4
    y += centered(draw, duration(left), fonts['big'], y, plates) + 6

    if phase.id == 'work':
        lines = [f"{duration(elapsed)} in  ·  {label(phase.start)} - {label(phase.end)}"]
    elif phase.id in MESSAGES:
        lines = [MESSAGES[phase.id]]
    else:
        lines = QUOTES[(now.hour * 6 + now.minute // 10) % len(QUOTES)].split('\n')
    for line in lines:
        y += centered(draw, line, fonts['med'], y, plates) + 4

    # Footer pinned to the bottom, day bar just above it.
    footer = f"{now.strftime('%H:%M')}   {now.strftime('%a %d %b')}   bed {label(sched.bed)}"
    fh = text_h(draw, footer, fonts['time'])
    fy = H - 8 - fh
    bar_y = fy - 10 - 40
    plates.append(draw_day_bar(draw, sched, phase, minute, bar_y, fonts))
    centered(draw, footer, fonts['time'], fy, plates)

    if phase.id in LINED_PHASES:
        image = on_lines(image, plates)
    return image


def on_lines(image, plates):
    """Put the drawn content on a diagonal-line background, on white plates, in a frame."""
    bg = Image.new('1', (W, H), 255)
    d = ImageDraw.Draw(bg)
    for k in range(-H, W, PERIOD):
        for w in range(LINE):
            d.line([(k + w, 0), (k + w + H, H)], fill=0)
    for x0, y0, x1, y1 in plates:
        d.rectangle([x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD], fill=255)
    ink = ImageChops.invert(image.convert('L')).point(lambda v: 255 if v else 0).convert('1')
    bg.paste(0, mask=ink)
    d.rectangle([0, 0, W - 1, H - 1], outline=0, width=FRAME)
    return bg


def parse_time(s):
    try:
        return parse_hhmm(s)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e))


def main():
    ap = argparse.ArgumentParser(description='Waveshare 3.52" e-paper routine clock')
    ap.add_argument('--wake', default='0530', type=parse_time, metavar='HHMM', help='wake time (0530)')
    ap.add_argument('--exercise', default=30, type=int, metavar='MIN', help='exercise minutes after waking (30)')
    ap.add_argument('--start', default='0930', type=parse_time, metavar='HHMM', help='work start (0930)')
    ap.add_argument('--end', default='1830', type=parse_time, metavar='HHMM', help='work end (1830)')
    ap.add_argument('--wind', default=1.0, type=float, metavar='HOURS', help='wind-down before bed (1)')
    ap.add_argument('--sleep', default=7.5, type=float, metavar='HOURS', help='hours of sleep (7.5)')
    ap.add_argument('--preview', metavar='PNG', help='render one frame to a PNG and exit (no display needed)')
    ap.add_argument('--at', type=parse_time, metavar='HHMM', help='with --preview: the time to render')
    ap.add_argument('--font', metavar='PATH', help='font file (default: Waveshare Font.ttc)')
    args = ap.parse_args()

    sched = Schedule(wake=args.wake, exercise=args.exercise, start=args.start, end=args.end,
                     wind=round(args.wind * 60), sleep=round(args.sleep * 60))
    if not sched.is_valid():
        ap.error('those times overlap (e.g. work running into wind-down)')
    logger.info('Day: wake %s, work %s-%s, wind-down %s, bed %s', label(sched.wake),
                label(sched.start), label(sched.end), label(sched.wind_down), label(sched.bed))

    fonts = load_fonts(args.font or FONT_PATH)

    if args.preview:
        now = datetime.datetime.now()
        if args.at is not None:
            now = now.replace(hour=args.at // 60, minute=args.at % 60, second=0)
        build_image(now, sched, fonts).save(args.preview)
        logger.info('Wrote %s', args.preview)
        return

    if not os.path.isdir(LIBDIR):
        sys.exit(f"Waveshare library not found at {LIBDIR}\n"
                 f"Set WAVESHARE_EPD_HOME to the correct path.")
    sys.path.append(LIBDIR)
    from waveshare_epd import epd3in52

    epd = epd3in52.EPD()
    logger.info('Initializing display')
    epd.init()
    epd.Clear()
    # Match display mode used in Waveshare example for clean text rendering
    epd.send_command(0x50)
    epd.send_data(0x17)

    try:
        while True:
            now = datetime.datetime.now()
            image = build_image(now, sched, fonts)
            epd.display(epd.getbuffer(image.rotate(180)))
            epd.lut_GC()
            epd.refresh()
            logger.info('Updated (%s) - next update in ~%ds', sched.status(now)[0].name, 60 - now.second)

            # Sleep until the next minute boundary
            now = datetime.datetime.now()
            time.sleep(max(1.0, 60 - now.second - now.microsecond / 1e6))

    except KeyboardInterrupt:
        logger.info('Stopping - clearing display')
        epd.Clear()
        epd.sleep()
        epd3in52.epdconfig.module_exit(cleanup=True)


if __name__ == '__main__':
    main()
