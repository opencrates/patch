"""The sync check and the site builder.

Each sync rule in the README gets a test that breaks a copy of the real kit in exactly that way and checks the
error is raised. A rule with no test here is a rule that can quietly stop working. Adapted from Skywave's
tests/test_tools.py (https://github.com/opencrates/skywave).

Patch has no written guide yet, so the guide-step rules run on a copy of the kit given a made-up test guide
(`TEST_GUIDE` below). It never goes in the real kit: guide steps come from a real build, not from a manual.
"""
import html
import importlib.util
import re
import shutil
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
# Words that would say where the maintainer's family lives, kept out of the public repo: one per line in the
# git-ignored .private-words file (empty or missing on CI and in other people's copies).
PRIVATE_FILE = ROOT / ".private-words"
PRIVATE = [w.strip() for w in (PRIVATE_FILE.read_text().splitlines() if PRIVATE_FILE.exists() else [])
           if w.strip() and not w.lstrip().startswith("#")]
TODAY = date(2026, 12, 6)


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
build_site = _load("build_site")


@pytest.fixture
def kit(tmp_path):
    """A copy of everything check.py reads, to break on purpose."""
    shutil.copytree(ROOT / "kit", tmp_path / "kit")
    (tmp_path / "bench").mkdir()
    return tmp_path


def edit_yaml(path, fn):
    doc = yaml.safe_load(path.read_text())
    fn(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))


def m01(kit):
    return kit / "kit/missions/01-wake-up-patch.yaml"


def errors(kit):
    return check.run(kit, today=TODAY)[0]


def assert_error(kit, pattern):
    errs = errors(kit)
    assert any(re.search(pattern, e) for e in errs), f"expected /{pattern}/ in {errs}"


BOX1 = ["m01-xrp", "m01-oled", "m01-qwiic-grove", "m01-qwiic-hub", "m01-buzzer", "m01-battery-holder", "m01-batteries",
        "m01-nest", "m01-harness", "m01-tools"]
TEST_GUIDE = {"status": "draft", "steps": [
    {"id": "m01-s01", "title": "Check the box", "who": "together", "minutes": 5, "parts": BOX1,
     "text": "A made-up step for the tests.", "check": "Every part is on the table."},
    {"id": "m01-s02", "title": "Say hello", "who": "kid", "minutes": 5, "features": ["moods"],
     "text": "Another made-up step.", "check": "The eyes blink.", "verify": "Made up for the tests."},
]}


@pytest.fixture
def guided(kit):
    """The kit copy, with a draft guide for Mission 1."""
    import copy
    edit_yaml(m01(kit), lambda d: d.update(guide=copy.deepcopy(TEST_GUIDE)))
    return kit


def test_real_kit_passes():
    errs, warns, counts = check.run(ROOT, today=TODAY)
    assert errs == [] and warns == []
    assert counts["parts"] >= 50 and counts["features"] >= 30


def test_untouched_copy_passes(kit):
    assert errors(kit) == []


def test_test_guide_passes_with_warnings_only(guided):
    errs, warns, _ = check.run(guided, today=TODAY)
    assert errs == []
    assert any("still to verify" in w for w in warns) and any("relies on moods, which is still planned" in w for w in warns)


# ---------- parts ----------

def rows(d, n=1):
    return next(m for m in d["missions"] if m["mission"] == n)["rows"]


def test_duplicate_part_id(kit):
    edit_yaml(kit / "kit/parts.yaml", lambda d: rows(d).append(dict(rows(d)[0])))
    assert_error(kit, "part id m01-xrp is used twice")


def test_part_id_under_wrong_mission(kit):
    edit_yaml(kit / "kit/parts.yaml", lambda d: rows(d)[0].update(id="m02-xrp"))
    assert_error(kit, "m02-xrp is listed under mission 1")


@pytest.mark.parametrize("price", [None, "about 10", True])
def test_part_without_a_real_price(kit, price):
    edit_yaml(kit / "kit/parts.yaml", lambda d: rows(d)[0].update(price=price))
    assert_error(kit, "m01-xrp has no price")


@pytest.mark.parametrize("status", ["ok", "test"])
def test_checked_price_needs_a_quote_date(kit, status):
    edit_yaml(kit / "kit/parts.yaml", lambda d: (rows(d)[0].update(price_status=status), rows(d)[0].pop("quoted")))
    assert_error(kit, f"m01-xrp is marked {status} .* no quoted date")


def test_stale_quote_is_a_warning():
    _, warns, _ = check.run(ROOT, today=date(2027, 3, 1))
    assert any("m01-xrp price was quoted 2026-11-24" in w for w in warns)


@pytest.mark.parametrize("field,value,msg", [
    ("price_status", "confirmed", "price_status should be ok, test or est"),
    ("kind", "box", "kind should be part, optional or shipping"),
    ("link", "http://example.com/", "link should start with https://"),
    ("buy_with", 2, "bought with mission 2; that has to be an earlier mission"),
    ("store", "corner-shop", "comes from store 'corner-shop'"),
])
def test_part_row_rules(kit, field, value, msg):
    edit_yaml(kit / "kit/parts.yaml", lambda d: rows(d)[0].update({field: value}))
    assert_error(kit, msg)


