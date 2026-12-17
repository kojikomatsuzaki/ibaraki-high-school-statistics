#!/usr/bin/env python3
"""
Direct local-loopback (127.0.0.1) Playwright/Chromium verification,
accessibility measurement, PC & Mobile screenshot capture, and
PNG iTXt/XMP (Dublin Core) metadata embedding & verification.

STRICTLY LOCAL ONLY: binds exclusively to 127.0.0.1 on an ephemeral port and
shuts down immediately after verification. No external publication occurs.
"""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import os
import shutil
import socketserver
import struct
import subprocess
import sys
import threading
import zlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import yaml
from PIL import Image, PngImagePlugin
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"
AUDIT_DIR = ROOT / "audit"
SHOT_DIR = AUDIT_DIR / "screenshots"

JST = timezone(timedelta(hours=9))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass


def start_local_server(directory: Path) -> tuple[socketserver.TCPServer, int, threading.Thread]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port, t


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def pixel_digest(path: Path) -> str:
    with Image.open(path) as im:
        return hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest()


def build_xmp_packet(meta: dict[str, str]) -> str:
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
        ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
        ' xmlns:dcterms="http://purl.org/dc/terms/"'
        ' xmlns:xmp="http://ns.adobe.com/xap/1.0/">'
        '<rdf:Description rdf:about="">'
        f'<dc:title><rdf:Alt><rdf:li xml:lang="ja">{xml_escape(meta["title"])}</rdf:li></rdf:Alt></dc:title>'
        f'<dc:description><rdf:Alt><rdf:li xml:lang="ja">{xml_escape(meta["description"])}</rdf:li></rdf:Alt></dc:description>'
        f'<dc:creator><rdf:Seq><rdf:li>{xml_escape(meta["creator"])}</rdf:li></rdf:Seq></dc:creator>'
        f'<dc:contributor><rdf:Bag><rdf:li>{xml_escape(meta["contributor"])}</rdf:li></rdf:Bag></dc:contributor>'
        f'<dc:date><rdf:Seq><rdf:li>{xml_escape(meta["created"])}</rdf:li></rdf:Seq></dc:date>'
        f'<dc:language><rdf:Bag><rdf:li>ja</rdf:li></rdf:Bag></dc:language>'
        '<dc:type><rdf:Bag><rdf:li>StillImage</rdf:li></rdf:Bag></dc:type>'
        '<dc:format>image/png</dc:format>'
        f'<dc:identifier>{xml_escape(meta["identifier"])}</dc:identifier>'
        f'<dc:source>{xml_escape(meta["source"])}</dc:source>'
        f'<dc:rights><rdf:Alt><rdf:li xml:lang="x-default">{xml_escape(meta["rights"])}</rdf:li></rdf:Alt></dc:rights>'
        f'<dcterms:provenance>{xml_escape(meta["provenance"])}</dcterms:provenance>'
        f'<xmp:CreatorTool>{xml_escape(meta["software"])}</xmp:CreatorTool>'
        '</rdf:Description>'
        '</rdf:RDF>'
        '</x:xmpmeta>'
        '<?xpacket end="r"?>'
    )


