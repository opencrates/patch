# Patch: an Open Crate

**One robot that learns a new skill every month. Ages 10+ (target).** Patch is a small wheeled robot your kid builds in the first box,
then upgrades for a year: a claw, a voice, a camera, a laser scanner, and a way to find its way home. Same robot,
a new power every month, so it stays on the desk instead of ending up in a basket.

> **Status: early idea. You can't run this crate today.** Its parts were researched on 2026-11-24
> (`kit/parts.yaml`), but nobody has built Patch yet, and its software, printed parts and mission books don't exist.
> If you want to help make it real, see "What's not done" and open an issue.

Patch is part of [Open Crates](https://opencrates.org/): open-source build crates for kids. Nothing is sold here.
A grown-up makes the crate, buying each mission's parts from the list. The kid builds what's in it.

## How it would work

Each month is one box, and each box is one mission: twelve of them.

- **You make the crate.** Each mission lists its parts, what each one does, a US price, and where to buy it
  (`kit/parts.yaml`). Order a box's parts, print its mission book and challenge cards, pack the box, pick the day.
- **Your kid builds it.** About an hour per box, no soldering: everything snaps, screws or plugs together. Then
  they teach Patch the new skill in a web browser, starting with blocks and ending in real Python.
- **Between boxes:** four 15-minute challenge cards, one a week, so Patch never just sits.
- **It remembers.** Patch keeps its name, its skills and its records all year, and every three missions your kid
  ranks up: Rookie, Builder, Pilot, Legend.

Patch is built on [XRP](https://www.sparkfun.com/experiential-robotics-platform-xrp-kit.html), the open-source
classroom robot from SparkFun and WPI. It has motors that count their own turns (so it can drive exact distances), a
gyro that knows which way it's facing, plug-in sensor ports, Wi-Fi and Bluetooth. Kids code it in a browser, so
there's no app that can disappear.

## The 12 missions

| # | Mission | Patch learns to… | Parts (US retail) |
|---|---|---|---|
| 1 | Wake Up, Patch | drive, blink, beep, and tell you when it's dizzy | $178 |
| 2 | Grabber | pick things up and deliver them | $18 |
| 3 | Hey Patch | answer to its own name and follow voice commands | $18 |
| 4 | Line Racer | race a track and grab power-ups: green for turbo, red for a spin-out | $25 |
| 5 | Turtle Artist | draw with a pen, and launch tricks from a remote with no laptop | $19 |
| 6 | Patch Sees | recognize faces, follow a ball and read tag cards | $43 |
| 7 | Zapper | control the TV and get driven by any old remote | $7 |
| 8 | Stunts and Ring Clear | balance on a seesaw and push cans out of a ring | $19 |
| 9 | Laser Scanner | sweep the room with an eye-safe laser and draw what's around it on a radar-style screen | $21 |
| 10 | Mission Control | read the room's weather and show a dashboard on your phone | $11 |
| 11 | Navigator | find its way home from anywhere in the room | $10 |
| 12 | Olympics and Inventor | run the Patch Olympics, and use a skill you design yourself | $17 |

**About $387 in parts for the year,** most of it in Box 1 (the XRP kit is $120). That's for one of each part at US
retail on 2026-11-24, before shipping. Add about $19 for a six-bay AA charger if you don't have one. Many rows are
still estimates (printed parts, mats, generic hardware), and a few are custom parts nobody sells yet (the keyed
wiring harnesses and the printed mounts), so treat the total as a starting point. Each mission's
build, box contents and weekly challenges are in `kit/missions.yaml`.

## What you need at home

- A Windows PC, Mac or Chromebook with Chrome or Edge. iPads don't work, because Safari can't talk to USB or
  Bluetooth devices. Some school-managed Chromebooks block these features too.
- Six rechargeable AA batteries (NiMH) and a charger. There are no lithium cells anywhere.
- A 3D printer, or a friend or library with one, for the printed mounts. Their designs don't exist yet.

## Safety and privacy

- Small parts: keep them away from little siblings.
- The camera and voice module do their work on the robot, offline. Wi-Fi would be used only for Mission 10's
  dashboard, and nothing would be recorded or uploaded.
- "Ghost races" (racing a friend's saved lap time) would use shared race codes, not accounts.

## What's not done

- **PatchOS,** the software that gives Patch its personality: a "brain" file on the robot (name, birthday,
  experience points, records, skills), a part detector that reacts when a new module is plugged in ("I can SEE!"),
  a skill launcher, and a `patch` Python library on top of XRPCode (XRP's free browser coding tool).
- **Mission books and challenge cards** for all 12 missions.
- **Designs for the printed parts:** tool mount, claw and pen mounts, USB nest, garage, mats.
- **Bench tests** on a real build: battery life on 6×AA, USB-only desk mode, camera power, voice while driving, the
  tool mount, weight and balance, and table-edge stopping. The full list is in `docs/research.md`.

## Files

- `kit/missions.yaml`: the 12 missions and four ranks.
- `kit/parts.yaml`: every part by mission, with price, status (confirmed, bench-test, estimate), store and link.
- `docs/research.md`: why XRP, power, wiring, computers, similar products, and the bench tests to run.

## License

Code: MIT (`LICENSE`). Kit content and docs: CC BY-SA 4.0 (`LICENSE-content`). Patch isn't affiliated with
SparkFun or WPI; XRP is their open-source platform, and Qwiic is a SparkFun trademark.