def test_a_store_needs_its_delivery_days(kit):
    edit_yaml(kit / "kit/parts.yaml", lambda d: d["stores"]["dfrobot"].update(days=[14, 7]))
    assert_error(kit, "store dfrobot needs days")


def test_parts_row_feature_rules(kit):
    edit_yaml(kit / "kit/parts.yaml", lambda d: rows(d, 2).append({"feature": "drive"}))
    assert_error(kit, "mission 2 lists feature drive, which features.yaml puts in mission 1")
    edit_yaml(kit / "kit/parts.yaml", lambda d: rows(d, 2).append({"feature": "teleport"}))
    assert_error(kit, "row points at feature teleport")


def test_parts_list_and_mission_file_agree_on_the_name(kit):
    edit_yaml(kit / "kit/parts.yaml", lambda d: d["missions"][0].update(name="Hello Patch"))
    assert_error(kit, "mission 1 is called 'Hello Patch', but its mission file calls it 'Wake Up, Patch'")


# ---------- features ----------

def feature(d, fid="drive"):
    return next(f for f in d["features"] if f["id"] == fid)


def test_duplicate_feature(kit):
    edit_yaml(kit / "kit/features.yaml", lambda d: d["features"].append(dict(feature(d))))
    assert_error(kit, "drive is listed twice")


@pytest.mark.parametrize("field,value,msg", [
    ("status", "done", "unknown status done"),
    ("kind", "app", "kind should be firmware, design or lesson"),
])
def test_feature_status_and_kind(kit, field, value, msg):
    edit_yaml(kit / "kit/features.yaml", lambda d: feature(d).update({field: value}))
    assert_error(kit, msg)


def test_built_feature_needs_a_path(kit):
    edit_yaml(kit / "kit/features.yaml", lambda d: feature(d).update(status="built"))
    assert_error(kit, "drive needs a path, where its file lives")


def test_built_feature_path_must_exist(kit):
    edit_yaml(kit / "kit/features.yaml", lambda d: feature(d).update(status="built", path="patchos/drive.py"))
    assert_error(kit, "drive is marked built but patchos/drive.py isn't in the repo")
    (kit / "patchos").mkdir()
    (kit / "patchos/drive.py").write_text("")
    assert errors(kit) == []


def test_mission_file_missing_one_of_its_features(kit):
    edit_yaml(m01(kit), lambda d: d["features"].remove("drive"))
    assert_error(kit, "features.yaml gives this mission drive, but the mission file doesn't list it")


def test_mission_file_lists_another_missions_feature(kit):
    edit_yaml(m01(kit), lambda d: d["features"].append("claw"))
    assert_error(kit, "lists claw, which features.yaml puts in mission 2")


def test_mission_file_lists_unknown_feature(kit):
    edit_yaml(m01(kit), lambda d: d["features"].append("teleport"))
    assert_error(kit, "lists feature teleport")


# ---------- missions and ranks ----------

def test_missing_mission_file(kit):
    (kit / "kit/missions/07-zapper.yaml").unlink()
    assert_error(kit, "no file for mission 7")


def test_two_files_for_one_mission(kit):
    shutil.copy(kit / "kit/missions/07-zapper.yaml", kit / "kit/missions/07-zapper-copy.yaml")
    assert_error(kit, "mission 7 has 2 files")


def test_mission_number_outside_range(kit):
    shutil.copy(m01(kit), kit / "kit/missions/13-extra.yaml")
    edit_yaml(kit / "kit/missions/13-extra.yaml", lambda d: d.update(mission=13, features=[]))
    assert_error(kit, "13 isn't a whole number from 1 to 12")


@pytest.mark.parametrize("change,msg", [
    (lambda d: d["ranks"][1].update(first=5), "no rank holds mission"),
    (lambda d: d["ranks"][3].update(last=11), "no rank holds mission"),
    (lambda d: d["ranks"][0].update(last=13), "needs a name and first <= last"),
    (lambda d: d["ranks"][0].update(color='red"><b>'), "color should be a hex color"),
])
def test_rank_rules(kit, change, msg):
    edit_yaml(kit / "kit/ranks.yaml", change)
    assert_error(kit, msg)


@pytest.mark.parametrize("text", ["<b>wow</b>", "Tom &amp; Jerry", "a > b", "&#60;script", "`code`"])
def test_kit_page_text_must_be_plain(kit, text):
    edit_yaml(m01(kit), lambda d: d["page"].update(learns=text))
    assert_error(kit, "page text has markup")


def test_guide_status_must_be_known(kit):
    edit_yaml(m01(kit), lambda d: d["guide"].update(status="done"))
    assert_error(kit, "guide status should be")