def embed_and_verify_png_metadata(path: Path, meta: dict[str, str]) -> dict[str, Any]:
    before_px = pixel_digest(path)
    xmp = build_xmp_packet(meta)

    with Image.open(path) as im:
        width, height = im.size
        pnginfo = PngImagePlugin.PngInfo()
        pnginfo.add_itxt("XML:com.adobe.xmp", xmp, lang="", tkey="")
        pnginfo.add_itxt("Title", meta["title"], lang="ja", tkey="Title")
        pnginfo.add_itxt("Description", meta["description"], lang="ja", tkey="Description")
        pnginfo.add_itxt("Author", meta["creator"], lang="ja", tkey="Author")
        pnginfo.add_itxt("Creation Time", meta["created"])
        pnginfo.add_itxt("Software", meta["software"])
        pnginfo.add_itxt("Source", meta["source"], lang="ja", tkey="Source")
        pnginfo.add_itxt("Comment", f"Identifier={meta['identifier']}; Rights={meta['rights']}; Provenance={meta['provenance']}", lang="ja", tkey="Comment")
        tmp_path = path.with_suffix(".tmp.png")
        im.save(tmp_path, format="PNG", pnginfo=pnginfo, optimize=False)

    tmp_path.replace(path)
    after_px = pixel_digest(path)

    # Independent binary PNG chunk parser verification (CRC + iTXt extraction)
    extracted_itxt: dict[str, str] = {}
    crc_errors = []
    raw = path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n", "Invalid PNG signature"
    pos = 8
    while pos < len(raw):
        length = struct.unpack(">I", raw[pos:pos + 4])[0]
        ctype = raw[pos + 4:pos + 8]
        cdata = raw[pos + 8:pos + 8 + length]
        crc_expected = struct.unpack(">I", raw[pos + 8 + length:pos + 12 + length])[0]
        crc_calc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        if crc_calc != crc_expected:
            crc_errors.append(ctype.decode("ascii", errors="replace"))
        if ctype == b"iTXt":
            nul1 = cdata.index(b"\x00")
            keyword = cdata[:nul1].decode("latin1")
            comp_flag = cdata[nul1 + 1]
            # skip comp_flag(1), comp_method(1), lang_tag(nul), translated_kw(nul)
            rest = cdata[nul1 + 3:]
            nul2 = rest.index(b"\x00")
            rest2 = rest[nul2 + 1:]
            nul3 = rest2.index(b"\x00")
            text_bytes = rest2[nul3 + 1:]
            if comp_flag == 1:
                text_bytes = zlib.decompress(text_bytes)
            extracted_itxt[keyword] = text_bytes.decode("utf-8")
        pos += 12 + length

    # Also verify with Pillow re-open
    with Image.open(path) as im2:
        im2.load()
        pil_keys = sorted(im2.info.keys())

    # Optional exiftool verification if available
    exiftool_ok = None
    if shutil.which("exiftool"):
        et = subprocess.run(["exiftool", "-j", str(path)], capture_output=True, text=True)
        exiftool_ok = (et.returncode == 0 and meta["identifier"] in et.stdout)

    return {
        "file": str(path.relative_to(ROOT)),
        "width": width,
        "height": height,
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "pixel_identical_after_metadata_embed": (before_px == after_px),
        "png_crc_errors": crc_errors,
        "itxt_keywords_extracted": sorted(extracted_itxt.keys()),
        "xmp_embedded_and_extracted": (
            "XML:com.adobe.xmp" in extracted_itxt
            and meta["identifier"] in extracted_itxt["XML:com.adobe.xmp"]
            and meta["title"] in extracted_itxt["XML:com.adobe.xmp"]
        ),
        "pil_readable_keys": pil_keys,
        "exiftool_verified": exiftool_ok,
    }


