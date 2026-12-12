# Patch's design system

Patch's pages are built on the **Open Crates design system**: one foundation every crate shares (type, spacing,
shapes, motion, components, accessibility rules), with Patch's colors on top. The foundation and its guide live in the
Open Crate format: [DESIGN.md](https://github.com/opencrates/format/blob/main/DESIGN.md).

- **Reference page:** https://opencrates.org/patch/design/ shows every token in light and dark, every contrast pair
  with its ratio, each rank color, and the components, drawn with the same CSS as the pages. Its tokens, for Figma
  (Tokens Studio) or Style Dictionary: https://opencrates.org/patch/design/tokens.json.
- **The theme:** [`theme.json`](theme.json). Change a color there, never in a page.
- **How pages get it:** `tools/theme.py` calls `opencrate.design.with_design` on every page `tools/build_site.py`
  writes. The crate guide uses the shared `crate-guide` pattern and the build guide the `build-guide` pattern, so
  they match every other crate's; the kid page's own styles use tokens only (the tests check no raw color is left).
- **Check:** `uv run opencrate design check` (CI runs it, and so do the tests). It fails if any color pair drops
  below WCAG AA in light or dark, or if a rank color can't carry its white badge number (3:1).

## The look

Workbench teal and circuit cyan: a robot's colors, calm enough to sit on a desk.

| Role | Light | Dark | Where |
|---|---|---|---|
| Page (`--oc-bg`) | `#F3F8F9` | `#0C1D24` | every page |
| Text (`--oc-ink`, `--oc-ink-muted`) | `#0E2530`, `#4A6370` | `#E4F2F5`, `#9DBAC3` | |
| Teal (`--oc-accent`, `--oc-accent-ink`) | `#1F6F8B` | `#6FD3E8` | links, labels, borders, badges |
| Night band (`--oc-night`) | `#0C2430` | `#071419` | heroes and call-to-action bands |
| Cyan glow (`--oc-glow`) | `#6FD3E8` | `#6FD3E8` | the main button and accents in night bands |
| Spark (`--pt-spark`) | `#FFC857` | `#FFC857` | the "still being designed" status light; the year strip's highlight |

## Patch's own pieces

- **Ranks** (`kit/ranks.yaml`): Rookie, Builder, Pilot and Legend each have a color, used for the rank pill, the
  top edge of each mission card (`oc-card oc-card--top`, `--c`), the jump list and the crate guide's badges. Each
  carries white text, so each needs 3:1 against white; the check tests all four.
- **Mission cards** (`.mission` on the kid page): a card per mission with the skill it learns, opening
  (`oc-more`) to the build, the box and the challenge.