# ---------- guide steps ----------

def step(d, i=0):
    return d["guide"]["steps"][i]


@pytest.mark.parametrize("status", ["draft", "ready"])
def test_guide_with_no_steps(kit, status):
    edit_yaml(m01(kit), lambda d: d["guide"].update(status=status, steps=[]))
    assert_error(kit, f"guide is marked {status} but has no steps")


def test_duplicate_step_id(guided):
    edit_yaml(m01(guided), lambda d: d["guide"]["steps"].append(dict(step(d))))
    assert_error(guided, "step id m01-s01 is used twice")


def test_step_id_prefix(guided):
    edit_yaml(m01(guided), lambda d: step(d).update(id="m02-s01"))
    assert_error(guided, "should start with m01-s")


@pytest.mark.parametrize("field", ["title", "who", "minutes", "text", "check"])
def test_step_missing_field(guided, field):
    edit_yaml(m01(guided), lambda d: step(d).pop(field))
    assert_error(guided, f"missing {field}")


def test_step_who_must_be_known(guided):
    edit_yaml(m01(guided), lambda d: step(d).update(who="robot"))
    assert_error(guided, "who should be kid, grown-up, grown-up helps or together")


def test_step_uses_unknown_part(guided):
    edit_yaml(m01(guided), lambda d: step(d)["parts"].append("m01-flux-capacitor"))
    assert_error(guided, "uses part m01-flux-capacitor")


def test_step_uses_part_from_a_later_box(guided):
    edit_yaml(m01(guided), lambda d: step(d)["parts"].append("m02-claw"))
    assert_error(guided, "uses m02-claw, which doesn't arrive until mission 2")


def test_part_in_box_no_step_uses(guided):
    edit_yaml(m01(guided), lambda d: step(d)["parts"].remove("m01-nest"))
    assert_error(guided, "part m01-nest is in the box but no guide step uses it")


def test_optional_parts_need_no_step(guided):
    assert not any("m01-charger" in e for e in errors(guided))


def test_step_mentions_unknown_feature(guided):
    edit_yaml(m01(guided), lambda d: step(d).setdefault("features", []).append("teleporter"))
    assert_error(guided, "mentions feature teleporter")


def test_ready_guide_cannot_have_verify_notes_or_planned_features(guided):
    edit_yaml(m01(guided), lambda d: d["guide"].update(status="ready"))
    errs = errors(guided)
    assert any("still to verify" in e for e in errs)
    assert any("relies on moods, which is still planned" in e for e in errs)


def test_step_names_missing_bench_test(guided):
    edit_yaml(m01(guided), lambda d: step(d).update(bench=["test_does_not_exist"]))
    assert_error(guided, "names bench test test_does_not_exist")


@pytest.mark.parametrize("src,counts", [
    ("def test_ghost():\n    pass\n", True),
    ("class TestGhost:\n    def test_ghost(self):\n        pass\n", True),
    ("import pytest\n\n@pytest.mark.skipif(False, reason='x')\ndef test_ghost():\n    pass\n", True),
    ("async def test_ghost():\n    pass\n", True),
    ("class Helpers:\n    def test_ghost(self):\n        pass\n", False),
    ("def helper():\n    def test_ghost():\n        pass\n", False),
    ("import pytest\n\n@pytest.mark.skip\ndef test_ghost():\n    pass\n", False),
    ("from pytest import mark\n\n@mark.skip\ndef test_ghost():\n    pass\n", False),
    ("import pytest\n\n@pytest.mark.skipif(True, reason='x')\ndef test_ghost():\n    pass\n", False),
    ("import pytest\npytestmark = pytest.mark.skip\n\ndef test_ghost():\n    pass\n", False),
    ("import pytest\n\ndef test_ghost():\n    pytest.skip('later')\n", False),
    ("class TestG:\n    def __init__(self):\n        pass\n\n    def test_ghost(self):\n        pass\n", False),
])
def test_bench_tests_match_what_pytest_runs(guided, src, counts):
    (guided / "bench/test_ghost.py").write_text(src)
    edit_yaml(m01(guided), lambda d: step(d).update(bench=["test_ghost"]))
    errs = errors(guided)
    assert (not any("test_ghost" in e for e in errs)) == counts, errs


# ---------- the site ----------

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("dist")
    build_site.build(out)
    return out


@pytest.fixture
def guided_site(tmp_path, monkeypatch):
    """The site built from the real kit plus the test guide for Mission 1."""
    import copy
    real = build_site.load

    def with_guide():
        parts, features, missions = real()
        missions[0]["guide"] = copy.deepcopy(TEST_GUIDE)
        return parts, features, missions
    monkeypatch.setattr(build_site, "load", with_guide)
    build_site.build(tmp_path)
    return tmp_path


def test_site_has_every_page(site):
    names = {str(p.relative_to(site)) for p in site.rglob("*.html")}
    assert names == {"index.html", "crate.html", "guide/index.html", "design/index.html"}      # no box has a guide yet
    assert (site / ".nojekyll").exists()