DOM_A11Y_JS = r"""
() => {
  function parseColor(str) {
    const m = str && str.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/);
    if (!m) return null;
    return { r: +m[1], g: +m[2], b: +m[3], a: m[4] === undefined ? 1 : +m[4] };
  }
  function relLum(c) {
    const s = [c.r, c.g, c.b].map(v => {
      const n = v / 255;
      return n <= 0.03928 ? n / 12.92 : Math.pow((n + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];
  }
  function contrast(fg, bg) {
    const l1 = relLum(fg), l2 = relLum(bg);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  function effectiveBg(el) {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = parseColor(getComputedStyle(cur).backgroundColor);
      if (bg && bg.a > 0.1) return bg;
      cur = cur.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }
  function isVisible(el) {
    const style = getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || +style.opacity === 0) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  // Landmarks
  const landmarks = {
    header: document.querySelectorAll('header').length,
    nav: document.querySelectorAll('nav').length,
    main: document.querySelectorAll('main').length,
    footer: document.querySelectorAll('footer').length,
    skip_link: !!document.querySelector('a.skip-link[href="#main-content"]'),
    lang_attr: document.documentElement.getAttribute('lang'),
  };

  // Headings in visible DOM
  const visibleHeadings = Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,h6'))
    .filter(isVisible)
    .map(h => ({ tag: h.tagName, level: +h.tagName[1], text: h.textContent.trim().slice(0, 40) }));
  let headingSkips = [];
  for (let i = 1; i < visibleHeadings.length; i++) {
    if (visibleHeadings[i].level - visibleHeadings[i - 1].level > 1) {
      headingSkips.push([visibleHeadings[i - 1], visibleHeadings[i]]);
    }
  }

  // SVG charts accessibility
  const svgs = Array.from(document.querySelectorAll('svg.chart-svg')).filter(isVisible);
  const svgChecks = svgs.map(s => ({
    role: s.getAttribute('role'),
    aria_label: !!s.getAttribute('aria-label'),
    has_title: !!s.querySelector('title'),
    has_desc: !!s.querySelector('desc'),
  }));

  // Tables accessibility
  const tables = Array.from(document.querySelectorAll('table')).filter(isVisible);
  const tableChecks = tables.map(t => ({
    has_caption: !!t.querySelector('caption'),
    th_with_scope: t.querySelectorAll('th[scope]').length,
    th_without_scope: t.querySelectorAll('th:not([scope])').length,
  }));

  // Interactive controls accessible name check
  const interactives = Array.from(document.querySelectorAll('a, button, input, select, textarea')).filter(isVisible);
  const unnamedControls = [];
  for (const el of interactives) {
    const aria = el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
    const txt = (el.textContent || '').trim();
    const id = el.getAttribute('id');
    const lbl = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`) : el.closest('label');
    if (!aria && !txt && !lbl) {
      unnamedControls.push(el.outerHTML.slice(0, 120));
    }
  }

  // Contrast sampling on visible text-bearing elements
  const selectors = 'h1,h2,h3,p,a,button,th,td,label,.badge,.kpi-value,.kpi-label,.kpi-meta,.prepub-ribbon';
  const els = Array.from(document.querySelectorAll(selectors)).filter(isVisible);
  let minRatio = 99;
  const lowContrast = [];
  let checkedCount = 0;
  for (const el of els) {
    const directText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (!directText) continue;
    const cs = getComputedStyle(el);
    const fg = parseColor(cs.color);
    const bg = effectiveBg(el);
    if (!fg || !bg) continue;
    checkedCount++;
    const ratio = contrast(fg, bg);
    if (ratio < minRatio) minRatio = ratio;
    const fontSize = parseFloat(cs.fontSize) || 14;
    const bold = parseInt(cs.fontWeight, 10) >= 700;
    const isLarge = fontSize >= 24 || (fontSize >= 18.66 && bold);
    const threshold = isLarge ? 3.0 : 4.5;
    if (ratio < threshold) {
      lowContrast.push({
        tag: el.tagName,
        cls: el.className,
        text: el.textContent.trim().slice(0, 30),
        ratio: +ratio.toFixed(2),
        threshold,
        fg: cs.color,
        bg: `rgb(${bg.r},${bg.g},${bg.b})`,
      });
    }
  }

  return {
    landmarks,
    h1_count: visibleHeadings.filter(h => h.level === 1).length,
    heading_skips: headingSkips,
    visible_chart_svgs: svgChecks.length,
    svg_all_accessible: svgChecks.every(s => s.role === 'img' && s.aria_label && s.has_title && s.has_desc),
    visible_tables: tableChecks.length,
    tables_all_accessible: tableChecks.every(t => t.has_caption && t.th_without_scope === 0),
    interactive_count: interactives.length,
    unnamed_controls: unnamedControls,
    contrast_checked_elements: checkedCount,
    min_contrast_ratio: checkedCount > 0 ? +minRatio.toFixed(2) : null,
    low_contrast_violations: lowContrast.slice(0, 20),
    horizontal_overflow_px: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
  };
}
"""


