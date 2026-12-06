"""Build Patch's public site from kit/: the kid page, the grown-ups' crate guide and the build guides.
Output goes to site/dist/.

    uv run python tools/build_site.py

Nothing here is written by hand: change kit/*.yaml and rebuild. GitHub Pages publishes site/dist at
https://opencrates.org/patch/. Adapted from Skywave's tools/build_site.py (https://github.com/opencrates/skywave).
A mission gets a guide page once its guide has steps; mission books come with Patch's own book format later.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from theme import with_theme  # noqa: E402  (light/dark on every page; see tools/theme.py)

ROOT = Path(__file__).resolve().parents[1]
KIT, DIST = ROOT / "kit", ROOT / "site" / "dist"
REPO = "opencrates/patch"
WHO = {"kid": "Kid", "grown-up": "Grown-up", "grown-up helps": "Kid, grown-up helps", "together": "Together"}
e = html.escape


def prep_time(m) -> str:
    """The grown-up's prep for a box, as kit/missions says: 'about 45 min', marked as an estimate until timed."""
    p = m["prep"]
    return f"about {p['minutes']} min" + ("" if p.get("timed") else " (estimate)")


def prep_average(missions) -> int:
    """The average prep per box, to the nearest 5 minutes."""
    return 5 * round(sum(m["prep"]["minutes"] for m in missions) / len(missions) / 5)


def kit_version() -> str:
    try:
        return subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "dev"
    except OSError:
        return "dev"


def load():
    parts = yaml.safe_load((KIT / "parts.yaml").read_text())
    features = {f["id"]: f for f in yaml.safe_load((KIT / "features.yaml").read_text())["features"]}
    missions = [yaml.safe_load(p.read_text()) for p in sorted((KIT / "missions").glob("*.yaml"))]
    return parts, features, missions


def ranks() -> list[dict]:
    return yaml.safe_load((KIT / "ranks.yaml").read_text())["ranks"]


def rank_of(n: int, rank_list: list[dict]) -> dict:
    return next(r for r in rank_list if r["first"] <= n <= r["last"])


def status_line(features, missions) -> str:
    """Where Patch stands, worked out from the kit, for the top of both pages."""
    built = sum(f["status"] != "planned" for f in features.values())
    guides = sum(bool((m.get("guide") or {}).get("steps")) for m in missions)
    if not built and not guides:
        return ("Nobody has built Patch yet. All 12 boxes have parts lists, but the robot's software, the printed-part "
                "designs and the mission books are still to be written, so don't order parts yet.")
    return (f"{built} of {len(features)} software features are written, and {guides} of {len(missions)} boxes have a "
            "build guide. The rest are still being designed.")


# ---------- the kid page ----------

def mission_card(m, rank) -> str:
    items = "".join(f"<li>{e(x)}</li>" for x in m["page"]["box_items"])
    # short by default: the name and what Patch learns; the build, the box and the challenge open on demand
    return (f'<li class="mission" id="mission-{m["mission"]}" style="--rank:{e(rank["color"])}"><span class="num">Mission {m["mission"]}</span>'
            f'<h3>{e(m["name"])}</h3><p class="learns">Patch learns to {e(m["page"]["learns"])}</p>'
            f'<details class="more"><summary>Build, box and challenge</summary>'
            f'<p class="build">{e(m["page"]["build"])}</p><ul>{items}</ul>'
            f'<p class="challenge"><b>Challenge:</b> {e(m["page"]["challenges"])}</p>'
            f'<p><span class="chip">Code: {e(m["code"])}</span></p>'
            f'<p class="prep-note">Your grown-up\'s prep for this box: {e(prep_time(m))}.</p></details></li>')


def jump_list(missions, rank_list) -> str:
    """Every mission as one small link, so a reader can go straight to the one they want."""
    return "".join(f'<li><a href="#mission-{m["mission"]}" style="--rank:{e(rank_of(m["mission"], rank_list)["color"])}">'
                   f'<b>{m["mission"]}</b>{e(m["name"])}</a></li>' for m in missions)