def test_a_written_guide_gets_its_page(guided_site):
    assert (guided_site / "guide/m01.html").exists()
    assert 'href="m01.html"' in (guided_site / "guide/index.html").read_text()
    assert 'href="guide/m01.html"' in (guided_site / "crate.html").read_text()


def test_guide_lists_every_box_part(guided_site):
    html = (guided_site / "guide/m01.html").read_text()
    parts = yaml.safe_load((ROOT / "kit/parts.yaml").read_text())
    for r in next(m for m in parts["missions"] if m["mission"] == 1)["rows"]:
        assert build_site.e(r["name"]) in html, r["id"]


def test_guide_steps_are_anchored_and_link_to_prefilled_issues(guided_site):
    p = Links()
    p.feed((guided_site / "guide/m01.html").read_text())
    for s in TEST_GUIDE["steps"]:
        assert s["id"] in p.ids
    issues = [h for h in p.hrefs if "issues/new" in h]
    assert len(issues) == 2 * len(TEST_GUIDE["steps"])
    for h in issues:
        assert h.startswith("https://github.com/opencrates/patch/issues/new?")
        q = parse_qs(urlparse(h).query)
        assert q["labels"][0].startswith("feedback,") and q["title"][0].startswith("[m01-s")
        assert "Kit version:" in q["body"][0]


def test_guide_badges_say_what_isnt_proven(guided_site):
    html = (guided_site / "guide/m01.html").read_text()
    assert "To verify: Made up for the tests." in html
    assert "Software coming: Animated eyes and moods on the OLED" in html
    assert "Draft: help us test it" in html


def test_internal_links_resolve(guided_site):
    for page in guided_site.rglob("*.html"):
        p = Links()
        p.feed(page.read_text())
        for h in p.hrefs:
            if h.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = (page.parent / h.split("#")[0]).resolve()
            if target.is_dir():
                target = target / "index.html"
            assert target.exists(), f"{page.relative_to(guided_site)} links to missing {h}"


def test_outside_links_are_https(site):
    for page in site.rglob("*.html"):
        p = Links()
        p.feed(page.read_text())
        assert all(h.startswith("https://") for h in p.hrefs if h.startswith("http")), page


def test_kid_page_has_all_twelve_missions_in_their_ranks(site):
    html = (site / "index.html").read_text()
    for f in sorted((ROOT / "kit/missions").glob("*.yaml")):
        m = yaml.safe_load(f.read_text())
        assert build_site.e(m["name"]) in html and build_site.e(m["page"]["learns"]) in html
    for r in build_site.ranks():
        assert f">{r['name']}</span><span>Missions {r['first']}–{r['last']}" in html


def test_kid_page_is_a_full_standards_document(site):
    for page in ("index.html", "crate.html"):
        head = (site / page).read_text()[:200].lower()
        assert head.startswith("<!doctype html>") and '<html lang="en">' in head


def test_pages_escape_kit_text():
    parts, features, missions = build_site.load()
    missions[0]["page"]["learns"] = "<img src=x onerror=alert(1)>"
    parts["missions"][0]["rows"][0]["name"] = "<img src=x onerror=alert(2)>"
    parts["stores"]["sparkfun"]["name"] = '"><script>alert(3)</script>'
    kid = build_site.kid_page(missions, parts, features)
    crate = build_site.crate_page(parts, features, missions)
    assert "<img src=x" not in kid + crate and "<script>alert(3)" not in crate


def test_rebuild_removes_withdrawn_pages(tmp_path):
    (tmp_path / "guide").mkdir()
    (tmp_path / "guide" / "m07.html").write_text("old")
    build_site.build(tmp_path)
    assert not (tmp_path / "guide" / "m07.html").exists()


def test_build_refuses_to_wipe_an_unexpected_folder(tmp_path):
    (tmp_path / "important.txt").write_text("keep")
    with pytest.raises(SystemExit):
        build_site.build(tmp_path)
    assert (tmp_path / "important.txt").read_text() == "keep"


def test_build_ignores_finder_files_and_refuses_nested_strangers(tmp_path):
    build_site.build(tmp_path)
    (tmp_path / ".DS_Store").write_text("x")
    build_site.build(tmp_path)                                      # fine: Finder's file
    (tmp_path / "guide" / "family-notes.txt").write_text("keep")
    with pytest.raises(SystemExit):
        build_site.build(tmp_path)
    assert (tmp_path / "guide" / "family-notes.txt").exists()


def test_broken_kit_leaves_the_old_site(tmp_path, monkeypatch):
    build_site.build(tmp_path)
    monkeypatch.setattr(build_site, "load", lambda: (_ for _ in ()).throw(yaml.YAMLError("bad kit")))
    with pytest.raises(yaml.YAMLError):
        build_site.build(tmp_path)
    assert (tmp_path / "index.html").exists() and (tmp_path / "crate.html").exists()