def main() -> None:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    now_iso = datetime.now(JST).isoformat(timespec="seconds")

    httpd, port, _thread = start_local_server(SITE_DIR)
    base_url = f"http://127.0.0.1:{port}/index.html"
    print(f"Started local-only server at {base_url}")

    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    view_a11y_pc: dict[str, Any] = {}
    view_a11y_mobile: dict[str, Any] = {}
    functional_tests: list[dict[str, Any]] = []
    screenshots_meta: list[dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            chrome_path = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
            launch_kwargs: dict[str, Any] = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if chrome_path:
                launch_kwargs["executable_path"] = chrome_path
            browser = p.chromium.launch(**launch_kwargs)
            # --------------------------------------------------------------
            # A. Desktop PC Verification (1440 x 900)
            # --------------------------------------------------------------
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ja-JP")
            page = ctx.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("response", lambda res: failed_requests.append(f"{res.status} {res.url}") if res.status >= 400 else None)

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#panel-overview:not(.hidden) .kpi-card")

            # Capture & audit all 6 tabs on PC
            pc_views = [
                ("overview", "pc_01_overview.png", "概要・収録範囲・利用上の注意（PC 1440×900）"),
                ("schools", "pc_02_schools.png", "県立高校別探索 102コード一覧（PC 1440×900）"),
                ("regions", "pc_03_regions.png", "地域別・44市町村別比較 公式地域区分3系統（PC 1440×900）"),
                ("dynamics", "pc_04_dynamics.png", "在学動態・疑似コホート・中途退学統計（PC 1440×900）"),
                ("destinations", "pc_05_destinations.png", "卒業後の進路 排他分類A〜Gと非加算再掲R1・R2（PC 1440×900）"),
                ("provenance", "pc_06_provenance.png", "出典・来歴・原資料不一致・権利および再現手順（PC 1440×900）"),
            ]

            for vkey, fname, desc_ja in pc_views:
                page.click(f"#tab-{vkey}")
                page.wait_for_selector(f"#panel-{vkey}:not(.hidden)")
                page.wait_for_timeout(150)
                view_a11y_pc[vkey] = page.evaluate(DOM_A11Y_JS)
                shot_path = SHOT_DIR / fname
                page.screenshot(path=str(shot_path), full_page=True)
                screenshots_meta.append(embed_and_verify_png_metadata(shot_path, {
                    "identifier": f"IBK-HS-DB-V02-SHOT-{fname.replace('.png', '').upper()}",
                    "title": f"茨城県高等学校在学動態・進路統計DB 公開前完成案 {desc_ja}",
                    "description": f"v0.2 公開前静的Webサイトのローカル閉域動作確認キャプチャ（{desc_ja}）。Playwright/Chromium実ブラウザ描画。",
                    "creator": "草場まな (Mana Kusaba) / 小松崎浩司プロジェクト",
                    "contributor": "Manus AI (草場まな: Web実装・自動検証・キャプチャ生成)",
                    "created": now_iso,
                    "source": "茨城県高等学校在学動態・進路統計DB 正本YAML (data/master/) および導出統計 (data/derived/)",
                    "rights": "Undecided (pre-publication audit draft; owner final approval pending)",
                    "provenance": "Direct headless Chromium capture against local loopback 127.0.0.1 static build (no external publication)",
                    "software": "Playwright Chromium + Python Pillow PngInfo iTXt/XMP",
                }))

            # Functional Test 1: Keyboard WAI-ARIA tab navigation (ArrowRight, Home, End)
            page.focus("#tab-overview")
            page.keyboard.press("ArrowRight")
            tab_after_right = page.evaluate("document.activeElement.id")
            page.keyboard.press("End")
            tab_after_end = page.evaluate("document.activeElement.id")
            page.keyboard.press("Home")
            tab_after_home = page.evaluate("document.activeElement.id")
            functional_tests.append({
                "test_id": "FT-KEY-01",
                "name": "WAI-ARIA keyboard tab navigation (ArrowRight / End / Home)",
                "passed": (tab_after_right == "tab-schools" and tab_after_end == "tab-provenance" and tab_after_home == "tab-overview"),
                "observed": {"after_right": tab_after_right, "after_end": tab_after_end, "after_home": tab_after_home},
            })

            # Functional Test 2: Schools search, reorg filter, modal open, screenshot, Escape close + focus return
            page.click("#tab-schools")
            page.wait_for_selector("#school-search-input")
            page.check("#school-reorg-checkbox")
            reorg_text = page.locator("#school-count-summary").inner_text()
            page.uncheck("#school-reorg-checkbox")
            page.fill("#school-search-input", "水戸第一")
            mito_text = page.locator("#school-count-summary").inner_text()
            open_btn = page.locator(".open-school-btn").first
            open_btn_code = open_btn.get_attribute("data-school-code")
            open_btn.click()
            page.wait_for_selector("#school-modal-backdrop:not(.hidden)")
            page.wait_for_timeout(150)
            modal_title = page.locator("#modal-school-title").inner_text()
            modal_shot = SHOT_DIR / "pc_02b_school_modal_mito1.png"
            page.screenshot(path=str(modal_shot), full_page=False)
            screenshots_meta.append(embed_and_verify_png_metadata(modal_shot, {
                "identifier": "IBK-HS-DB-V02-SHOT-PC_02B_SCHOOL_MODAL_MITO1",
                "title": "茨城県高等学校在学動態・進路統計DB 学校詳細モーダル（水戸第一高等学校・PC 1440×900）",
                "description": "県立高校別探索から水戸第一高等学校の詳細モーダルを開いた状態のローカル閉域キャプチャ。",
                "creator": "草場まな (Mana Kusaba) / 小松崎浩司プロジェクト",
                "contributor": "Manus AI (草場まな: Web実装・自動検証・キャプチャ生成)",
                "created": now_iso,
                "source": "data/master/schools.yaml, school_admissions_r04_r08.yaml, school_enrollment_r08.yaml",
                "rights": "Undecided (pre-publication audit draft; owner final approval pending)",
                "provenance": "Direct headless Chromium capture against local loopback 127.0.0.1 static build",
                "software": "Playwright Chromium + Python Pillow PngInfo iTXt/XMP",
            }))
            page.keyboard.press("Escape")
            modal_closed = page.locator("#school-modal-backdrop.hidden").count() == 1
            focused_after_esc = page.evaluate("document.activeElement && document.activeElement.getAttribute('data-school-code')")
            functional_tests.append({
                "test_id": "FT-SCH-01",
                "name": "Schools reorg filter (17 incl. Makabe receiver), search (水戸第一), modal open, Escape close & focus restore",
                "passed": ("17 / 102" in reorg_text and "1 / 102" in mito_text and "水戸第一" in modal_title and modal_closed and focused_after_esc == open_btn_code),
                "observed": {
                    "reorg_summary": reorg_text,
                    "mito_summary": mito_text,
                    "modal_title": modal_title,
                    "modal_closed": modal_closed,
                    "focus_restored_code": focused_after_esc,
                },
            })

            # Functional Test 3: Regional 3-scheme switcher & Hitachiomiya/Daigo boundary shift verification
            page.click("#tab-regions")
            page.wait_for_selector(".reg-scheme-btn")
            page.click('.reg-scheme-btn[data-scheme="pref_5region"]')
            pref_kenhoku = page.locator("#panel-regions table").first.locator("tbody tr").first.inner_text()
            page.click('.reg-scheme-btn[data-scheme="edu_office_jurisdiction"]')
            edu_rows = page.locator("#panel-regions table").first.locator("tbody tr").all_inner_texts()
            edu_mito = edu_rows[0]
            edu_kenhoku = edu_rows[1]
            functional_tests.append({
                "test_id": "FT-REG-01",
                "name": "3-scheme regional switch shifts Hitachiomiya & Daigo (2 schools, 198 entrants in FY2026 FT) between 県北 and 水戸",
                "passed": ("県北" in pref_kenhoku and "水戸" in edu_mito and "県北" in edu_kenhoku and pref_kenhoku != edu_kenhoku),
                "observed": {
                    "pref_5region_row0": pref_kenhoku.replace("\t", " | "),
                    "edu_office_row0_mito": edu_mito.replace("\t", " | "),
                    "edu_office_row1_kenhoku": edu_kenhoku.replace("\t", " | "),
                },
            })

            # Functional Test 4: Dynamics setter switch & PT G3->G4 withheld text
            page.click("#tab-dynamics")
            page.wait_for_selector(".cohort-setter-btn")
            pt_withheld_visible = "3→4年比率：算出見合わせ" in page.locator("#panel-dynamics").inner_text()
            # AUD-01 DOM check & focused capture of Chikusei / Sakuragawa / Hitachiota municipal cohort notes
            chikusei_row = page.locator("#panel-dynamics tr", has_text="筑西市").first
            chikusei_text = chikusei_row.inner_text()
            chikusei_row.scroll_into_view_if_needed()
            page.wait_for_timeout(150)
            aud01_shot = SHOT_DIR / "pc_04b_chikusei_reorg_note.png"
            page.screenshot(path=str(aud01_shot), full_page=False)
            screenshots_meta.append(embed_and_verify_png_metadata(aud01_shot, {
                "identifier": "IBK-HS-DB-V021-SHOT-PC_04B_CHIKUSEI_REORG_NOTE",
                "title": "茨城県高等学校在学動態・進路統計DB AUD-01修正確認 筑西市等再編注記（PC 1440×900）",
                "description": "AUD-01修正後の市町村別全日制疑似コホート表における筑西市（明野高校→真壁高校機能統合・出典SRC-IBK-EDU-REFORM-II）等の表示確認キャプチャ。",
                "creator": "草場まな (Mana Kusaba) / 小松崎浩司プロジェクト",
                "contributor": "Manus AI (草場まな: Web実装・自動検証・キャプチャ生成)",
                "created": now_iso,
                "source": "data/master/schools.yaml, data/derived/json/pseudo_cohorts_r04_r07.json",
                "rights": "Undecided (pre-publication audit draft; owner final approval pending)",
                "provenance": "Direct headless Chromium capture against local loopback 127.0.0.1 static build (AUD-01 fix verification)",
                "software": "Playwright Chromium + Python Pillow PngInfo iTXt/XMP",
            }))
            functional_tests.append({
                "test_id": "FT-AUD01-01",
                "name": "AUD-01 Chikusei municipal cohort note displays Akeno->Makabe functional integration with source ID and no Shimodate2 misstatement",
                "passed": ("明野高等学校" in chikusei_text and "真壁高等学校" in chikusei_text and "機能統合" in chikusei_text and "SRC-IBK-EDU-REFORM-II" in chikusei_text and "下館第二" not in chikusei_text),
                "observed": {"chikusei_row_text": chikusei_text.replace("\t", " | ")},
            })
            page.click('.cohort-setter-btn[data-setter="setter_private"]')
            priv_caption = page.locator("#panel-dynamics table").first.locator("caption").inner_text()
            functional_tests.append({
                "test_id": "FT-DYN-01",
                "name": "Dynamics setter switch & explicit PT G3->G4 withheld badge",
                "passed": (pt_withheld_visible and "私立" in priv_caption),
                "observed": {"pt_withheld_visible": pt_withheld_visible, "private_caption": priv_caption},
            })

            # Functional Test 5: Destinations mode switch & R1/R2 non-additive separation
            page.click("#tab-destinations")
            page.wait_for_selector(".dest-mode-btn")
            page.click('.dest-mode-btn[data-mode="setter_4yr"]')
            setter_rows_cnt = page.locator("#panel-destinations table").first.locator("tbody tr").count()
            page.click('.dest-mode-btn[data-mode="regional_4yr"]')
            reg_dest_cnt = page.locator("#panel-destinations table").first.locator("tbody tr").count()
            r1r2_heading = "非加算・再掲" in page.locator("#panel-destinations").inner_text()
            functional_tests.append({
                "test_id": "FT-DST-01",
                "name": "Destinations series switch (5yr pref / 4yr setter=8 rows / regional=5 rows) & R1/R2 separation",
                "passed": (setter_rows_cnt == 8 and reg_dest_cnt == 5 and r1r2_heading),
                "observed": {"setter_rows": setter_rows_cnt, "regional_rows": reg_dest_cnt, "r1r2_separated": r1r2_heading},
            })

            # Functional Test 6: Provenance source search (正誤表 -> 2 errata records)
            page.click("#tab-provenance")
            page.wait_for_selector("#source-search-input")
            page.fill("#source-search-input", "正誤表")
            errata_rows = page.locator("#panel-provenance table").first.locator("tbody tr").count()
            functional_tests.append({
                "test_id": "FT-PRV-01",
                "name": "Provenance source search filters both July & August R7 errata (2 rows)",
                "passed": (errata_rows == 2),
                "observed": {"errata_matching_rows": errata_rows},
            })

            # Functional Test 7 (AUD-02): Click SRC-ESTAT-DROPOUT-R07 on Overview KPI -> jumps to Provenance & resolves exact 1 row
            page.click("#tab-overview")
            page.wait_for_selector('.source-jump-btn[data-source-id="SRC-ESTAT-DROPOUT-R07"]')
            page.click('.source-jump-btn[data-source-id="SRC-ESTAT-DROPOUT-R07"]')
            page.wait_for_selector("#panel-provenance:not(.hidden) tr.source-row-exact")
            page.wait_for_timeout(150)
            traced_rows = page.locator("#panel-provenance table").first.locator("tbody tr").count()
            traced_text = page.locator("#panel-provenance tr.source-row-exact").first.inner_text()
            traced_href = page.locator("#panel-provenance tr.source-row-exact a").first.get_attribute("href")
            aud02_shot = SHOT_DIR / "pc_06b_source_trace_dropout_r07.png"
            page.screenshot(path=str(aud02_shot), full_page=False)
            screenshots_meta.append(embed_and_verify_png_metadata(aud02_shot, {
                "identifier": "IBK-HS-DB-V021-SHOT-PC_06B_SOURCE_TRACE_DROPOUT_R07",
                "title": "茨城県高等学校在学動態・進路統計DB AUD-02修正確認 出典ID台帳追跡（PC 1440×900）",
                "description": "概要中退KPIの出典IDボタン SRC-ESTAT-DROPOUT-R07 をクリックして情報源台帳の該当一次資料へ直接追跡した状態のキャプチャ。",
                "creator": "草場まな (Mana Kusaba) / 小松崎浩司プロジェクト",
                "contributor": "Manus AI (草場まな: Web実装・自動検証・キャプチャ生成)",
                "created": now_iso,
                "source": "sources/source_registry.yaml, data/derived/json/overview_summary.json",
                "rights": "Undecided (pre-publication audit draft; owner final approval pending)",
                "provenance": "Direct headless Chromium capture against local loopback 127.0.0.1 static build (AUD-02 fix verification)",
                "software": "Playwright Chromium + Python Pillow PngInfo iTXt/XMP",
            }))
            functional_tests.append({
                "test_id": "FT-AUD02-01",
                "name": "AUD-02 Overview dropout KPI source_id (SRC-ESTAT-DROPOUT-R07) clicks through to exact 1 registry row with e-Stat primary URL",
                "passed": (traced_rows == 1 and "SRC-ESTAT-DROPOUT-R07" in traced_text and "e-stat.go.jp" in (traced_href or "")),
                "observed": {"traced_rows": traced_rows, "traced_href": traced_href, "traced_text": traced_text.replace("\t", " | ")[:160]},
            })
            ctx.close()

            # --------------------------------------------------------------
            # B. Mobile Verification (390 x 844, iPhone-class viewport)
            # --------------------------------------------------------------
            mctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                is_mobile=True,
                has_touch=True,
                locale="ja-JP",
            )
            mpage = mctx.new_page()
            mpage.on("console", lambda m: console_errors.append(f"[mobile] {m.text}") if m.type == "error" else None)
            mpage.on("pageerror", lambda err: page_errors.append(f"[mobile] {err}"))
            mpage.on("response", lambda res: failed_requests.append(f"[mobile] {res.status} {res.url}") if res.status >= 400 else None)

            mpage.goto(base_url, wait_until="networkidle")
            mpage.wait_for_selector("#panel-overview:not(.hidden) .kpi-card")

            mobile_shots = {
                "overview": ("mobile_01_overview.png", "概要・主要KPI（モバイル 390×844）"),
                "schools": ("mobile_02_schools.png", "県立高校別探索（モバイル 390×844）"),
                "dynamics": ("mobile_04_dynamics.png", "在学動態・疑似コホート（モバイル 390×844）"),
                "destinations": ("mobile_05_destinations.png", "卒業後の進路（モバイル 390×844）"),
            }
            for vkey in ("overview", "schools", "regions", "dynamics", "destinations", "provenance"):
                mpage.click(f"#tab-{vkey}")
                mpage.wait_for_selector(f"#panel-{vkey}:not(.hidden)")
                mpage.wait_for_timeout(150)
                view_a11y_mobile[vkey] = mpage.evaluate(DOM_A11Y_JS)
                if vkey in mobile_shots:
                    fname, desc_ja = mobile_shots[vkey]
                    mpath = SHOT_DIR / fname
                    mpage.screenshot(path=str(mpath), full_page=False)
                    screenshots_meta.append(embed_and_verify_png_metadata(mpath, {
                        "identifier": f"IBK-HS-DB-V02-SHOT-{fname.replace('.png', '').upper()}",
                        "title": f"茨城県高等学校在学動態・進路統計DB 公開前完成案 {desc_ja}",
                        "description": f"v0.2 公開前静的Webサイトのモバイル実機相当ビューポート（390×844, DPR=2）ローカル閉域キャプチャ（{desc_ja}）。",
                        "creator": "草場まな (Mana Kusaba) / 小松崎浩司プロジェクト",
                        "contributor": "Manus AI (草場まな: Web実装・自動検証・キャプチャ生成)",
                        "created": now_iso,
                        "source": "茨城県高等学校在学動態・進路統計DB 正本YAML (data/master/) および導出統計 (data/derived/)",
                        "rights": "Undecided (pre-publication audit draft; owner final approval pending)",
                        "provenance": "Direct headless Chromium mobile viewport capture against local loopback 127.0.0.1 static build",
                        "software": "Playwright Chromium + Python Pillow PngInfo iTXt/XMP",
                    }))
            mctx.close()
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
        print("Stopped local-only server.")

    all_functional_pass = all(t["passed"] for t in functional_tests)
    pc_overflow_zero = all(v["horizontal_overflow_px"] == 0 for v in view_a11y_pc.values())
    mobile_overflow_zero = all(v["horizontal_overflow_px"] == 0 for v in view_a11y_mobile.values())
    pc_contrast_zero = all(len(v["low_contrast_violations"]) == 0 for v in view_a11y_pc.values())
    svg_a11y_all = all(v["svg_all_accessible"] for v in view_a11y_pc.values())
    table_a11y_all = all(v["tables_all_accessible"] for v in view_a11y_pc.values())
    unnamed_zero = all(len(v["unnamed_controls"]) == 0 for v in view_a11y_pc.values())
    heading_ok = all(v["h1_count"] == 1 and len(v["heading_skips"]) == 0 for v in view_a11y_pc.values())
    meta_ok = all(s["pixel_identical_after_metadata_embed"] and s["xmp_embedded_and_extracted"] and len(s["png_crc_errors"]) == 0 for s in screenshots_meta)

    overall_pass = (
        len(console_errors) == 0
        and len(page_errors) == 0
        and len(failed_requests) == 0
        and all_functional_pass
        and pc_overflow_zero
        and mobile_overflow_zero
        and pc_contrast_zero
        and svg_a11y_all
        and table_a11y_all
        and unnamed_zero
        and heading_ok
        and meta_ok
    )

    result = {
        "schema_version": "0.2.0",
        "executed_at": now_iso,
        "executor": "草場まな (Mana Kusaba)",
        "verification_environment": {
            "mode": "direct_local_loopback_chromium",
            "host": "127.0.0.1 (ephemeral port, shut down after run; zero external exposure)",
            "viewports": {"pc": "1440x900", "mobile": "390x844 (DPR=2, touch)"},
        },
        "overall_status": "ALL_PASS" if overall_pass else "HAS_ISSUES",
        "summary_flags": {
            "console_errors": len(console_errors),
            "page_errors": len(page_errors),
            "failed_requests": len(failed_requests),
            "all_functional_tests_pass": all_functional_pass,
            "pc_zero_horizontal_overflow": pc_overflow_zero,
            "mobile_zero_horizontal_overflow": mobile_overflow_zero,
            "wcag_aa_contrast_violations_zero": pc_contrast_zero,
            "svg_charts_all_accessible": svg_a11y_all,
            "tables_all_accessible": table_a11y_all,
            "unnamed_controls_zero": unnamed_zero,
            "heading_hierarchy_valid": heading_ok,
            "png_metadata_embedded_and_verified": meta_ok,
        },
        "runtime_errors": {
            "console_errors": console_errors,
            "page_errors": page_errors,
            "failed_requests": failed_requests,
        },
        "functional_tests": functional_tests,
        "a11y_pc_by_view": view_a11y_pc,
        "a11y_mobile_by_view": view_a11y_mobile,
        "screenshots_with_verified_metadata": screenshots_meta,
        "explicitly_unverified_items": [
            "実機スクリーンリーダー（macOS VoiceOver / Windows NVDA / iOS VoiceOver）による人間主体の読み上げ聴取テスト（ヘッドレスLinuxサンドボックスのため未実施）",
            "実機iPhone/Androidタッチ端末の指先操作・ピンチ拡大テスト（390x844 Chromiumモバイルエミュレーションで代替確認）",
            "外部公開環境（GitHub Pages等）でのHTTPS配信・キャッシュ挙動（オーナー最終承認前の外部公開禁止規定により未実施）",
        ],
    }

    out_yaml = AUDIT_DIR / "web_verification_results.yaml"
    out_yaml.write_text(yaml.safe_dump(result, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"WEB VERIFICATION OVERALL: {result['overall_status']}")
    print(json.dumps(result["summary_flags"], ensure_ascii=False, indent=2))
    if not overall_pass:
        for k, v in view_a11y_pc.items():
            if v["low_contrast_violations"]:
                print(f"  Low contrast in {k}:", v["low_contrast_violations"][:5])
            if v["heading_skips"]:
                print(f"  Heading skip in {k}:", v["heading_skips"])
            if not v["tables_all_accessible"]:
                print(f"  Table a11y issue in {k}")
            if not v["svg_all_accessible"]:
                print(f"  SVG a11y issue in {k}")
        for k, v in view_a11y_mobile.items():
            if v["horizontal_overflow_px"] > 0:
                print(f"  Mobile overflow in {k}: {v['horizontal_overflow_px']}px")
        for t in functional_tests:
            if not t["passed"]:
                print("  FAILED functional test:", t)
        sys.exit(1)


if __name__ == "__main__":
    main()