def kid_page(missions, parts_doc=None, features=None, rank_list=None) -> str:
    """The page a kid reads first: the missions grouped by rank, with the grown-up costs from the same parts list
    as the crate guide, so the two pages always agree."""
    if parts_doc is None or features is None:
        parts_doc, features, _ = load()
    rank_list = rank_list or ranks()
    groups = []
    for r in rank_list:
        cards = "".join(mission_card(m, r) for m in missions if r["first"] <= m["mission"] <= r["last"])
        groups.append(f'<div class="rank"><div class="rank-head"><span class="rank-badge" style="background:{e(r["color"])}">'
                      f'{e(r["name"])}</span><span>Missions {r["first"]}–{r["last"]}: {e(r["about"])}</span></div>'
                      f'<ul class="missions">{cards}</ul></div>')
    cost = {m["mission"]: box_cost(box_rows(parts_doc, m["mission"])) for m in missions}
    later = sorted(v for n, v in cost.items() if n != 1)
    page = (ROOT / "site/templates/kid.html").read_text()
    for k, v in {"JUMP": jump_list(missions, rank_list), "RANKS": "".join(groups), "STATUS": e(status_line(features, missions)), "YEAR": usd(sum(cost.values()), False),
                 "BOX1": usd(cost.get(1, 0), False), "TYPICAL": usd(later[len(later) // 2] if later else 0, False)}.items():
        page = page.replace(f"<!--{k}-->", v)
    return page


# ---------- the build guide (a mission gets a page once its guide has steps) ----------

CSS = """
:root{color-scheme:light;--bg:#F3F8F9;--card:#fff;--ink:#0E2530;--muted:#4A6370;--line:#D2E2E6;--accent:#1F6F8B;--accent-bg:#1F6F8B;--ok:#17754A;--warn:#8A5A0B;--soft:#E8F2F4}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#0C1D24;--card:#11303B;--ink:#E4F2F5;--muted:#9DBAC3;--line:#22424D;--soft:#163843;--accent:#6FD3E8;--ok:#4FD39A;--warn:#F2B84B}}
:root[data-theme=dark]{color-scheme:dark;--bg:#0C1D24;--card:#11303B;--ink:#E4F2F5;--muted:#9DBAC3;--line:#22424D;--soft:#163843;--accent:#6FD3E8;--ok:#4FD39A;--warn:#F2B84B}
.nav{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 Nunito,system-ui,sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:32px 16px 64px}a{color:var(--accent)}
h1,h2,h3{font-family:"Chakra Petch",system-ui,sans-serif;line-height:1.15;margin:0}h1{font-size:40px}h2{font-size:28px;margin-top:40px}h3{font-size:21px}
.eyebrow{font:700 13px/1 "JetBrains Mono",monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}
.lede{color:var(--muted);font-size:19px}.top{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:baseline;margin-bottom:24px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:14px 0}
.missions{display:grid;gap:10px;padding:0;list-style:none}.missions li{display:flex;justify-content:space-between;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px}
.badge{display:inline-block;font:700 12px/1 "JetBrains Mono",monospace;letter-spacing:.04em;border-radius:999px;padding:5px 9px;border:1px solid currentColor;white-space:nowrap}
.b-ok{color:var(--ok)}.b-warn{color:var(--warn)}.b-muted{color:var(--muted)}
  .scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);vertical-align:top}th{font:700 12px "JetBrains Mono",monospace;color:var(--muted);text-transform:uppercase}
td.num{text-align:right;white-space:nowrap}.step{display:grid;grid-template-columns:48px 1fr;gap:14px}
.num-circle{width:40px;height:40px;border-radius:50%;background:var(--accent-bg);color:#fff;display:grid;place-items:center;font:700 18px "Chakra Petch",sans-serif}
.meta{color:var(--muted);font-size:14px;margin:2px 0 8px}.check{background:var(--soft);border-radius:10px;padding:10px 12px;margin:10px 0}
.badges{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.badges .badge{white-space:normal;line-height:1.35;text-align:left}.chips{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}.chip{background:var(--soft);border-radius:8px;padding:2px 8px;font-size:14px}
.feedback{font-size:14px}.photo{border:2px dashed var(--line);border-radius:10px;padding:18px;color:var(--muted);text-align:center;font-size:14px;margin:10px 0}
@media print{:root{--bg:#fff;--card:#fff;--ink:#000;--muted:#333;--line:#999;--soft:#eee;--accent:#000}.feedback,.nav,.photo,.noprint,.badges{display:none!important}.card{break-inside:avoid;border-color:#999}body{background:#fff;color:#000;font-size:11pt}.wrap{max-width:none;padding:0}a{color:#000;text-decoration:none}h2{break-after:avoid}}
"""


def page(title: str, body: str, depth: int = 1) -> str:
    up = "../" * depth
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600;700&family=Nunito:wght@400;700;800&family=JetBrains+Mono:wght@500;700&display=swap">
<style>{CSS}</style></head><body><div class="wrap"><p class="nav"><span><a href="{up}">Patch</a> · <a href="{up}crate.html">Crate guide</a> · <a href="{up}guide/">Build guide</a></span><!--THEME--></p>{body}</div></body></html>"""


def issue_link(step_id: str, title: str, version: str, worked: bool) -> str:
    label = "worked" if worked else "stuck"
    q = {"title": f"[{step_id}] {'Worked' if worked else 'Stuck'}: {title}", "labels": f"feedback,{label}",
         "body": f"Step: {step_id}\nKit version: {version}\n\nWhat happened:\n\nPhoto (optional, drag it here):\n"}
    return f"https://github.com/{REPO}/issues/new?{urlencode(q)}"


def guide_index(missions, version) -> str:
    rows = []
    for m in missions:
        g = m.get("guide", {})
        st = g.get("status", "not-written")
        badge = {"ready": '<span class="badge b-ok">Family-tested</span>', "draft": '<span class="badge b-warn">Draft: help us test it</span>'}.get(st, '<span class="badge b-muted">Coming</span>')
        name = f'<a href="m{m["mission"]:02d}.html">Mission {m["mission"]}: {e(m["name"])}</a>' if g.get("steps") else f'Mission {m["mission"]}: {e(m["name"])}'
        rows.append(f"<li><span>{name}<br><span class='meta'>Grown-up prep {e(prep_time(m))}</span></span>{badge}</li>")
    body = f"""<div class="top"><div><span class="eyebrow">Patch build guide · kit {e(version)}</span><h1>Build it with your kid</h1></div></div>
<p class="lede">Every step, every part and where to buy it. Each family orders its own parts. Nobody has built Patch yet, so no box has a guide: the first family to build one writes it. Once a guide exists, the buttons under each step say whether it worked, and that's how a step earns its Family-tested badge.</p>
<ul class="missions">{''.join(rows)}</ul>
<p class="meta">Built from the kit's source files, so the parts lists here always match the guide steps.</p>"""
    return page("Patch build guide", body)


def part_row(r: dict) -> str:
    price = f"${r['price']:.2f}" if r["price"] else "optional"
    if r.get("price_status") == "test":
        price += '<br><span class="badge b-warn">fit being tested</span>'
    elif r.get("price_status") == "est":
        price += '<br><span class="badge b-muted">estimate</span>'
    buy = f'<a href="{e(r["link"])}">Buy</a>' if r.get("link") else ""
    return (f"<tr><td><b>{e(r['name'])}</b><br><span class='meta'>{e(r['model'])}</span></td>"
            f"<td>{e(r['job'])}</td><td class='num'>{price}</td><td>{buy}</td></tr>")


def mission_page(m, parts, features, version) -> str:
    n = m["mission"]
    rows = [r for pm in parts["missions"] if pm["mission"] == n for r in pm["rows"] if "id" in r and r.get("kind") != "shipping"]
    by_id = {r["id"]: r for r in rows}
    total = sum(r["price"] for r in rows if r.get("kind") == "part")
    trs = "".join(part_row(r) for r in rows)
    g = m["guide"]
    steps = []
    for i, st in enumerate(g["steps"], 1):
        chips = "".join(f'<span class="chip">{e(by_id[p]["name"])}</span>' for p in st.get("parts", []) if p in by_id)
        badges = []
        if st.get("bench"):
            badges.append('<span class="badge b-ok">Software bench-tested</span>')
        if st.get("verify"):
            badges.append(f'<span class="badge b-warn">To verify: {e(st["verify"])}</span>')
        coming = [features[f]["title"] for f in st.get("features", []) if features.get(f, {}).get("status") == "planned"]
        if coming:
            badges.append(f'<span class="badge b-warn">Software coming: {e("; ".join(coming))}</span>')
        steps.append(f"""<div class="card step" id="{st['id']}"><div class="num-circle">{i}</div><div>
<h3>{e(st['title'])}</h3><div class="meta">{e(WHO.get(st['who'], st['who']))} · about {st['minutes']} min · step {e(st['id'])}</div>
{f'<div class="chips">{chips}</div>' if chips else ''}<p>{e(st['text'])}</p>
<div class="photo">Photo from the test build goes here</div>
<div class="check"><b>Check it works:</b> {e(st['check'])}</div>
<div class="badges">{''.join(badges)}</div>
<p class="feedback"><a href="{e(issue_link(st['id'], st['title'], version, True))}">This step worked</a> · <a href="{e(issue_link(st['id'], st['title'], version, False))}">I got stuck</a></p>
</div></div>""")
    mins = sum(s["minutes"] for s in g["steps"])
    body = f"""<div class="top"><div><span class="eyebrow">Mission {n} · Code: {e(m['code'])} · kit {e(version)}</span><h1>{e(m['name'])}</h1></div>
<span class="badge {'b-ok' if g['status'] == 'ready' else 'b-warn'}">{'Family-tested' if g['status'] == 'ready' else 'Draft: help us test it'}</span></div>
<p class="lede">Patch learns to {e(m['page']['learns'])}</p>
<p class="noprint"><button type="button" onclick="print()">Print this guide</button></p>
<h2>What to buy</h2><div class="card"><div class="scroll"><table><thead><tr><th>Part</th><th>What it does</th><th>Price</th><th></th></tr></thead><tbody>{trs}</tbody></table></div>
<p class="meta">About ${total:,.0f} in parts before shipping. Prices are US retail at quantity 1; estimates are marked. Shipping depends on your address.</p></div>
<h2>Before build day</h2><div class="card"><p class="meta"><b>Grown-up prep: {e(prep_time(m))}.</b> {e(m['prep']['what'])}</p>{e(g.get('grown_up_prep', ''))}</div>
<h2>Build it · about {mins} minutes</h2>{''.join(steps)}"""
    return page(f"Mission {n}: {m['name']} · Patch guide", body)



# ---------- the crate guide: a grown-up's page for running the boxes at home ----------

LOCAL = {"print", "print3d", "custom"}                        # nothing to order ahead
GENERIC = {"online", "print", "print3d"}                      # stuff a family may already have, or can buy anywhere
STATUS_TAG = {"test": '<span class="st test">fit being tested</span>', "est": '<span class="st est">estimate</span>'}


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]


def usd(v: float, cents: bool = True) -> str:
    return f"${v:,.2f}" if cents and v != int(v) else f"${v:,.0f}"


def box_rows(parts_doc, n: int) -> list[dict]:
    """What box n's orders hold: its own parts, less any bought with an earlier box, plus later boxes' parts that
    are bought with this one (marked for_box), so each box's total is what its orders really cost."""
    own = [r for pm in parts_doc["missions"] if pm["mission"] == n for r in pm["rows"] if "id" in r and r.get("buy_with", n) == n]
    early = [dict(r, for_box=pm["mission"]) for pm in parts_doc["missions"] if pm["mission"] != n
             for r in pm["rows"] if "id" in r and r.get("buy_with") == n]
    return own + early


def bought_earlier(parts_doc, n: int) -> list[dict]:
    return [r for pm in parts_doc["missions"] if pm["mission"] == n for r in pm["rows"] if "id" in r and r.get("buy_with", n) != n]


def box_cost(rows) -> float:
    return sum(r["price"] for r in rows if r.get("kind") in ("part", "shipping"))


def lead_days(r, stores) -> int:
    return (r.get("days") or stores[r["store"]]["days"])[1]


def box_lead(rows, stores) -> int:
    return max([lead_days(r, stores) for r in rows if r.get("kind") in ("part", "shipping")] or [0])


def ahead(days: int) -> str:
    if days <= 0:
        return "nothing to order ahead"
    weeks = -(-days // 7)
    return "order a week ahead" if weeks == 1 else f"order {weeks} weeks ahead"


def order_table(rows, stores) -> str:
    """The box's parts as one order per store, in the order the stores first come up, each with its subtotal."""
    buy = [r for r in rows if r.get("kind") in ("part", "shipping")]
    out = []
    for key in dict.fromkeys(r["store"] for r in buy):
        st, mine = stores[key], [r for r in buy if r["store"] == key]
        lo, hi = mine[0].get("days") or st["days"]
        hi = max(lead_days(r, stores) for r in mine)
        when = "" if key in LOCAL else f" · usually {lo}–{hi} days"
        name = f'<a href="{e(st["url"])}">{e(st["name"])}</a>' if st.get("url") else e(st["name"])
        out.append(f'<tr class="store"><th>{name}<span>{when}</span></th><th class="num">{usd(box_cost(mine))}</th></tr>')
        for r in mine:
            title = f'<a href="{e(r["link"])}">{e(r["name"])}</a>' if r.get("link") and r.get("kind") != "shipping" else e(r["name"])
            why = r.get("job") or ""
            if r.get("for_box"):
                title += f" <b>(for Box {r['for_box']})</b>"
            stock = r.get("note") if "stock" in (r.get("note") or "").lower() else ""
            out.append(f'<tr><td>{title}<span class="model">{e(r["model"])}</span>'
                       f'{f"<span class=why>{e(why)}</span>" if why else ""}{f"<span class=stock>{e(stock)}</span>" if stock else ""}</td>'
                       f'<td class="num">{usd(r["price"]) if r["price"] else "free"}<br>{STATUS_TAG.get(r.get("price_status"), "")}</td></tr>')
    return f'<div class="order"><table><tbody>{"".join(out)}</tbody></table></div>'


def disclaimer_html() -> str:
    """The fine print beside the shopping lists, from kit/disclaimer.yaml (the one place its words live)."""
    d = yaml.safe_load((KIT / "disclaimer.yaml").read_text())
    return f'<p class="fine">{e(d["text"].format(age=d["age"]))}</p>'


def crate_page(parts_doc, features, missions, books: set[int] | None = None) -> str:
    """The grown-up's guide to running Patch at home: the year, the monthly rhythm, each box as one order per store
    with how early to order, the cost trade-offs, and how to help. Every number comes from parts.yaml."""
    stores, books = parts_doc["stores"], books or set()
    by_n = {m["mission"]: m for m in missions}
    boxes = [(m, box_rows(parts_doc, m["mission"])) for m in missions]
    cost = {m["mission"]: box_cost(rows) for m, rows in boxes}
    year = sum(cost.values())
    top = max(cost.values())
    later = sorted(cost[n] for n in cost if n != 1)
    typical = later[len(later) // 2]
    longest = max(box_lead(rows, stores) for _, rows in boxes)
    slowest = next(m["mission"] for m, rows in boxes if box_lead(rows, stores) == longest)
    allrows = [(m["mission"], r) for m, rows in boxes for r in rows]
    estimated = sum(r["price"] for _, r in allrows if r.get("kind") == "part" and r.get("price_status") == "est")

    crates = "".join(
        f'<a class="crate" role="listitem" href="#box-{m["mission"]}" aria-label="Box {m["mission"]}, {e(m["name"])}, {usd(cost[m["mission"]], False)}">'
        f'<i style="height:{max(10, round(cost[m["mission"]] / top * 100))}%"></i><b>{m["mission"]}</b></a>' for m, _ in boxes)
    tiles = "".join(f'<div class="tile"><b>{b}</b><span>{t}</span></div>' for b, t in [
        (usd(year, False), "parts for the whole year, before shipping"),
        (usd(cost[1], False), "Box 1, the robot itself"),
        (usd(typical, False), "a typical box after Box 1 (the middle of boxes 2–12)"),
        (usd(estimated, False), "of the year is still estimates"),
        (f"{-(-longest // 7)} weeks", f"the furthest ahead you'd order (Box {slowest}), by estimated delivery times"),
        (f"{prep_average(missions)} min", "your prep for a typical box: order, print, pack (an estimate)"),
    ])

    cards = []
    for m, rows in boxes:
        n = m["mission"]
        optional = [r for r in rows if r.get("kind") == "optional"]
        used = [k for k in dict.fromkeys(r["store"] for r in rows if r.get("kind") in ("part", "shipping")) if k not in LOCAL]
        facts = [f"about {m['build_minutes']} min to build (target)", f"code: {m['code']}", ahead(box_lead(rows, stores))] + (
            [f"{len(used)} stores" if len(used) > 1 else "1 store"] if used else [])
        extra = ""
        earlier = bought_earlier(parts_doc, n)
        if earlier:
            extra += ('<div class="extra"><h4>Already bought with an earlier box</h4><ul>'
                      + "".join(f'<li>{e(r["name"])} <span class="model">(with Box {r["buy_with"]})</span></li>' for r in earlier) + "</ul></div>")
        if optional:
            def item(r):
                bare = r["name"].removeprefix("Optional: ")
                name = e(bare[:1].upper() + bare[1:])
                name = f'<a href="{e(r["link"])}">{name}</a>' if r.get("link") else name
                why = (r.get("note") or r.get("job") or "").removeprefix("Not in the box; ")
                return f'<li>{name} <span class="model">{e(why[:1].upper() + why[1:])} ({usd(r["price"])}, estimate)</span></li>'
            extra += f'<div class="extra"><h4>Not in the box: optional extras</h4><ul>{"".join(item(r) for r in optional)}</ul></div>'
        prints = (f'<a href="guide/m{n:02d}.html">Build guide</a>' if n in books
                  else "<span>Build guide and mission book: not written yet. Nobody has built this box.</span>")
        cards.append(f"""<details class="box" id="box-{n}"><summary>
<span class="badge-n" style="background:{e(rank_of(n, ranks())["color"])}">{n}</span>
<span class="sum-t"><h3>{e(m['name'])}</h3><span>Patch learns to {e(m['page']['learns'])}</span></span>
<span class="sum-r"><b>{usd(cost[n], False)}</b><span class="ahead">{ahead(box_lead(rows, stores))}</span><span class="prep">{e(prep_time(m).removesuffix(" (estimate)"))} of prep</span></span></summary>
<div class="box-body"><p class="pitch">{e(m['page']['build'])}</p>
<div class="facts">{''.join(f'<span class="fact">{e(f)}</span>' for f in facts)}</div>
<p class="prep-what"><b>Grown-up prep, {e(prep_time(m))}:</b> {e(m['prep']['what'])}</p>
{order_table(rows, stores)}{extra}
<div class="printlist"><b>Print:</b> {prints}</div></div></details>""")

    generic_rows = [r for _, r in allrows if r.get("kind") == "part" and r.get("generic")]
    printed = [(n, r) for n, r in allrows if r.get("kind") == "part" and r["store"] in ("print3d", "custom")]
    printed3d = sum(r["price"] for _, r in printed if r["store"] == "print3d")
    opts = [r for _, r in allrows if r.get("kind") == "optional"]
    save = [
        ("Use what you already have", usd(sum(r["price"] for r in generic_rows), False),
         "of the year is odds and ends any store sells: " + ", ".join(r["name"][:1].lower() + r["name"][1:] for r in generic_rows)
         + ". Some of it is probably at home already, and the rest is cheapest wherever you usually shop."),
        ("Box 1 is the big one", usd(cost[1], False),
         f"is Box 1, {round(cost[1] / year * 100)}% of the year, because it's the whole robot. After that a typical box is "
         f"{usd(typical, False)}, so the year is easy to spread out."),
        ("Print it yourself, or borrow a printer", usd(printed3d, False),
         "is the guessed cost of the 3D-printed parts: filament if you have a printer, or a library's print fee. "
         "Their designs don't exist yet."),
        ("Optional means optional", f"{len(opts)} extra{'s' if len(opts) != 1 else ''}",
         "Each box lists extras separately, so the box itself never needs them."),
    ]
    save_html = "".join(f'<div class="card"><h3>{e(t)}</h3><span class="big">{e(b)}</span><p>{e(x)}</p></div>' for t, b, x in save if x)

    tests = "".join(f'<li><b>{e(r["name"])}</b> <span class="model">(box {n}): {e(r.get("note") or r.get("job") or "")}</span></li>'
                    for n, r in allrows if r.get("price_status") == "test" and r.get("kind") == "part")
    feats: dict[int, list] = {}
    for f in features.values():
        feats.setdefault(f["mission"], []).append(f)
    planned = "".join(f'<li>Box {n}, {e(by_n[n]["name"])}: <span class="model">{e("; ".join(f["title"] for f in fs if f.get("status") == "planned"))}</span></li>'
                      for n, fs in sorted(feats.items()) if n in by_n and any(f.get("status") == "planned" for f in fs))
    printed_html = "".join(f'<li>{e(r["name"])} <span class="model">(box {n}): {e(r["model"])}</span></li>' for n, r in printed)
    books_txt = (f"Box {', '.join(str(n) for n in sorted(books))} has a build guide; the others don't yet."
                 if books else "No box has a build guide or mission book yet.")

    tpl = (ROOT / "site/templates/crate.html").read_text()
    for k, v in {"STATUS": e(status_line(features, missions)), "YEAR": crates, "TILES": tiles, "BOXES": "".join(cards), "DISCLAIMER": disclaimer_html(),
                 "SAVE": save_html, "TESTS": tests or "<li>None right now.</li>", "PLANNED": planned or "<li>None right now.</li>",
                 "PRINTED": printed_html or "<li>None right now.</li>", "BOOKS": e(books_txt)}.items():
        tpl = tpl.replace(f"<!--{k}-->", v)
    return tpl


# Review mode ("Review mode" in the opencrates.github.io README): every page carries this small loader. It does
# nothing unless someone opened a page with ?edit, which turns review mode on in that browser; only then does it
# load the hub's review.js, which lets the owner queue notes on words or blocks and file them as one GitHub issue.
# It tells review.js which kit file a page's words come from, so fixes land in kit/ and never in site/dist.
REVIEW_JS = "https://opencrates.org/review.js"
REVIEW_REPO = "opencrates/patch"
REVIEW_IDS = [["^box-(\\d+)$", "kit/parts.yaml, box $1 (its mission words: kit/missions/$01-*.yaml)"],
              ["^m(\\d+)-s(\\d+)$", "kit/missions/$1-*.yaml, guide step $2"]]
REVIEW_LOADER = ('<script>(function(){try{var q=new URLSearchParams(location.search),k="oc-review";'
                 'if(q.has("edit")){if(/^(off|0|false|no)$/i.test(q.get("edit")))localStorage.removeItem(k);'
                 'else localStorage.setItem(k,"1")}'
                 'if(localStorage.getItem(k)!=="1")return;var c=CONFIG,s=document.createElement("script");'
                 's.src=c.src;s.dataset.ocReview="";s.dataset.repo=c.repo;s.dataset.kit=c.kit;s.dataset.kitIds=c.ids;'
                 'document.head.appendChild(s)}catch(e){}})()</script>')


def review_source(rel: str) -> str:
    """Where the words on a generated page come from, for review notes."""
    m = re.fullmatch(r"guide/m(\d\d)(-book)?\.html", rel)
    if m:
        found = sorted(KIT.glob(f"missions/{m[1]}-*.yaml"))
        return (found[0].relative_to(ROOT).as_posix() if found else "kit/missions/") + (", levels (its parts list: kit/parts.yaml)" if m[2] else ", guide")
    return {"index.html": "kit/missions/ and kit/features.yaml; page words in site/templates/kid.html",
            "crate.html": "kit/parts.yaml; page words in site/templates/crate.html",
            "guide/index.html": "kit/missions/; page words in tools/build_site.py"}.get(rel, "kit/")


def with_review_loader(rel: str, page: str) -> str:
    """The page with the review-mode loader just before its last </body> (or </html>)."""
    cfg = json.dumps({"src": REVIEW_JS, "repo": REVIEW_REPO, "kit": review_source(rel), "ids": json.dumps(REVIEW_IDS)})
    tag = REVIEW_LOADER.replace("CONFIG", cfg.replace("<", "\\u003c"))
    for end in ("</body>", "</html>"):
        head, sep, tail = page.rpartition(end)
        if sep:
            return head + tag + sep + tail
    return page + tag


GENERATED = {".nojekyll", "index.html", "crate.html", "guide"}
IGNORED = {".DS_Store", "Thumbs.db"}                     # left by the computer's file browser; safe to remove


def build(out: Path) -> None:
    """Write the whole site into `out`, removing what an earlier build left (a withdrawn guide page)."""
    if out.exists():
        def ours(p: Path) -> bool:
            rel = p.relative_to(out)
            if p.name in IGNORED or p.is_dir():
                return True
            return str(rel) in (".nojekyll", "index.html", "crate.html") or (rel.parts[0] == "guide" and len(rel.parts) == 2 and p.suffix == ".html")
        unexpected = sorted(str(p.relative_to(out)) for p in out.rglob("*") if not ours(p))
        if unexpected:
            raise SystemExit(f"{out} has files this script didn't make ({', '.join(unexpected)}); not wiping it")
    # make every page first: a broken kit raises here and leaves the old site alone
    parts, features, missions = load()
    version = kit_version()
    books = {m["mission"] for m in missions if m.get("guide", {}).get("steps")}
    pages = {"index.html": kid_page(missions, parts, features), "crate.html": crate_page(parts, features, missions, books=books),
             "guide/index.html": guide_index(missions, version), ".nojekyll": ""}
    for m in missions:
        if m.get("guide", {}).get("steps"):
            pages[f"guide/m{m['mission']:02d}.html"] = mission_page(m, parts, features, version)
    pages = {rel: with_theme(text) if rel.endswith(".html") else text for rel, text in pages.items()}
    if out.exists():
        shutil.rmtree(out)
    (out / "guide").mkdir(parents=True)
    for rel, text in pages.items():
        (out / rel).write_text(with_review_loader(rel, text) if rel.endswith(".html") else text)


def main():
    build(DIST)
    print("built", sorted(str(p.relative_to(DIST)) for p in DIST.rglob("*.html")))


if __name__ == "__main__":
    main()