# ---------- the crate guide and the numbers ----------

def money_in(html, label):
    m = re.search(r"<b>(\$[\d,]+)</b><span>" + re.escape(label), html)
    return m and m.group(1)


def test_crate_guide_has_a_box_for_every_mission_with_its_real_total(site):
    html = (site / "crate.html").read_text()
    parts, features, missions = build_site.load()
    year = 0
    for m in missions:
        n = m["mission"]
        rows_n = build_site.box_rows(parts, n)
        cost = build_site.box_cost(rows_n)
        year += cost
        box = html[html.index(f'id="box-{n}"'):]
        box = box[:box.index("</details>")]
        assert f"<b>{build_site.usd(cost, False)}</b>" in box, n
        for r in rows_n:
            assert build_site.e(r["name"].removeprefix("Optional: ")) in box, (n, r["id"])
    assert money_in(html, "parts for the whole year") == build_site.usd(year, False)


def test_the_year_matches_the_parts_research():
    """The parts research (2026-11-24) totaled about $387 for one of each part, before shipping and the charger."""
    parts, _, missions = build_site.load()
    year = sum(build_site.box_cost(build_site.box_rows(parts, m["mission"])) for m in missions)
    assert round(year) == 387


def test_optional_extras_stay_out_of_the_totals():
    parts, _, _ = build_site.load()
    rows_1 = build_site.box_rows(parts, 1)
    assert any(r["kind"] == "optional" for r in rows_1)
    assert build_site.box_cost(rows_1) == pytest.approx(sum(r["price"] for r in rows_1 if r["kind"] == "part"))


def test_each_store_order_adds_up(site):
    html = (site / "crate.html").read_text()
    for table in re.findall(r'<div class="order"><table><tbody>(.*?)</tbody>', html):
        for block in re.split(r'(?=<tr class="store">)', table)[1:]:
            total = float(re.search(r'<th class="num">\$([\d,.]+)</th>', block).group(1).replace(",", ""))
            items = [float(x.replace(",", "")) for x in re.findall(r'<td class="num">\$([\d,.]+)', block)]
            assert abs(sum(items) - total) < 0.01, block[:120]


def test_order_ahead_follows_the_slowest_store():
    parts = build_site.load()[0]
    stores = parts["stores"]
    assert build_site.ahead(build_site.box_lead(build_site.box_rows(parts, 3), stores)) == "order 2 weeks ahead"  # DFRobot
    assert build_site.ahead(build_site.box_lead(build_site.box_rows(parts, 11), stores)) == "order a week ahead"   # stickers
    assert build_site.ahead(0) == "nothing to order ahead"


def test_the_kid_page_and_crate_guide_agree_on_costs(site):
    kid, crate = (site / "index.html").read_text(), (site / "crate.html").read_text()
    assert f"<b>{money_in(crate, 'parts for the whole year')}</b><span>in parts for the year" in kid
    assert f"<b>{money_in(crate, 'Box 1, the robot itself')}</b><span>Box 1, the robot itself" in kid
    assert not re.search(r"<!--[A-Z]+-->", kid + crate), "every placeholder filled"


def test_both_pages_say_nobody_has_built_it_yet(site):
    for page in ("index.html", "crate.html"):
        assert "Nobody has built Patch yet" in (site / page).read_text(), page


def test_the_pages_point_at_the_public_repo_and_its_licenses(site):
    for page in ("index.html", "crate.html"):
        html = (site / page).read_text()
        assert 'href="https://github.com/opencrates/patch"' in html, page
        assert 'Patch is an <a href="https://opencrates.org/">Open Crate</a>' in html, page
    crate = (site / "crate.html").read_text()
    assert "MIT-licensed" in crate and "CC BY-SA" in crate
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert "Attribution-ShareAlike 4.0" in (ROOT / "LICENSE-content").read_text()


# ---------- words and privacy ----------

def whole_word(w: str) -> str:
    """A regex for w that won't match inside a longer word, but still matches 'name@' at the start of an address."""
    w = w.lower()
    return (r"(?<!\w)" if w[:1].isalnum() else "") + re.escape(w) + (r"(?!\w)" if w[-1:].isalnum() else "")


def test_whole_word_matches_an_address_prefix_but_not_inside_words():
    assert re.search(whole_word("pat@"), "mail pat@example.test") and not re.search(whole_word("pat@"), "spat@x")
    assert re.search(whole_word("64105"), "zip 64105.") and not re.search(whole_word("64105"), "1641059")


def test_site_keeps_private_things_private(site):
    text = "".join(p.read_text() for p in site.rglob("*.html")).lower()
    words = re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<style\b.*?</style>", " ", text))     # the words a reader sees
    for secret in ("pricing model", "margin", "refund", "signups", "per month", *PRIVATE):
        assert not re.search(whole_word(secret), words), secret
    for secret in PRIVATE:
        assert not re.search(whole_word(secret), text), secret
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text), "no email addresses on the public site"


