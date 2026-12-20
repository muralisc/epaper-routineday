# epaper-routineday

A routine-day clock for the [Waveshare 3.52" e-Paper HAT](https://www.waveshare.com/3.52inch-e-paper-hat.htm) on a Raspberry Pi.

## What it shows

All day, one big countdown to the next deadline, with a 24-hour bar of the day underneath:

| Block | Default | Counts down to |
|---|---|---|
| exercise | 05:30 – 06:00 | move until 06:00 |
| morning | 06:00 – 09:30 | work starts 09:30 |
| work | 09:30 – 18:30 | stop work at 18:30 |
| evening | 18:30 – 21:00 | wind-down at 21:00 |
| wind down | 21:00 – 22:00 | lights out 22:00 |
| sleep | 22:00 – 05:30 | wake at 05:30 |

![Work](docs/work.png) ![Evening](docs/evening.png)

During work it also shows time done; mornings and evenings get a rotating quote; sleep, exercise and wind-down get a reminder. The bar's current block is filled, sleep is dotted, and the triangle marks now.

From the end of work (18:30) until exercise (05:30) the screen gets a diagonal-line background and a thick black frame, with each line of text on a white box, so the switch out of work is easy to notice.

The same day drives [/day/](https://muralisc.github.io/day/) on the website, the Routine watch app and the tmux status line. The model is in `src/routine.py`: change all of them together.

## Hardware

- Raspberry Pi (any model with 40-pin GPIO)
- Waveshare 3.52" e-Paper HAT (black/white, 240×360 px)

## Setup

### 1. Waveshare vendor library

Clone or unzip the [Waveshare e-Paper library](https://github.com/waveshare/e-Paper) and note the path to:

```
e-Paper/RaspberryPi_JetsonNano/python/lib/
e-Paper/RaspberryPi_JetsonNano/python/pic/
```

The script expects those paths relative to `~/waveshare-e-paper-352/e-Paper/` by default.
Update `LIBDIR` / `PICDIR` at the top of `src/time_display.py` if your layout differs.

Enable SPI on the Pi:

```bash
sudo raspi-config   # Interface Options → SPI → Enable
```

### 2. Python dependencies

```bash
pip install pillow RPi.GPIO spidev
```

## Usage

```bash
# Default day: wake 05:30, work 09:30 – 18:30, bed 22:00
sudo python3 src/time_display.py

# Custom day
sudo python3 src/time_display.py --wake 0630 --sleep 8 --start 0800 --end 1700

# Render one frame to a PNG, on any machine (needs only Pillow)
python3 src/time_display.py --preview out.png --at 1915 --font /path/to/font.ttf
```

Stop with `Ctrl+C` — the display is cleared and put to sleep cleanly.

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--wake HHMM` | `0530` | Wake time |
| `--exercise MIN` | `30` | Exercise minutes after waking |
| `--start HHMM` | `0930` | Work start |
| `--end HHMM` | `1830` | Work end |
| `--wind HOURS` | `1` | Wind-down before bed |
| `--sleep HOURS` | `7.5` | Hours of sleep (bed = wake − sleep) |
| `--preview PNG` | | Render one frame and exit, no display needed |
| `--at HHMM` | now | Time to render with `--preview` |
| `--font PATH` | Waveshare `Font.ttc` | Font file |

Times that overlap (say, work ending after wind-down starts) are rejected.

The display refreshes once per minute at the minute boundary.
