# Patch: an Open Crate

**One robot that learns a new skill every month. Ages 10+ (target).** Patch is a small wheeled robot your kid builds
in the first box, then upgrades for a year: a claw, a voice, a camera, a laser scanner, and a way to find its way
home. Same robot, a new power every month, so it stays on the desk instead of ending up in a basket.

> **Status: still being designed. You can't run this crate today.** Every box has a researched parts list, but
> nobody has built Patch yet, and its software (PatchOS), printed-part designs and mission books don't exist. The
> site says so on every page. If you want to help, see "What's not done" and open an issue.

Patch is part of [Open Crates](https://opencrates.org/): open-source build crates for kids. Nothing is sold here.
A grown-up makes the crate, buying each mission's parts from the list. The kid builds what's in it.

Site: the kid page (`index.html`), the grown-ups' crate guide (`crate.html`: every box as one order per store, how
early to order, cost trade-offs) and the build guide (`guide/`), published from this repo by GitHub Pages at
https://opencrates.org/patch/. The year's costs are on the crate guide, worked out from `kit/parts.yaml`.

## How it would work

Each month is one box, and each box is one mission: twelve of them, in four ranks (Rookie, Builder, Pilot, Legend).

- **You make the crate.** Order a box's parts (one order per store), print its mission book and challenge cards,
  print its 3D-printed parts, pack the box, pick the day.
- **Your kid builds it.** About an hour per box, no soldering: everything snaps, screws or plugs together. Then
  they teach Patch the new skill in a web browser, starting with blocks and ending in real Python.
- **Between boxes:** four 15-minute challenge cards, one a week, so Patch never just sits.
- **It remembers.** PatchOS will keep Patch's name, skills and records all year, and rank it up every three missions.

Patch is built on [XRP](https://www.sparkfun.com/experiential-robotics-platform-xrp-kit.html), the open-source
classroom robot from SparkFun and WPI. Kids code it in XRPCode in Chrome or Edge on a Windows PC, Mac or Chromebook
(not iPad). Why XRP, power, wiring and the bench tests a real build needs are in `docs/research.md`.

## One source of truth

Every fact lives in exactly one place. Everything else is generated from it and checked against it. This is the
same layout as [Skywave](https://github.com/opencrates/skywave), the first Open Crate.

| What | Where | Generated into |
|---|---|---|
| Parts, prices, stores, delivery days, quote dates | `kit/parts.yaml` | crate guide, the kid page's costs, guide "What to buy" tables |
| Every promised feature and its status | `kit/features.yaml` | crate guide's "Write PatchOS" list, guide badges ("Software coming") |
| Mission copy, box contents, weekly challenges, guide steps | `kit/missions/NN-*.yaml` | kid page, crate guide, guide pages |
| The four ranks and their colors | `kit/ranks.yaml` | kid page, crate guide |
| Bench tests (none yet) | `bench/` | named by guide steps' `bench:` field |
| The pages' colors | `design/theme.json` (on the [Open Crates design system](https://github.com/opencrates/format/blob/main/DESIGN.md)) | every page, the reference page at `design/`; see `design/README.md` |

`tools/check.py` runs the shared Open Crate check; its rules live in the [Open Crate format](https://github.com/opencrates/format) (its SPEC.md), and `kit/crate.yaml` sets this crate's own options. It fails if any of these drift apart:

- a part id is used twice, or doesn't start with its mission number (`m01-`);
- a part has no price, an unknown `price_status` or `kind`, a store the stores list doesn't have, or a link that
  isn't https;
- a part marked `ok` or `test` (price checked at the store) has no `quoted` date;
- a part is bought with a box that isn't an earlier one (`buy_with`);
- a store's delivery `days` aren't `[fewest, most]`;
- a feature is listed twice, has an unknown status or kind, or is marked built without a `path:` that exists;
- a mission file and `features.yaml` disagree about which mission owns a feature;
- the parts list and a mission file call a mission by different names;
- a mission has no file (or two), or a mission number is outside 1–12;
- the ranks don't cover missions 1–12 exactly once, or a rank's color isn't a hex color;
- a guide marked `draft` or `ready` has no steps;
- a guide step reuses an id, misses a field, names an unknown `who`, uses a part that isn't in `parts.yaml` or
  arrives in a later mission, mentions an unknown feature, or names a bench test pytest wouldn't actually run;
- a part is in the box but no guide step uses it (once the box has a guide);
- a guide marked `ready` still has `verify:` notes or relies on a planned feature (warnings while `draft`);
- kit text contains markup (the pages show it as written, so it must be plain words).

`tests/test_tools.py` breaks a copy of the kit in each of these ways and checks the error appears. Prices quoted
more than 60 days ago are warnings.

Feature status moves `planned -> built -> bench-tested -> family-tested`. A guide moves
`not-written -> draft -> ready` once every step has a family's "this worked". Part prices are marked `ok` (checked
at the store), `test` (checked, but nobody has confirmed the part works on Patch) or `est` (an estimate: generic,
printed or custom parts, or a price not pinned down).

## Work on it

```bash
uv sync
uv run python tools/check.py        # sync check
uv run pytest --cov=tools           # the sync rules and the site, on a copy of the kit
uv run python tools/build_site.py   # site/dist
```

Change facts in `kit/`, never in `site/dist` (it's rebuilt on every push and isn't in git). Don't write guide steps
from memory of a product's manual: a guide comes from a real build, and anything not yet confirmed on one goes in
the step's `verify:` field.

## What's not done

- **A first real build** of Box 1, with photos, timed with a kid. Its notes become the first guide.
- **PatchOS,** the MicroPython that gives Patch its personality: a "brain" file on the robot (name, birthday,
  experience points, records, skills), a part detector that reacts when a new module is plugged in ("I can SEE!"),
  a skill launcher, and a `patch` Python library on top of XRPCode. Its features are listed in
  `kit/features.yaml`, all `planned`.
- **Mission books and challenge cards** for all 12 missions. Patch's book format (challenge cards and ranks rather
  than Skywave's three levels per mission) still has to be designed.
- **Designs for the printed and custom parts:** tool mount, claw and pen mounts, USB nest, garage, mats, and the
  keyed wiring harnesses. The crate guide lists them.
- **Bench tests** on a real build: battery life on 6×AA, USB-only desk mode, camera power, voice while driving, the
  tool mount, weight and balance, and table-edge stopping. The full list is in `docs/research.md`.
- **Delivery times:** every store's days in `kit/parts.yaml` are estimates (`seen: est`), not checkout quotes.
- **A trademark check** on the name.

## Help out

Open an issue for a price that changed, a dead link, a part that didn't fit, or a build that worked or tripped you
up. Pull requests are welcome: change facts in `kit/`, then run the commands above.

Never put a family's location, names or contact details in an issue, a commit or the kit. Maintainers can list
words that must never be published in a git-ignored `.private-words` file (one per line); `tests/test_tools.py`
then fails if any of them appears anywhere in the repo or on the site.

## License

Code (the tools and tests, and PatchOS when it exists): MIT (`LICENSE`). Kit content, docs, page templates and the
site built from them: CC BY-SA 4.0 (`LICENSE-content`). Patch isn't affiliated with SparkFun or WPI; XRP is their
open-source platform, and Qwiic is a SparkFun trademark.