@pytest.mark.parametrize("page", ["index.html", "crate.html", "guide/index.html"])
def test_nothing_on_the_pages_is_selling(site, page):
    html = (site / page).read_text().lower()
    for words in ("buy now", "subscribe", "best value", "/month", "suggested price", "skip or cancel", "installments",
                  "ships with", "add to cart", "order now", "ask us"):
        assert not re.search(whole_word(words), html), words


@pytest.mark.parametrize("page", ["index.html", "crate.html", "guide/index.html"])
def test_make_only_ever_means_making_the_crate(site, page):
    """Open Crates' words: a grown-up makes the crate (orders, prints, packs), a kid builds what's in it, and someone
    designs a crate. 'Make' never means anything else on the pages families read."""
    text = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", (site / page).read_text())
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    loose = [m.group(0) for m in re.finditer(r"(?i)\b(make|makes|making|made|maker|makers)\b.{0,24}", text)
             if not re.match(r"(?i)(make|makes|making) the crates?\b", m.group(0))]
    assert not loose, loose


def test_readme_has_no_hand_copied_numbers():
    """Costs live in kit/parts.yaml and the pages built from it; a dollar figure in the README would drift."""
    assert not re.search(r"\$\d", (ROOT / "README.md").read_text())


@pytest.mark.skipif(not PRIVATE, reason="no .private-words file in this copy")
def test_no_private_words_anywhere_in_the_repo():
    import subprocess
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True,
                           check=True).stdout.decode().split("\0")
    found = []
    for name in filter(None, files):
        path = ROOT / name
        if not path.is_file():
            continue
        text = path.read_bytes().decode("utf-8", "ignore").lower()
        found += [f"{name}: {w}" for w in PRIVATE if re.search(whole_word(w), text)]
    assert not found, found


def test_fine_print_shows_once_on_the_crate_guide_only(tmp_path):
    """The parts-and-steps disclaimer lives in kit/disclaimer.yaml and appears once, beside the shopping lists."""
    build_site.build(tmp_path)
    d = yaml.safe_load((ROOT / "kit/disclaimer.yaml").read_text())
    text = d["text"].format(age=d["age"])
    crate = (tmp_path / "crate.html").read_text()
    assert crate.count(build_site.e(text)) == 1
    for claim in ("recommendations only", "mistakes", "supervise", "Suggested age", "no warranty", "Nothing is sold"):
        assert claim in text
    for f in tmp_path.rglob("*.html"):
        if f.name != "crate.html":
            assert "recommendations only" not in f.read_text(), f


def test_every_page_carries_the_review_loader_that_stays_off_for_visitors(tmp_path):
    """Review mode (hub README): one tiny loader per page, which only loads the hub's review.js after ?edit, and which
    names a real kit file as the source of each page's words, so review notes lead back to kit/, not site/dist."""
    import json as _json
    build_site.build(tmp_path)
    pages = sorted(tmp_path.rglob("*.html"))
    assert pages
    for f in pages:
        text = f.read_text()
        assert text.count('k="oc-review"') == 1, f
        tag = text[text.index('<script>(function(){try{var q=new URLSearchParams'):]
        tag = tag[:tag.index("</script>")]
        assert 'if(localStorage.getItem(k)!=="1")return;' in tag            # visitors stop here
        assert tag.index("return;") < tag.index("createElement")
        cfg = _json.loads(re.search(r"var c=(\{.*?\}),s=", tag)[1])
        assert cfg["src"] == "https://opencrates.org/review.js"
        assert cfg["repo"] == "opencrates/patch"
        rel = f.relative_to(tmp_path).as_posix()
        source = cfg["kit"].split(";")[0].split(",")[0].split(" and ")[0]
        assert (build_site.ROOT / source).exists(), (rel, source)
        for pattern, hint in _json.loads(cfg["ids"]):
            re.compile(pattern)
            assert hint.startswith("kit/")
        assert text.index('k="oc-review"') > text.rfind("<body") or "<body" not in text


def test_review_loader_goes_before_the_end_of_any_page():
    assert build_site.with_review_loader("crate.html", "<html><body>x</body></html>").endswith("</script></body></html>")
    assert build_site.with_review_loader("index.html", "<html>x</html>").endswith("</script></html>")
    assert build_site.with_review_loader("index.html", "x").endswith("</script>")
    assert build_site.review_source("guide/m01-book.html").endswith(", levels (its parts list: kit/parts.yaml)")
    assert build_site.review_source("guide/m99.html") == "kit/missions/, guide"
    assert build_site.review_source("other.html") == "kit/"


# ---------- grown-up prep time (kit/missions prep:) ----------

def _missions():
    return build_site.load()[2]


def test_every_box_says_how_long_the_grown_ups_prep_takes():
    """prep: is the one place a box's prep time lives: whole minutes, honest about being an estimate, plain words."""
    missions = _missions()
    assert len(missions) == 12
    for m in missions:
        p = m.get("prep")
        assert isinstance(p, dict), m["mission"]
        assert isinstance(p["minutes"], int) and 5 <= p["minutes"] <= 240, m["mission"]
        assert isinstance(p["timed"], bool), m["mission"]
        assert p["what"].strip().endswith(".") and not re.search(r"[<>`]", p["what"]), m["mission"]
        assert re.search(r"\border\b|\borders\b", p["what"]) and "pack the box" in p["what"], m["mission"]


def test_prep_shows_as_an_estimate_until_a_family_times_it():
    m = {"prep": {"minutes": 45, "timed": False, "what": "x."}}
    assert build_site.prep_time(m) == "about 45 min (estimate)"
    m["prep"]["timed"] = True
    assert build_site.prep_time(m) == "about 45 min"
    assert build_site.prep_average([{"prep": {"minutes": 40}}, {"prep": {"minutes": 52}}]) == 45   # 46 → nearest 5
    assert build_site.prep_average([{"prep": {"minutes": 60}}, {"prep": {"minutes": 70}}]) == 65


def test_the_pages_show_each_boxs_prep_exactly_as_the_kit_says(site):
    """The drift check: change a box's prep in kit/missions and every page that shows it changes with it."""
    missions = _missions()
    crate = (site / "crate.html").read_text()
    kid = (site / "index.html").read_text()
    for m in missions:
        n, p = m["mission"], m["prep"]
        box = crate[crate.index(f'id="box-{n}"'):]
        box = box[:box.index("</details>")]
        assert f"about {p['minutes']} min of prep" in box, n
        assert html.escape(p["what"]) in box and build_site.prep_time(m) in box, n
        card = kid[kid.index(f'id="mission-{n}"'):]
        card = card[:card.index("</details>")]
        assert html.escape(build_site.prep_time(m)) in card, n
        guide = site / f"guide/m{n:02d}.html"
        if guide.exists():
            assert html.escape(p["what"]) in guide.read_text(), n
    avg = build_site.prep_average(missions)
    assert f"<b>{avg} min</b><span>your prep for a typical box" in crate


# ---------- light and dark (tools/theme.py) ----------

def test_every_page_has_one_theme_toggle_and_its_script_in_the_head(site):
    pages = sorted(site.rglob("*.html"))
    assert pages
    for f in pages:
        text = f.read_text()
        assert "<!--THEME-->" not in text, f
        assert text.count('class="oc-theme"') == 1, f
        assert text.count('value="light"') == 1 and text.count('value="dark"') == 1, f
        head = text[:text.index("<title")]
        assert 'localStorage.getItem(k)' in head and '"oc-theme"' in head, f      # runs before anything is drawn


def test_every_page_has_dark_colors_for_the_device_and_for_a_pick(site):
    for f in sorted(site.rglob("*.html")):
        text = f.read_text()
        assert re.search(r"prefers-color-scheme: ?dark\) ?\{ ?:root:where\(:not\(\[data-theme=light\]\)\)", text), f
        assert re.search(r":root:where\(\[data-theme=dark\]\) ?\{", text), f


# ---------- the design system (design/theme.json on opencrate.design) ----------

def test_the_theme_passes_the_design_check_with_every_rank_color():
    from opencrate import design
    from opencrate.kit import load as load_kit
    theme = design.load(ROOT / "design" / "theme.json")
    assert theme.name == "Patch" and theme.prefix == "pt"
    assert design.check(theme, load_kit(ROOT)) == []


def test_pages_use_tokens_not_raw_colors_or_fonts():
    import json as _json
    sources = {f.name: "".join(re.findall(r"<style>(.*?)</style>", f.read_text(), re.S)) for f in (ROOT / "site/templates").glob("*.html")}
    sources["build_site.py"] = (ROOT / "tools/build_site.py").read_text()
    for name, text in sources.items():
        assert not re.findall(r"#[0-9A-Fa-f]{6}\b", text.replace('"#mission-', "")), name
        assert "fonts.googleapis" not in text and "Chakra Petch" not in text, name


def test_site_has_the_design_reference_page_and_tokens(site):
    import json as _json
    page = (site / "design/index.html").read_text()
    assert "Patch design system" in page and "Every check passes" in page and "--pt-spark" in page
    tokens = _json.loads((site / "design/tokens.json").read_text())
    assert tokens["color"]["accent"]["$value"]["hex"] == "#1F6F8B"
    for f in ("index.html", "crate.html", "guide/index.html"):
        text = (site / f).read_text()
        assert "--oc-accent:#1F6F8B" in text and "fonts.googleapis.com" in text, f
    assert ".ocp-guide .year{" in (site / "crate.html").read_text() and ".ocp-build " in (site / "guide/index.html").read_text()


def test_every_page_uses_only_tokens_it_defines(site):
    from opencrate import design
    for f in sorted(site.rglob("*.html")):
        assert design.undefined_tokens(f.read_text()) == set(), f


def test_every_page_has_the_site_bar_favicon_and_link_preview(site):
    """The shared chrome (opencrate.design.chrome): the bar lists the crate's pages from any depth, marks the current
    one, and each page names its own address."""
    import yaml as _yaml
    crate = _yaml.safe_load((ROOT / "kit/crate.yaml").read_text())
    for f in sorted(site.rglob("*.html")):
        rel = f.relative_to(site).as_posix()
        text = f.read_text()
        assert text.count('<nav class="oc-sitebar"') == 1 and 'href="https://opencrates.org/"' in text, rel
        assert 'rel="icon" href="data:image/svg+xml,' in text and 'property="og:title"' in text, rel
        url = crate["site"] + ("" if rel == "index.html" else rel.removesuffix("index.html"))
        assert f'<link rel="canonical" href="{url}">' in text, rel
        current = {"index.html": "For kids", "crate.html": "Crate guide", "guide/index.html": "Build guide",
                   "design/index.html": "Design system"}.get(rel)
        if current:
            assert f'aria-current="page">{current}</a>' in text, rel
        assert text.count('aria-current="page"') == (1 if current else 0), rel
    deep = (site / "guide/index.html").read_text()
    assert 'href="../crate.html">Crate guide</a>' in deep and 'href="../design/">Design system</a>' in deep


def test_with_theme_needs_one_mark_and_a_title():
    theme = _load("theme")
    good = "<html><head><title>t</title></head><body><!--THEME--></body></html>"
    out = theme.with_theme(good)
    assert out.index(theme.HEAD) < out.index("<title") and theme.TOGGLE in out
    for bad in ("<title>t</title>no mark", "<title>t</title><!--THEME--><!--THEME-->", "<!--THEME--> but no title"):
        with pytest.raises(ValueError):
            theme.with_theme(bad)


# ---------- mission cards: short, with more on demand, and a list to jump to any of them ----------

def test_each_mission_has_a_card_to_jump_to_with_its_details_folded_away(site):
    kid = (site / "index.html").read_text()
    missions = _missions()
    for m in missions:
        assert kid.count(f'href="#mission-{m["mission"]}"') == 1 and kid.count(f'id="mission-{m["mission"]}"') == 1, m["mission"]
    assert 'class="more oc-more"' in kid and "location.hash" in kid


def test_each_boxs_prep_counts_the_orders_its_parts_list_really_needs():
    """'Place 3 orders' has to stay true when kit/parts.yaml changes: one order per store with nothing local about it
    (a hardware-store trip, your printer, things already at home and fees are not orders)."""
    local = {"hardware", "print", "print3d", "custom", "home", "fees", "printables"}
    parts, _, missions = build_site.load()
    for m in missions:
        n = m["mission"]
        stores = {r["store"] for r in build_site.box_rows(parts, n) if r.get("kind") == "part" and not r.get("for_box")}
        stores |= {r["store"] for pm in parts["missions"] if pm["mission"] != n for r in pm["rows"]
                   if "id" in r and r.get("kind") == "part" and r.get("buy_with") == n}
        orders = len(stores - local)
        said = re.search(r"Place (\d+) orders?", m["prep"]["what"])
        assert (int(said[1]) if said else 0) == orders, (n, orders, m["prep"]["what"])
        assert ("hardware" in stores) == ("hardware-store trip" in m["prep"]["what"]), n


def test_a_rebuild_over_the_card_the_ci_wrote_still_works(tmp_path):
    """CI writes crate.json into the built site; a second build into the same folder must not call it a stray file."""
    build_site.build(tmp_path)
    (tmp_path / "crate.json").write_text("{}")
    build_site.build(tmp_path)
    assert (tmp_path / "index.html").exists()


def test_a_mission_code_is_plain_words(kit):
    edit_yaml(sorted((kit / "kit/missions").glob("01-*.yaml"))[0], lambda d: d.update(code="<b>Blocks</b>"))
    assert_error(kit, r"has markup \('<b>Blocks</b>'\)")


def test_a_kit_the_review_loader_cant_read_leaves_the_old_site_alone(tmp_path, monkeypatch):
    """The loader needs `repo` in kit/crate.yaml; if that's wrong the build stops before it deletes the published site."""
    build_site.build(tmp_path)
    before = (tmp_path / "index.html").read_text()

    def broken(root):
        raise ValueError("kit/crate.yaml needs repo: owner/name")
    monkeypatch.setattr(build_site, "_load_kit", broken)
    with pytest.raises(ValueError, match="repo"):
        build_site.build(tmp_path)
    assert (tmp_path / "index.html").read_text() == before


def test_a_missing_fine_print_stops_the_build(monkeypatch):
    monkeypatch.setattr(build_site, "_disclaimer_html", lambda root: "")
    with pytest.raises(FileNotFoundError, match="disclaimer.yaml"):
        build_site.disclaimer_html()
