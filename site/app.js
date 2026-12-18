/* SPDX-License-Identifier: GPL-3.0-only */
/* ==========================================================================
   Ibaraki High School Enrollment Dynamics & Graduate Destination Database
   Pure Vanilla JS Static Explorer (No external CDN dependencies)
   ========================================================================== */
(function () {
  "use strict";

  let DB = null;
  let lastFocusedEl = null;

  const STATE = {
    view: "overview",
    overviewYear: 2026,
    // Schools filter
    schoolQuery: "",
    schoolAdmissionsYear: 2026,
    schoolScheme: "pref_5region",
    schoolRegion: "ALL",
    schoolStatus: "ALL",
    schoolCourse: "ALL",
    schoolReorgOnly: false,
    schoolSort: "code", // 'code' or 'name' (NO ranking sort!)
    // Regions filter
    regionScheme: "pref_5region",
    regionCourse: "full_time",
    regionAdmYear: 2026,
    muniYear: 2025,
    // Dynamics filter
    cohortMuniYear: 2023,
    cohortSetter: "setter_public",
    // Destinations filter
    destMode: "pref_5yr", // 'pref_5yr' | 'setter_4yr' | 'regional_4yr'
    destRegionScheme: "pref_5region",
    destMuniYear: 2025,
    // Provenance filter
    sourceQuery: "",
    sourceCategory: "ALL",
  };

  const REGION_ORDER = {
    pref_5region: ["県北地域", "県央地域", "鹿行地域", "県南地域", "県西地域"],
    board_search_area: ["県北", "水戸", "鹿行", "県南", "県西"],
    edu_office_jurisdiction: ["水戸教育事務所", "県北教育事務所", "鹿行教育事務所", "県南教育事務所", "県西教育事務所"],
  };

  const REGION_SERIES_STYLE = [
    { color: "#1E4E79", dash: "", marker: "circle", label: "実線・丸" },
    { color: "#D55E00", dash: "7,4", marker: "square", label: "破線・四角" },
    { color: "#009E73", dash: "3,3", marker: "triangle", label: "点線・三角" },
    { color: "#0072B2", dash: "10,3,2,3", marker: "diamond", label: "一点鎖線・ひし形" },
    { color: "#CC79A7", dash: "2,4", marker: "cross", label: "短点線・十字" },
  ];

  const DEST_SERIES = [
    { key: "A_university_etc", shareKey: "share_A_pct", label: "A. 大学等進学", pattern: "url(#pat-diag-a)", color: "#1E4E79" },
    { key: "B_vocational_spec", shareKey: "share_B_pct", label: "B. 専修(専門)", pattern: "url(#pat-dots-b)", color: "#0072B2" },
    { key: "C_vocational_gen", shareKey: "share_C_pct", label: "C. 専修(一般)等", pattern: "url(#pat-horiz-c)", color: "#009E73" },
    { key: "D_public_training", shareKey: "share_D_pct", label: "D. 公共職業訓練", pattern: "url(#pat-vert-d)", color: "#56B4E9" },
    { key: "E_employed_total", shareKey: "share_E_pct", label: "E. 就職者等", pattern: "url(#pat-cross-e)", color: "#D55E00" },
    { key: "F_other", shareKey: "share_F_pct", label: "F. 左記以外", pattern: "url(#pat-revdiag-f)", color: "#CC79A7" },
    { key: "G_unknown_deceased", shareKey: "share_G_pct", label: "G. 不詳・死亡", pattern: "url(#pat-grid-g)", color: "#5B6472" },
  ];

  const DROPOUT_REASON_STYLES = [
    { key: "school_life_maladjustment", pattern: "url(#pat-diag-a)", color: "#1E4E79" },
    { key: "career_path_change", pattern: "url(#pat-cross-e)", color: "#D55E00" },
    { key: "academic_difficulty", pattern: "url(#pat-dots-b)", color: "#0072B2" },
    { key: "family_circumstances", pattern: "url(#pat-horiz-c)", color: "#009E73" },
    { key: "illness_injury_death", pattern: "url(#pat-vert-d)", color: "#56B4E9" },
    { key: "economic_reason", pattern: "url(#pat-revdiag-f)", color: "#CC79A7" },
    { key: "problem_behavior_etc", pattern: "url(#pat-grid-g)", color: "#5B6472" },
    { key: "other_reasons", pattern: "#9CA3AF", color: "#9CA3AF" },
  ];

  function esc(v) {
    if (v === null || v === undefined) return "";
    return String(v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtInt(v) {
    if (v === null || v === undefined || v === "") return "—";
    return Number(v).toLocaleString("ja-JP");
  }

  function fmtPct(v, digits = 1) {
    if (v === null || v === undefined || v === "") return "—";
    return `${Number(v).toFixed(digits)}%`;
  }

  function fmtSigned(v) {
    if (v === null || v === undefined) return "—";
    const n = Number(v);
    return (n > 0 ? "+" : "") + n.toLocaleString("ja-JP");
  }

  function announce(msg) {
    const el = document.getElementById("live-status");
    if (el) {
      el.textContent = "";
      window.setTimeout(() => { el.textContent = msg; }, 30);
    }
  }

  function renderMarkerSvg(type, x, y, color) {
    const r = 4.5;
    switch (type) {
      case "square":
        return `<rect x="${x - r}" y="${y - r}" width="${r * 2}" height="${r * 2}" fill="${color}" stroke="#FFFFFF" stroke-width="1.2"/>`;
      case "triangle":
        return `<polygon points="${x},${y - r - 1} ${x - r - 1},${y + r} ${x + r + 1},${y + r}" fill="${color}" stroke="#FFFFFF" stroke-width="1.2"/>`;
      case "diamond":
        return `<polygon points="${x},${y - r - 1} ${x + r + 1},${y} ${x},${y + r + 1} ${x - r - 1},${y}" fill="${color}" stroke="#FFFFFF" stroke-width="1.2"/>`;
      case "cross":
        return `<g stroke="${color}" stroke-width="2.4"><line x1="${x - r}" y1="${y - r}" x2="${x + r}" y2="${y + r}"/><line x1="${x + r}" y1="${y - r}" x2="${x - r}" y2="${y + r}"/></g>`;
      default:
        return `<circle cx="${x}" cy="${y}" r="${r}" fill="${color}" stroke="#FFFFFF" stroke-width="1.2"/>`;
    }
  }

  // -------------------------------------------------------------------------
  // Panel 1: Overview
  // -------------------------------------------------------------------------
  function renderOverview() {
    const ov = DB.overview;
    const panel = document.getElementById("panel-overview");

    const year = STATE.overviewYear;
    const annualAdmissions = DB.admissions.prefecture_trends.filter((r) => r.fiscal_year === year);
    const annualEnrollment = DB.enrollment.prefecture_and_setter_enrollment_r04_r07
      .find((r) => r.fiscal_year === year && r.entity_level === "setter_public");
    const latestEnrollment = ov.headline_kpis.find((k) => k.id === "kpi-r8-ft-enrollment");
    const annualGraduates = DB.destinations.prefecture_combined_5yr_r04_r08
      .find((r) => r.fiscal_year === year);
    const annualDropout = DB.dropout.yearly_trends.find((r) => r.fiscal_year === year);

    // 各資料の基準日と対象範囲は異なるため、年度が同じでも混同しない。
    function annualSource(sourceId) {
      return sourceId ? `<button type="button" class="source-jump-btn mono" data-source-id="${esc(sourceId)}">出典：${esc(sourceId)}</button>` : "";
    }
    const annualAdmissionsRows = annualAdmissions.map((r) => `
      <tr><th scope="row">${esc(r.course_ja)}</th>
      <td class="num">${fmtInt(r.recruitment_capacity)}人</td>
      <td class="num">${fmtInt(r.actual_entrants)}人</td>
      <td class="num">${fmtPct(r.fulfillment_rate_pct, 1)}</td>
      <td>${annualSource(r.source_id)}</td></tr>`).join("");
    const annualEnrollmentText = annualEnrollment
      ? `全日制 ${fmtInt(annualEnrollment.ft_total)}人（専攻科${fmtInt(annualEnrollment.ft_advanced)}人を含む）／定時制 ${fmtInt(annualEnrollment.pt_total)}人`
      : year === 2026 && latestEnrollment
        ? `全日制本科 ${fmtInt(latestEnrollment.value)}人（専攻科・定時制・通信制を除く）`
        : "この年度のデータは収録していません";
    const annualEnrollmentSource = annualEnrollment ? annualEnrollment.source_id : year === 2026 && latestEnrollment ? latestEnrollment.source_id : null;

    const kpiHtml = ov.headline_kpis.map((k) => {
      const valStr = typeof k.value === "number" ? `${fmtInt(k.value)} ${esc(k.unit)}` : esc(k.value);
      return `
        <article class="kpi-card">
          <div>
            <h3 class="kpi-label">${esc(k.label)}</h3>
            <p class="kpi-value">${valStr}</p>
            ${k.sub_metric ? `<p class="kpi-sub">${esc(k.sub_metric)}</p>` : ""}
          </div>
          <div class="kpi-meta">
            <div>対象：${esc(k.scope)}</div>
            <div>基準日：${esc(k.reference_date)} ／ 出典：<button type="button" class="source-jump-btn mono" data-source-id="${esc(k.source_id)}" title="情報源台帳で ${esc(k.source_id)} を確認する">${esc(k.source_id)}</button></div>
          </div>
        </article>
      `;
    }).join("");

    const covRows = ov.coverage_layers.map((l) => `
      <tr>
        <th scope="row" class="mono">${esc(l.layer_id)}</th>
        <td>${esc(l.name)}</td>
        <td>${esc(l.granularity)}</td>
        <td class="mono">${esc((l.years_covered || []).join(", "))}</td>
        <td><span class="badge ${l.coverage_status.includes("complete") ? "badge-active" : "badge-warn"}">${esc(l.coverage_status)}</span></td>
        <td>${esc(l.missing_or_caveat)}</td>
      </tr>
    `).join("");

    const candHtml = (ov.v02_confirmation_candidates || []).map((c) => `
      <div class="rule-item">
        <strong>${esc(c.id)}：${esc(c.topic)}（確認日：${esc(c.verified_at)}）</strong>
        <p style="margin:4px 0;"><b>一次資料確認結果：</b>${esc(c.finding)}</p>
        <p style="margin:4px 0;"><b>対応：</b>${esc(c.action)}</p>
      </div>
    `).join("");

    panel.innerHTML = `
      <div class="section-header">
        <h2>概要・収録範囲・利用上の注意</h2>
        <p class="section-lead">
          茨城県立高等学校（92現役校＋県立中等教育学校3校＋令和4〜8年度間の廃止7コード＝計102コード）を軸に、
          入学・在学動態・卒業後進路を一次資料から構造化した公共研究データ基盤です。
        </p>
      </div>

      <div class="card">
        <h3>データの確認について</h3>
        <p>このデータベースには、PDF資料からOCR（文字認識）などを用いて抽出・整理したデータが含まれています。内容を確認していますが、誤りを完全に防げているとは限りません。お気づきの点がありましたら、<a href="https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=DQSIkWdsW0yxEjajBLZtrQAAAAAAAAAAAAFhEIRoF2pUME1BWVpWQUVQWE5NMzJYWlg1WE9NQVg2MC4u">お問い合わせ・情報交換フォーム</a>からお知らせください。</p>
      </div>

      <div class="card">
        <h3>年度を選んで見る</h3>
        <p>各統計は対象範囲・基準日が異なります。卒業後の進路は選択した年の3月卒業者、中途退学は選択した年度の集計です。未収録の数値は表示しません。</p>
        <div class="controls-bar">
          <div class="control-group">
            <label for="overview-year">対象年度</label>
            <select id="overview-year">
              ${[2026, 2025, 2024, 2023, 2022].map((y) => `<option value="${y}" ${year === y ? "selected" : ""}>令和${y - 2018}年度（${y}）</option>`).join("")}
            </select>
          </div>
        </div>
        <h4>県立高校 入学者選抜（${year}年度）</h4>
        <p>附属中学校からの進学者を含みます。全日制と定時制は別々に表示します。</p>
        <div class="table-wrap" tabindex="0" role="region" aria-label="年度別県立高校入学者選抜">
          <table><thead><tr><th scope="col">課程</th><th scope="col">募集定員</th><th scope="col">実入学者</th><th scope="col">充足率</th><th scope="col">出典</th></tr></thead>
          <tbody>${annualAdmissionsRows || '<tr><td colspan="5">この年度のデータは収録していません。</td></tr>'}</tbody></table>
        </div>
        <h4>公立高校 在籍者数（${year}年5月1日）</h4>
        <p>${annualEnrollmentText}。<br><small>令和4〜7年度は学校基本調査、令和8年度は県教委の学校一覧を使用。対象範囲が異なるため単純比較には注意してください。</small><br>${annualSource(annualEnrollmentSource)}</p>
        <h4>卒業後の進路（${year}年3月卒業）</h4>
        ${annualGraduates ? `<p>県計・公私合算（国立を除く、全日制・定時制）：卒業者 ${fmtInt(annualGraduates.graduates_total)}人／大学等進学率 ${fmtPct(annualGraduates.official_univ_advancement_rate_pct, 1)}／就職者の割合 ${fmtPct(annualGraduates.official_employment_ratio_pct, 1)}<br>${annualSource(annualGraduates.source_id)}</p>` : '<p>この年度のデータは収録していません。</p>'}
        <h4>中途退学（${year}年度）</h4>
        ${annualDropout ? `<p>県内の国公私立高校等（通信制・中等教育学校後期課程を含む）：${fmtInt(annualDropout.dropouts_total)}人／中退率 ${fmtPct(annualDropout.official_dropout_rate_pct, 1)}<br><small>4月1日の在籍者 ${fmtInt(annualDropout.enrolled_apr1_total)}人を分母とする集計です。</small><br>${annualSource(annualDropout.source_id)}</p>` : '<p>この年度の中退統計は収録していません。</p>'}
      </div>

      <h3>最新・注目指標（各指標で対象年度が異なります）</h3>
      <div class="kpi-grid" aria-label="主要統計指標">
        ${kpiHtml}
      </div>

      <div class="card">
        <h3>分析・閲覧時の重要原則（混同禁止・非序列ルール）</h3>
        <div class="rules-grid">
          <div class="rule-item">
            <strong>1. 学年次間の純減 ≠ 中途退学者数</strong>
            疑似コホート（5月1日基準）は個人追跡ではありません。転入・転出・原級留置・休学・復学・学校再編等の未観測要因を含みます。
          </div>
          <div class="rule-item">
            <strong>2. 募集定員・志願者・合格者・実入学者の分離</strong>
            合格者数と実進学者（実入学者）数、附属中進学者を含む総定員と外部募集定員を区別し、分母の異なる割合比較を行いません。
          </div>
          <div class="rule-item">
            <strong>3. 市町村別学校基本調査 ＝ 公私合算</strong>
            学校基本調査の44市町村別集計（第28〜30表・第50〜51表）は公立・私立合算（国立除く）です。私立高校を含む12市町には警告バッジを付しています。
          </div>
          <div class="rule-item">
            <strong>4. 進路の排他分類（A〜G）と非加算再掲（R1・R2）</strong>
            A〜Gは合算100%の排他分類です。R1（進学かつ就職）とR2（1年以上フルタイム有期雇用）は再掲であり、A〜Gに重複加算してはなりません。
          </div>
          <div class="rule-item">
            <strong>5. 基準日・対象範囲の異なる資料の非混同</strong>
            4月入学実績（県教委）、5月1日在籍者（学校基本調査）、4月1日分母・通信制含む全高校中退（e-Stat）はそれぞれ別層で管理しています。
          </div>
          <div class="rule-item">
            <strong>6. 非序列・非偏見の原則</strong>
            学校間の偏差値的ランキングや序列指標は生成しません。集計値から個人の特性や単一の因果関係を断定しないよう設計しています。
          </div>
        </div>
      </div>

      <div class="card">
        <h3>データ層別 収録状況・欠測マトリクス（L1〜L6）</h3>
        <div class="table-wrap" tabindex="0" role="region" aria-label="収録状況・欠測マトリクス表">
          <table>
            <caption>令和4〜8年度（中退は令和3〜7年度）の各データ層の収録状況と制約</caption>
            <thead>
              <tr>
                <th scope="col">層ID</th>
                <th scope="col">データ層名</th>
                <th scope="col">集計粒度</th>
                <th scope="col">収録年度</th>
                <th scope="col">収録状態</th>
                <th scope="col">欠測・制約・注意点</th>
              </tr>
            </thead>
            <tbody>${covRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3>v0.2 確認候補2点の一次資料精査結果</h3>
        <div class="two-col" style="margin-bottom:0;">
          ${candHtml}
        </div>
      </div>
    `;

    panel.querySelector("#overview-year").addEventListener("change", (event) => {
      STATE.overviewYear = Number(event.target.value);
      renderOverview();
      panel.querySelector("#overview-year").focus();
      announce(`令和${STATE.overviewYear - 2018}年度の概要を表示しています`);
    });

    panel.querySelectorAll(".source-jump-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        STATE.sourceCategory = "ALL";
        STATE.sourceQuery = btn.dataset.sourceId;
        activateView("provenance");
        const si = document.getElementById("source-search-input");
        if (si) si.focus();
        announce(`情報源台帳で ${btn.dataset.sourceId} を表示しています`);
      });
    });
  }

  // -------------------------------------------------------------------------
  // Panel 2: Schools Explorer (102 MEXT codes, non-ranking)
  // -------------------------------------------------------------------------
  function renderSchools() {
    const panel = document.getElementById("panel-schools");
    const schools = DB.schools.schools;
    const regionsForScheme = REGION_ORDER[STATE.schoolScheme] || [];

    const filtered = schools.filter((s) => {
      if (STATE.schoolQuery) {
        const q = STATE.schoolQuery.trim().toLowerCase();
        const hay = `${s.official_name} ${s.short_name_canonical} ${s.school_code} ${s.municipality_name}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (STATE.schoolRegion !== "ALL" && s.regions[STATE.schoolScheme] !== STATE.schoolRegion) return false;
      if (STATE.schoolStatus !== "ALL") {
        if (STATE.schoolStatus === "active_d1" && !(s.status_fy2026 !== "closed" && s.school_type_code === "D1")) return false;
        if (STATE.schoolStatus === "active_d2" && !(s.status_fy2026 !== "closed" && s.school_type_code === "D2")) return false;
        if (STATE.schoolStatus === "abolished" && s.status_fy2026 !== "closed") return false;
      }
      if (STATE.schoolCourse !== "ALL") {
        if (!(s.courses_fy2026 || []).includes(STATE.schoolCourse)) return false;
      }
      if (STATE.schoolReorgOnly && !s.reorganization_history) return false;
      return true;
    }).slice().sort((a, b) => {
      if (STATE.schoolSort === "name") return a.short_name_canonical.localeCompare(b.short_name_canonical, "ja");
      return a.school_code.localeCompare(b.school_code);
    });

    const rowsHtml = filtered.map((s) => {
      const r8ft = s.r8_enrollment_may1 && s.r8_enrollment_may1.full_time ? s.r8_enrollment_may1.full_time.students : null;
      const r8pt = s.r8_enrollment_may1 && s.r8_enrollment_may1.part_time ? s.r8_enrollment_may1.part_time.students : null;
      const r8d2 = s.r8_enrollment_may1 && s.r8_enrollment_may1.secondary_education ? s.r8_enrollment_may1.secondary_education.upper_students : null;
      const selectedAdmissions = (s.admissions_r04_r08_by_year_course || []).find((x) => x.fiscal_year === STATE.schoolAdmissionsYear && x.course === "full_time");
      const statusBadge = s.status_fy2026 === "closed"
        ? `<span class="badge badge-abolished">過去の学校コード</span>`
        : s.school_type_code === "D2"
          ? `<span class="badge badge-d2">県立中等教育学校</span>`
          : `<span class="badge badge-active">県立高校</span>`;
      const reorgBadge = s.reorganization_history ? `<span class="badge badge-warn">再編・連携履歴</span>` : "";

      return `
        <tr>
          <td class="mono">${esc(s.school_code)}</td>
          <th scope="row">
            <strong>${esc(s.official_name)}</strong>
            <div>${statusBadge}${reorgBadge}</div>
          </th>
          <td>${esc(s.municipality_name)}<br><small style="color:var(--text-muted);">${esc(s.regions[STATE.schoolScheme])}</small></td>
          <td>${esc((s.courses_fy2026 || []).map((c) => c === "full_time" ? "全日制" : c === "part_time" ? "定時制" : c === "correspondence" ? "通信制" : c === "secondary_education" ? "中等教育学校" : c === "advanced_course" ? "専攻科" : c).join("・") || "—")}</td>
          <td class="num">${r8ft !== null ? fmtInt(r8ft) : (r8d2 !== null ? `${fmtInt(r8d2)} (後期)` : "—")}</td>
          <td class="num">${r8pt !== null ? fmtInt(r8pt) : "—"}</td>
          <td class="num">${selectedAdmissions ? `${fmtInt(selectedAdmissions.actual_entrants)} / ${fmtInt(selectedAdmissions.recruitment_capacity)}` : "—"}</td>
          <td class="num">${selectedAdmissions ? fmtPct(selectedAdmissions.fulfillment_rate_pct, 1) : "—"}</td>
          <td>
            <button type="button" class="btn-secondary btn-sm open-school-btn" data-school-code="${esc(s.school_code)}">
              詳細を見る
            </button>
          </td>
        </tr>
      `;
    }).join("");

    panel.innerHTML = `
      <div class="section-header">
        <h2>県立高校別探索（文科省学校コード 102件）</h2>
        <p class="section-lead">
          令和4〜8年度に存在した茨城県立高校（D1）および県立中等教育学校（D2）の全102コード（市町村立0校確認済み）を検索・確認できます。
          過去の学校コードには統合・改編・移行などの履歴を含みます。詳しくは学校詳細をご覧ください。<br>
          入学者選抜は選択年度の値です。課程と在籍者数、学校コードの状態は令和8年度時点で、過年度の学校別在籍者数は未収録です。
          表の見出しを押すと並べ替えられます。数値の順序は学校の評価や序列を示すものではありません。
        </p>
      </div>

      <div class="controls-bar" role="search" aria-label="県立高校の絞り込み">
        <div class="control-group grow">
          <label for="school-search-input">学校名・学校コード・市町村名で検索</label>
          <input id="school-search-input" type="search" value="${esc(STATE.schoolQuery)}" placeholder="例：水戸第一、つくば、D108…">
        </div>
        <div class="control-group">
          <label for="school-scheme-select">地域区分系統</label>
          <select id="school-scheme-select">
            <option value="pref_5region" ${STATE.schoolScheme === "pref_5region" ? "selected" : ""}>茨城県5地域区分</option>
            <option value="board_search_area" ${STATE.schoolScheme === "board_search_area" ? "selected" : ""}>県教委学校検索5地域</option>
            <option value="edu_office_jurisdiction" ${STATE.schoolScheme === "edu_office_jurisdiction" ? "selected" : ""}>教育事務所5管内</option>
          </select>
        </div>
        <div class="control-group">
          <label for="school-region-select">地域</label>
          <select id="school-region-select">
            <option value="ALL">すべて</option>
            ${regionsForScheme.map((r) => `<option value="${esc(r)}" ${STATE.schoolRegion === r ? "selected" : ""}>${esc(r)}</option>`).join("")}
          </select>
        </div>
        <div class="control-group">
          <label for="school-admissions-year">入学者選抜の年度</label>
          <select id="school-admissions-year">
            ${[2026, 2025, 2024, 2023, 2022].map((y) => `<option value="${y}" ${STATE.schoolAdmissionsYear === y ? "selected" : ""}>令和${y - 2018}年度（${y}）</option>`).join("")}
          </select>
        </div>
        <div class="control-group">
          <label for="school-status-select">学校種別・コード（令和8年度時点）</label>
          <select id="school-status-select">
            <option value="ALL" ${STATE.schoolStatus === "ALL" ? "selected" : ""}>全102コード</option>
            <option value="active_d1" ${STATE.schoolStatus === "active_d1" ? "selected" : ""}>県立高校（令和8年度時点・92校）</option>
            <option value="active_d2" ${STATE.schoolStatus === "active_d2" ? "selected" : ""}>県立中等教育学校（令和8年度時点・3校）</option>
            <option value="abolished" ${STATE.schoolStatus === "abolished" ? "selected" : ""}>過去の学校コード（7件）</option>
          </select>
        </div>
        <div class="control-group">
          <label for="school-course-select">設置課程（R8学校一覧）</label>
          <select id="school-course-select">
            <option value="ALL" ${STATE.schoolCourse === "ALL" ? "selected" : ""}>すべて</option>
            <option value="full_time" ${STATE.schoolCourse === "full_time" ? "selected" : ""}>全日制</option>
            <option value="part_time" ${STATE.schoolCourse === "part_time" ? "selected" : ""}>定時制</option>
            <option value="correspondence" ${STATE.schoolCourse === "correspondence" ? "selected" : ""}>通信制</option>
          </select>
        </div>
        <div class="control-group">
          <label for="school-sort-select">初期表示順</label>
          <select id="school-sort-select">
            <option value="code" ${STATE.schoolSort === "code" ? "selected" : ""}>文科省学校コード順</option>
            <option value="name" ${STATE.schoolSort === "name" ? "selected" : ""}>学校名（五十音順）</option>
          </select>
        </div>
        <label class="checkbox-label" for="school-reorg-checkbox">
          <input id="school-reorg-checkbox" type="checkbox" aria-label="再編・連携履歴ありのみ（${DB.overview.counts.schools_with_reorganization_history}校）" ${STATE.schoolReorgOnly ? "checked" : ""}>
          再編・連携履歴ありのみ（${DB.overview.counts.schools_with_reorganization_history}校）
        </label>
      </div>

      <p style="margin:0 0 10px; font-weight:700;" id="school-count-summary">該当：${filtered.length} / ${schools.length} コード</p>

      <div class="table-wrap" tabindex="0" role="region" aria-label="県立高校一覧表">
        <table>
          <caption>県立高校・中等教育学校一覧（令和8年5月1日在籍・令和${STATE.schoolAdmissionsYear - 2018}年度全日制入学者選抜）</caption>
          <thead>
            <tr>
              <th scope="col">文科省コード</th>
              <th scope="col">学校名・状態</th>
              <th scope="col">所在地・地域</th>
              <th scope="col">課程（R8）</th>
              <th scope="col" class="num">R8全日制在籍</th>
              <th scope="col" class="num">R8定時制在籍</th>
              <th scope="col" class="num">令和${STATE.schoolAdmissionsYear - 2018}年度 全日制実入学/定員</th>
              <th scope="col" class="num">令和${STATE.schoolAdmissionsYear - 2018}年度 充足率</th>
              <th scope="col">詳細</th>
            </tr>
          </thead>
          <tbody>
            ${rowsHtml || `<tr><td colspan="9">条件に一致する学校がありません。絞り込み条件を変更してください。</td></tr>`}
          </tbody>
        </table>
      </div>
    `;

    // Bind events
    const qInput = document.getElementById("school-search-input");
    qInput.addEventListener("input", (e) => {
      STATE.schoolQuery = e.target.value;
      const pos = e.target.selectionStart;
      renderSchools();
      const ni = document.getElementById("school-search-input");
      ni.focus();
      ni.setSelectionRange(pos, pos);
    });
    document.getElementById("school-scheme-select").addEventListener("change", (e) => {
      STATE.schoolScheme = e.target.value;
      STATE.schoolRegion = "ALL";
      renderSchools();
      announce("地域区分系統を切り替えました");
    });
    document.getElementById("school-region-select").addEventListener("change", (e) => {
      STATE.schoolRegion = e.target.value;
      renderSchools();
    });
    document.getElementById("school-admissions-year").addEventListener("change", (e) => {
      STATE.schoolAdmissionsYear = Number(e.target.value);
      renderSchools();
      document.getElementById("school-admissions-year").focus();
      announce(`令和${STATE.schoolAdmissionsYear - 2018}年度の入学者選抜を表示しています`);
    });
    document.getElementById("school-status-select").addEventListener("change", (e) => {
      STATE.schoolStatus = e.target.value;
      renderSchools();
    });
    document.getElementById("school-course-select").addEventListener("change", (e) => {
      STATE.schoolCourse = e.target.value;
      renderSchools();
    });
    document.getElementById("school-sort-select").addEventListener("change", (e) => {
      STATE.schoolSort = e.target.value;
      renderSchools();
    });
    document.getElementById("school-reorg-checkbox").addEventListener("change", (e) => {
      STATE.schoolReorgOnly = e.target.checked;
      renderSchools();
    });
    panel.querySelectorAll(".open-school-btn").forEach((btn) => {
      btn.addEventListener("click", () => openSchoolModal(btn.dataset.schoolCode, btn));
    });
  }

  function buildSchoolTrendSvg(school) {
    const ft = (school.admissions_r04_r08_by_year_course || []).filter((x) => x.course === "full_time");
    if (!ft.length) return "";
    const years = [2022, 2023, 2024, 2025, 2026];
    const byY = Object.fromEntries(ft.map((x) => [x.fiscal_year, x]));
    const maxVal = Math.max(40, ...ft.map((x) => Math.max(x.recruitment_capacity || 0, x.actual_entrants || 0)));
    const W = 640, H = 220, padL = 54, padR = 24, padT = 24, padB = 38;
    const cw = W - padL - padR, ch = H - padT - padB;
    const step = cw / years.length;

    let bars = "";
    years.forEach((y, i) => {
      const rec = byY[y];
      const cx = padL + i * step + step / 2;
      bars += `<text x="${cx}" y="${H - 12}" text-anchor="middle" font-size="12" fill="#1A222D">R${y - 2018} (${y})</text>`;
      if (!rec) {
        bars += `<text x="${cx}" y="${padT + ch / 2}" text-anchor="middle" font-size="11" fill="#6B7280">募集なし</text>`;
        return;
      }
      const capH = (rec.recruitment_capacity / maxVal) * ch;
      const entH = (rec.actual_entrants / maxVal) * ch;
      const bw = 24;
      bars += `
        <g class="year-group" data-year="${y}">
          <rect x="${cx - bw - 2}" y="${padT + ch - capH}" width="${bw}" height="${capH}" fill="url(#pat-diag-a)" stroke="#1E4E79" stroke-width="1"/>
          <text x="${cx - bw / 2 - 2}" y="${padT + ch - capH - 4}" text-anchor="middle" font-size="11" fill="#1E4E79">${rec.recruitment_capacity}</text>
          <rect x="${cx + 2}" y="${padT + ch - entH}" width="${bw}" height="${entH}" fill="url(#pat-cross-e)" stroke="#D55E00" stroke-width="1"/>
          <text x="${cx + bw / 2 + 2}" y="${padT + ch - entH - 4}" text-anchor="middle" font-size="11" fill="#9A3412">${rec.actual_entrants}</text>
        </g>
      `;
    });

    return `
      <div class="chart-container">
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(school.official_name)} 全日制 募集定員と実入学者の5か年推移">
          <title>${esc(school.official_name)} 全日制 募集定員と実入学者の5か年推移</title>
          <desc>令和4年度から令和8年度までの募集定員（左・青斜線）と実入学者数（右・橙格子）の比較棒グラフ</desc>
          <line x1="${padL}" y1="${padT + ch}" x2="${W - padR}" y2="${padT + ch}" stroke="#434E5E" stroke-width="1.2"/>
          <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + ch}" stroke="#434E5E" stroke-width="1.2"/>
          <text x="${padL - 8}" y="${padT + 8}" text-anchor="end" font-size="11" fill="#434E5E">${maxVal}</text>
          <text x="${padL - 8}" y="${padT + ch}" text-anchor="end" font-size="11" fill="#434E5E">0</text>
          ${bars}
        </svg>
        <div class="chart-legend" aria-label="凡例">
          <span class="legend-item"><svg width="22" height="14" aria-hidden="true"><rect width="22" height="14" fill="url(#pat-diag-a)" stroke="#1A222D"/></svg>募集定員（青斜線）</span>
          <span class="legend-item"><svg width="22" height="14" aria-hidden="true"><rect width="22" height="14" fill="url(#pat-cross-e)" stroke="#1A222D"/></svg>実入学者数（橙格子）</span>
        </div>
      </div>
    `;
  }

  function openSchoolModal(schoolCode, triggerEl) {
    const s = DB.schools.schools.find((x) => x.school_code === schoolCode);
    if (!s) return;
    lastFocusedEl = triggerEl || document.activeElement;

    document.getElementById("modal-school-code").textContent = `${s.school_code} ｜ ${s.school_type_ja}`;
    document.getElementById("modal-school-title").textContent = s.official_name;

    const reorgHtml = s.reorganization_history ? `
      <div class="alert-box alert-warn">
        <h4>再編・統廃合・連携履歴（一次資料確認済み）</h4>
        <pre style="white-space:pre-wrap; margin:0; font-family:inherit; font-size:0.86rem;">${esc(typeof s.reorganization_history === "string" ? s.reorganization_history : JSON.stringify(s.reorganization_history, null, 2))}</pre>
      </div>
    ` : "";

    let enrHtml = `<p style="color:var(--text-muted);">令和8年5月1日学校一覧の在籍レコードはありません（廃止校等）。</p>`;
    if (s.r8_enrollment_may1) {
      const blocks = [];
      for (const [ck, label] of [["full_time", "全日制"], ["part_time", "定時制"], ["correspondence", "通信制"], ["advanced_course", "専攻科"]]) {
        const b = s.r8_enrollment_may1[ck];
        if (!b) continue;
        const deptRows = (b.departments || []).map((d) => `
          <tr>
            <td>${esc(d.department_raw || "（課程計）")}</td>
            <td>${esc(d.department_unified_ja || "—")}</td>
            <td class="num">${fmtInt(d.classes)}</td>
            <td class="num">${fmtInt(d.students)}</td>
          </tr>
        `).join("");
        blocks.push(`
          <h4>${label}（2026年5月1日：生徒 ${fmtInt(b.students)}人・${fmtInt(b.classes)}学級・教員 ${fmtInt(b.teachers)}人・職員 ${fmtInt(b.staff)}人）</h4>
          <div class="table-wrap" tabindex="0" role="region" aria-label="${label}学科別在籍表">
            <table>
              <thead><tr><th scope="col">元表記学科</th><th scope="col">統一学科分類</th><th scope="col" class="num">学級数</th><th scope="col" class="num">生徒数</th></tr></thead>
              <tbody>${deptRows}</tbody>
            </table>
          </div>
        `);
      }
      if (s.r8_enrollment_may1.secondary_education) {
        const d2 = s.r8_enrollment_may1.secondary_education;
        blocks.push(`
          <h4>中等教育学校（2026年5月1日）</h4>
          <p>前期課程：${fmtInt(d2.lower_students)}人（${fmtInt(d2.lower_classes)}学級）／ 後期課程：${fmtInt(d2.upper_students)}人（${fmtInt(d2.upper_classes)}学級）／ 教員：${fmtInt(d2.teachers)}人・職員：${fmtInt(d2.staff)}人</p>
        `);
      }
      enrHtml = blocks.join("");
    }

    const admRows = [];
    (s.admissions_r04_r08_by_year_course || []).forEach((yc) => {
      (yc.departments || []).forEach((d) => {
        admRows.push(`
          <tr>
            <td class="mono">${esc(d.japanese_era_year)} (${d.fiscal_year})</td>
            <td>${d.course === "full_time" ? "全日制" : "定時制"}</td>
            <td>${esc(d.department_raw)} <small style="color:var(--text-muted);">(${esc(d.department_unified_ja)})</small></td>
            <td class="num">${fmtInt(d.recruitment_capacity)}</td>
            <td class="num">${fmtInt(d.general_applicants)}</td>
            <td class="num">${fmtInt(d.passers_total)}</td>
            <td class="num">${fmtInt(d.actual_entrants)}</td>
            <td class="num">${fmtPct(d.fulfillment_rate_pct, 1)}</td>
            <td class="mono">${esc(d.source_id)}</td>
          </tr>
        `);
      });
    });

    document.getElementById("modal-school-body").innerHTML = `
      <div class="kv-grid">
        <div class="kv-item"><span>所在地</span><strong>${esc(s.municipality_name)}</strong> (${esc(s.address || "—")})</div>
        <div class="kv-item"><span>茨城県5地域／検索5地域</span><strong>${esc(s.regions.pref_5region)} ／ ${esc(s.regions.board_search_area)}</strong></div>
        <div class="kv-item"><span>教育事務所管内</span><strong>${esc(s.regions.edu_office_jurisdiction)}</strong></div>
        <div class="kv-item"><span>文科省コード確認年度</span><strong class="mono">${esc((s.mext_code_presence_years || []).join(", "))}</strong></div>
        <div class="kv-item"><span>属性設定日／廃止日</span><strong class="mono">${esc(s.mext_attr_set_date || "—")} ／ ${esc(s.mext_attr_abolish_date || "存続")}</strong></div>
        <div class="kv-item"><span>参照出典ID</span><strong class="mono">${esc((s.source_ids || []).join(", "))}</strong></div>
      </div>
      ${reorgHtml}
      <h3>令和8年5月1日 在籍状況（出典：SRC-IBK-EDU-LIST-R08）</h3>
      ${enrHtml}
      <h3 style="margin-top:18px;">令和4〜8年度 入学者選抜推移（県教委入試報告書）</h3>
      ${buildSchoolTrendSvg(s)}
      ${admRows.length ? `
        <div class="table-wrap" tabindex="0" role="region" aria-label="学校別入学者選抜5か年詳細表">
          <table>
            <caption>学科別・年度別 入学者選抜観測値（募集定員・志願者・合格者・実入学者を分離表示）</caption>
            <thead>
              <tr>
                <th scope="col">年度</th><th scope="col">課程</th><th scope="col">学科</th>
                <th scope="col" class="num">定員</th><th scope="col" class="num">一般志願</th>
                <th scope="col" class="num">合格者計</th><th scope="col" class="num">実入学者</th>
                <th scope="col" class="num">充足率</th><th scope="col">出典ID</th>
              </tr>
            </thead>
            <tbody>${admRows.join("")}</tbody>
          </table>
        </div>
      ` : `<p style="color:var(--text-muted);">令和4〜8年度の県立高校入学者選抜（高校D1対象）の募集レコードはありません（中等教育学校または募集停止・廃止校）。</p>`}
    `;

    const backdrop = document.getElementById("school-modal-backdrop");
    backdrop.classList.remove("hidden");
    document.getElementById("modal-close-btn").focus();
    announce(`${s.official_name}の詳細ダイアログを開きました`);
  }

  function closeSchoolModal() {
    const backdrop = document.getElementById("school-modal-backdrop");
    if (!backdrop.classList.contains("hidden")) {
      backdrop.classList.add("hidden");
      if (lastFocusedEl && typeof lastFocusedEl.focus === "function") {
        lastFocusedEl.focus();
      }
      announce("学校詳細ダイアログを閉じました");
    }
  }

  // -------------------------------------------------------------------------
  // Panel 3: Regions & Municipalities (3 official schemes + boundary diff)
  // -------------------------------------------------------------------------
  function buildRegionalLineChartSvg(scheme, course) {
    const years = [2022, 2023, 2024, 2025, 2026];
    const order = REGION_ORDER[scheme];
    const rows = DB.admissions.regional_trends.filter((r) => r.region_scheme === scheme && r.course === course);
    const maxVal = Math.max(100, ...rows.map((r) => r.actual_entrants || 0));
    const yMax = Math.ceil(maxVal / 500) * 500 || Math.ceil(maxVal / 50) * 50;

    const W = 760, H = 290, padL = 62, padR = 30, padT = 20, padB = 42;
    const padRightLabel = 152;
    const cw = W - padL - padRightLabel, ch = H - padT - padB;
    const xOf = (i) => padL + (i / (years.length - 1)) * cw;
    const yOf = (v) => padT + ch - (v / yMax) * ch;

    let grid = "";
    for (let k = 0; k <= 4; k++) {
      const val = Math.round((yMax * k) / 4);
      const y = yOf(val);
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padRightLabel}" y2="${y}" stroke="#E5E7EB" stroke-width="1"/>`;
      grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#434E5E">${fmtInt(val)}</text>`;
    }
    years.forEach((yr, i) => {
      grid += `<text x="${xOf(i)}" y="${H - 14}" text-anchor="middle" font-size="12" fill="#1A222D">R${yr - 2018} (${yr})</text>`;
    });

    let paths = "";
    let legend = "";
    const endLabels = [];
    order.forEach((rname, idx) => {
      const st = REGION_SERIES_STYLE[idx % REGION_SERIES_STYLE.length];
      const pts = years.map((yr, i) => {
        const rec = rows.find((r) => r.region_name === rname && r.fiscal_year === yr);
        const v = rec ? rec.actual_entrants : 0;
        return { x: xOf(i), y: yOf(v), v, yr };
      });
      const d = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
      paths += `<g class="region-series" data-region="${esc(rname)}">`;
      paths += `<path d="${d}" fill="none" stroke="${st.color}" stroke-width="2.6" ${st.dash ? `stroke-dasharray="${st.dash}"` : ""}/>`;
      pts.forEach((p, i) => {
        paths += renderMarkerSvg(st.marker, p.x, p.y, st.color);
        if (i === pts.length - 1) {
          endLabels.push({ x: p.x, rawY: p.y, y: p.y, text: `${rname} ${fmtInt(p.v)}`, color: st.color });
        }
      });
      paths += `</g>`;

      legend += `
        <span class="legend-item">
          <svg width="34" height="14" aria-hidden="true">
            <line x1="2" y1="7" x2="32" y2="7" stroke="${st.color}" stroke-width="2.5" ${st.dash ? `stroke-dasharray="${st.dash}"` : ""}/>
            ${renderMarkerSvg(st.marker, 17, 7, st.color)}
          </svg>
          <strong>${esc(rname)}</strong>（${st.label}）
        </span>
      `;
    });

    // Collision-avoidance layout for right-side end labels
    endLabels.sort((a, b) => a.rawY - b.rawY);
    const minGap = 15;
    for (let i = 1; i < endLabels.length; i++) {
      if (endLabels[i].y - endLabels[i - 1].y < minGap) {
        endLabels[i].y = endLabels[i - 1].y + minGap;
      }
    }
    const maxBottom = padT + ch + 4;
    for (let i = endLabels.length - 1; i >= 0; i--) {
      if (endLabels[i].y > maxBottom) endLabels[i].y = maxBottom;
      if (i > 0 && endLabels[i].y - endLabels[i - 1].y < minGap) {
        endLabels[i - 1].y = endLabels[i].y - minGap;
      }
    }
    let labelSvg = `<g class="end-labels">`;
    endLabels.forEach((lb) => {
      labelSvg += `<line x1="${(lb.x + 5).toFixed(1)}" y1="${lb.rawY.toFixed(1)}" x2="${(lb.x + 12).toFixed(1)}" y2="${lb.y.toFixed(1)}" stroke="${lb.color}" stroke-width="1" stroke-opacity="0.7"/>`;
      labelSvg += `<text x="${(lb.x + 15).toFixed(1)}" y="${(lb.y + 4).toFixed(1)}" text-anchor="start" font-size="11" font-weight="700" fill="${lb.color}">${esc(lb.text)}</text>`;
    });
    labelSvg += `</g>`;

    const courseJa = course === "full_time" ? "全日制" : "定時制";
    return `
      <div class="chart-container">
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="地域別 県立高校${courseJa}実入学者数の5か年推移">
          <title>地域別 県立高校${courseJa}実入学者数の5か年推移（${esc(scheme)}）</title>
          <desc>令和4年度から令和8年度までの5地域別実入学者推移。色・線種・マーカー形状の二重符号化を使用。</desc>
          ${grid}
          <line x1="${padL}" y1="${padT + ch}" x2="${W - padRightLabel}" y2="${padT + ch}" stroke="#434E5E" stroke-width="1.2"/>
          ${paths}
          ${labelSvg}
        </svg>
        <div class="chart-legend" aria-label="地域系列の凡例（色＋線種＋マーカー形状）">${legend}</div>
      </div>
    `;
  }

  function renderRegions() {
    const panel = document.getElementById("panel-regions");
    const scheme = STATE.regionScheme;
    const course = STATE.regionCourse;
    const admY = STATE.regionAdmYear;
    const muniY = STATE.muniYear;

    const regRows = DB.admissions.regional_trends.filter(
      (r) => r.region_scheme === scheme && r.course === course && r.fiscal_year === admY
    );
    const bdiff = DB.admissions.regional_boundary_diff_hitachiomiya_daigo.find(
      (b) => b.fiscal_year === admY && b.course === course
    );

    const regTableRows = regRows.map((r) => `
      <tr>
        <th scope="row">${esc(r.region_name)}</th>
        <td class="num">${fmtInt(r.recruiting_schools)}</td>
        <td class="num">${fmtInt(r.recruitment_capacity)}</td>
        <td class="num">${fmtInt(r.general_applicants)}</td>
        <td class="num">${fmtInt(r.passers_total)}</td>
        <td class="num">${fmtInt(r.actual_entrants)}</td>
        <td class="num">${fmtPct(r.entrants_share_pct, 1)}</td>
        <td class="num">${fmtPct(r.fulfillment_rate_pct, 1)}</td>
      </tr>
    `).join("");

    const muniRows = DB.enrollment.municipal_enrollment_r04_r07
      .filter((r) => r.fiscal_year === muniY)
      .map((r) => {
        const privBadge = r.private_hs_presence_detected
          ? `<span class="badge badge-warn">私立分を含む可能性（定員差 ${fmtInt(r.implied_private_capacity_diff)}人）</span>`
          : `<span class="badge badge-active">定員差なし</span>`;
        const reorgBadge = r.reorganization_warning_flag
          ? `<span class="badge badge-danger">再編注意</span>`
          : "";
        return `
          <tr>
            <td class="mono">${esc(r.jis_code)}</td>
            <th scope="row">${esc(r.municipality_name)} ${reorgBadge}</th>
            <td>${esc(r[scheme])}</td>
            <td>${privBadge}</td>
            <td class="num">${fmtInt(r.board_public_capacity_ft_pt)}</td>
            <td class="num">${fmtInt(r.table28_combined_capacity_ft_pt)}</td>
            <td class="num">${fmtInt(r.ft_total)}</td>
            <td class="num">${fmtInt(r.pt_total)}</td>
          </tr>
        `;
      }).join("");

    panel.innerHTML = `
      <div class="section-header">
        <h2>地域別・44市町村別 比較（公式地域区分3系統対応）</h2>
        <p class="section-lead">
          学校所在地ベースで、茨城県の公式地域区分3系統を切り替えて比較できます。市町村別学校基本調査は「公私合算」である点に注意してください。
        </p>
      </div>

      <div class="alert-box alert-info">
        <h3>公式地域区分3系統の境界差（常陸大宮市・大子町）</h3>
        <p>
          <strong>茨城県5地域区分（<code>pref_5region</code>：県北地域・県央地域・鹿行地域・県南地域・県西地域）</strong>と<strong>県教委学校検索5地域（<code>board_search_area</code>：県北・水戸・鹿行・県南・県西）</strong>は市町村境界が全44市町村で一致しますが、
          <strong>教育事務所管内（<code>edu_office_jurisdiction</code>）</strong>のみ<strong>常陸大宮市（08225）と大子町（08364）が「県北教育事務所」ではなく「水戸教育事務所」管内</strong>に所属します。
          ${bdiff ? `選択中の ${admY}年度・${course === "full_time" ? "全日制" : "定時制"}では、該当2市町の県立高校 <strong>${bdiff.school_count}校・募集定員 ${fmtInt(bdiff.recruitment_capacity)}人・実入学者 ${fmtInt(bdiff.actual_entrants)}人</strong>が区分切替により「県北」と「水戸」の間で移動します。` : ""}
        </p>
      </div>

      <div class="card">
        <h3>1. 地域別 県立高校入学者選抜推移（令和4〜8年度）</h3>
        <div class="controls-bar">
          <div class="control-group">
            <label>地域区分系統（3系統切替）</label>
            <div class="btn-group" role="group" aria-label="地域区分系統の選択">
              <button type="button" class="btn-toggle reg-scheme-btn" data-scheme="pref_5region" aria-pressed="${scheme === "pref_5region"}">茨城県5地域</button>
              <button type="button" class="btn-toggle reg-scheme-btn" data-scheme="board_search_area" aria-pressed="${scheme === "board_search_area"}">県教委検索5地域</button>
              <button type="button" class="btn-toggle reg-scheme-btn" data-scheme="edu_office_jurisdiction" aria-pressed="${scheme === "edu_office_jurisdiction"}">教育事務所5管内</button>
            </div>
          </div>
          <div class="control-group">
            <label>課程（分離表示）</label>
            <div class="btn-group" role="group" aria-label="課程の選択">
              <button type="button" class="btn-toggle reg-course-btn" data-course="full_time" aria-pressed="${course === "full_time"}">全日制</button>
              <button type="button" class="btn-toggle reg-course-btn" data-course="part_time" aria-pressed="${course === "part_time"}">定時制</button>
            </div>
          </div>
          <div class="control-group">
            <label for="region-adm-year">表の対象年度</label>
            <select id="region-adm-year">
              ${[2026, 2025, 2024, 2023, 2022].map((y) => `<option value="${y}" ${admY === y ? "selected" : ""}>令和${y - 2018}年度 (${y})</option>`).join("")}
            </select>
          </div>
        </div>

        ${buildRegionalLineChartSvg(scheme, course)}

        <div class="table-wrap" tabindex="0" role="region" aria-label="地域別入学者選抜集計表">
          <table>
            <caption>令和${admY - 2018}年度（${admY}）県立高校 ${course === "full_time" ? "全日制" : "定時制"} 地域別入学者選抜（系統：${esc(scheme)}）</caption>
            <thead>
              <tr>
                <th scope="col">地域名</th><th scope="col" class="num">募集校数</th>
                <th scope="col" class="num">募集定員</th><th scope="col" class="num">一般志願者</th>
                <th scope="col" class="num">合格者計</th><th scope="col" class="num">実入学者</th>
                <th scope="col" class="num">実入学構成比</th><th scope="col" class="num">充足率</th>
              </tr>
            </thead>
            <tbody>${regTableRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3>2. 44市町村別 学校基本調査 在籍・入学定員（公私合算・令和4〜7年度）</h3>
        <div class="alert-box alert-warn">
          <p><strong>注意（公私合算）：</strong>学校基本調査の市町村別データ（第28〜30表）は公立・私立合算（国立除く）です。下表では、第28表入学定員と県教委入試報告書の県立定員の算術差が正となる<strong>12市町</strong>を「私立分を含む可能性」として示しています。定員差は在籍者数ではなく、差がない場合も私立学校がないことを保証しません。</p>
        </div>
        <div class="controls-bar">
          <div class="control-group">
            <label for="muni-enr-year">対象年度（5月1日基準）</label>
            <select id="muni-enr-year">
              ${[2025, 2024, 2023, 2022].map((y) => `<option value="${y}" ${muniY === y ? "selected" : ""}>令和${y - 2018}年度 (${y}-05-01)</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="table-wrap" tabindex="0" role="region" aria-label="44市町村別学校基本調査データ表">
          <table>
            <caption>令和${muniY - 2018}年度 44市町村別 高校入学定員・全日制/定時制在籍者数（公私合算・国立除く）</caption>
            <thead>
              <tr>
                <th scope="col">JISコード</th><th scope="col">市町村名</th><th scope="col">地域（選択系統）</th>
                <th scope="col">公私混在判定（第28表−県立定員）</th>
                <th scope="col" class="num">県立募集定員（全日制＋定時制）</th><th scope="col" class="num">第28表定員(公私計)</th>
                <th scope="col" class="num">第29表 全日制在籍</th><th scope="col" class="num">第30表 定時制在籍</th>
              </tr>
            </thead>
            <tbody>${muniRows}</tbody>
          </table>
        </div>
      </div>
    `;

    panel.querySelectorAll(".reg-scheme-btn").forEach((b) => b.addEventListener("click", () => {
      STATE.regionScheme = b.dataset.scheme;
      renderRegions();
      announce(`地域区分を${b.textContent}に切り替えました`);
    }));
    panel.querySelectorAll(".reg-course-btn").forEach((b) => b.addEventListener("click", () => {
      STATE.regionCourse = b.dataset.course;
      renderRegions();
      announce(`課程を${b.textContent}に切り替えました`);
    }));
    document.getElementById("region-adm-year").addEventListener("change", (e) => {
      STATE.regionAdmYear = Number(e.target.value);
      renderRegions();
    });
    document.getElementById("muni-enr-year").addEventListener("change", (e) => {
      STATE.muniYear = Number(e.target.value);
      renderRegions();
    });
  }

  // -------------------------------------------------------------------------
  // Panel 4: Dynamics, Pseudo-Cohorts & MEXT Dropout
  // -------------------------------------------------------------------------
  function buildCohortSvg(cohorts) {
    const W = 740, H = 260, padL = 62, padR = 24, padT = 26, padB = 46;
    const cw = W - padL - padR, ch = H - padT - padB;
    const maxVal = Math.max(100, ...cohorts.flatMap((c) => [c.g1_may1 || 0, c.g2_may1 || 0, c.g3_may1 || 0]));
    const yMax = Math.ceil(maxVal / 2000) * 2000 || Math.ceil(maxVal / 500) * 500;
    const groupW = cw / cohorts.length;
    const bw = 38;

    let grid = "";
    for (let k = 0; k <= 4; k++) {
      const val = Math.round((yMax * k) / 4);
      const y = padT + ch - (val / yMax) * ch;
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#E5E7EB" stroke-width="1"/>`;
      grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#434E5E">${fmtInt(val)}</text>`;
    }

    let bars = "";
    cohorts.forEach((c, idx) => {
      const gx = padL + idx * groupW + groupW / 2;
      bars += `<text x="${gx}" y="${H - 12}" text-anchor="middle" font-size="12" font-weight="700" fill="#1A222D">${c.entry_cohort_fy}年度入学 (R${c.entry_cohort_fy - 2018})</text>`;
      const vals = [
        { k: "1年", v: c.g1_may1, pat: "url(#pat-diag-a)", stroke: "#1E4E79" },
        { k: "2年", v: c.g2_may1, pat: "url(#pat-dots-b)", stroke: "#0072B2" },
        { k: "3年", v: c.g3_may1, pat: "url(#pat-horiz-c)", stroke: "#009E73" },
      ];
      vals.forEach((item, j) => {
        const bx = gx - (bw * 1.5 + 6) + j * (bw + 6);
        if (item.v === null || item.v === undefined) {
          const ph = ch * 0.55;
          bars += `
            <rect x="${bx}" y="${padT + ch - ph}" width="${bw}" height="${ph}" fill="url(#pat-unpub)" stroke="#6B7280" stroke-dasharray="4,3"/>
            <text x="${bx + bw / 2}" y="${padT + ch - ph / 2}" text-anchor="middle" font-size="10" fill="#374151">R8詳細</text>
            <text x="${bx + bw / 2}" y="${padT + ch - ph / 2 + 13}" text-anchor="middle" font-size="10" fill="#374151">未公表</text>
          `;
        } else {
          const h = (item.v / yMax) * ch;
          bars += `
            <rect x="${bx}" y="${padT + ch - h}" width="${bw}" height="${h}" fill="${item.pat}" stroke="${item.stroke}" stroke-width="1.2"/>
            <text x="${bx + bw / 2}" y="${padT + ch - h - 5}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#1A222D">${fmtInt(item.v)}</text>
            <text x="${bx + bw / 2}" y="${padT + ch + 14}" text-anchor="middle" font-size="10" fill="#434E5E">${item.k}</text>
          `;
        }
      });
    });

    return `
      <div class="chart-container">
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="全日制本科 疑似コホート 学年別在籍者数（5月1日基準）">
          <title>全日制本科 疑似コホート 学年別在籍者数（5月1日基準）</title>
          <desc>令和4・5・6年度入学コホートの1学年・2学年・3学年在籍者数の比較。令和6年度入学の3年次は詳細報告書未公表のため斜線枠。</desc>
          ${grid}
          <line x1="${padL}" y1="${padT + ch}" x2="${W - padR}" y2="${padT + ch}" stroke="#434E5E" stroke-width="1.2"/>
          ${bars}
        </svg>
        <div class="chart-legend" aria-label="学年凡例">
          <span class="legend-item"><svg width="20" height="14" aria-hidden="true"><rect width="20" height="14" fill="url(#pat-diag-a)" stroke="#1A222D"/></svg>1学年 (t年度5/1)</span>
          <span class="legend-item"><svg width="20" height="14" aria-hidden="true"><rect width="20" height="14" fill="url(#pat-dots-b)" stroke="#1A222D"/></svg>2学年 (t+1年度5/1)</span>
          <span class="legend-item"><svg width="20" height="14" aria-hidden="true"><rect width="20" height="14" fill="url(#pat-horiz-c)" stroke="#1A222D"/></svg>3学年 (t+2年度5/1)</span>
          <span class="legend-item"><svg width="20" height="14" aria-hidden="true"><rect width="20" height="14" fill="url(#pat-unpub)" stroke="#6B7280" stroke-dasharray="3,2"/></svg>未公表（令和9年2月予定）</span>
        </div>
      </div>
    `;
  }

  function buildDropoutStackedSvg() {
    const rows = DB.dropout.yearly_trends;
    const labels = DB.dropout.reason_labels;
    const W = 760, H = 220, padL = 120, padR = 24, padT = 18, padB = 26;
    const cw = W - padL - padR;
    const barH = 26, gap = 12;

    let bars = "";
    rows.forEach((r, idx) => {
      const y = padT + idx * (barH + gap);
      bars += `<text x="${padL - 10}" y="${y + barH / 2 + 4}" text-anchor="end" font-size="12" font-weight="700" fill="#1A222D">${esc(r.japanese_era_year)} (${fmtInt(r.dropouts_total)}人)</text>`;
      let x = padL;
      DROPOUT_REASON_STYLES.forEach((st) => {
        const pct = r[`reason_${st.key}_share_pct`] || 0;
        const w = (pct / 100) * cw;
        if (w > 0) {
          bars += `<rect x="${x.toFixed(1)}" y="${y}" width="${w.toFixed(1)}" height="${barH}" fill="${st.pattern}" stroke="#FFFFFF" stroke-width="1"/>`;
          if (pct >= 9.0) {
            bars += `<text x="${(x + w / 2).toFixed(1)}" y="${y + barH / 2 + 4}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF" stroke="#111827" stroke-width="2.4" paint-order="stroke">${pct.toFixed(1)}%</text>`;
          }
          x += w;
        }
      });
    });

    const legend = DROPOUT_REASON_STYLES.map((st) => `
      <span class="legend-item">
        <svg width="20" height="14" aria-hidden="true"><rect width="20" height="14" fill="${st.pattern}" stroke="#1A222D"/></svg>
        ${esc(labels[st.key] || st.key)}
      </span>
    `).join("");

    return `
      <div class="chart-container">
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="茨城県全高校 中途退学者の理由別構成比（令和3〜7年度）">
          <title>茨城県全高校 中途退学者の理由別構成比（令和3〜7年度・文科省e-Stat）</title>
          <desc>国公私立・通信制を含む茨城県全高校の中途退学理由別100%積み上げ横棒グラフ。色とパターンで二重符号化。</desc>
          ${bars}
        </svg>
        <div class="chart-legend" aria-label="中途退学理由の凡例">${legend}</div>
      </div>
    `;
  }

  function renderDynamics() {
    const panel = document.getElementById("panel-dynamics");
    const pc = DB.pseudo_cohorts;
    const drp = DB.dropout;

    const ftCohorts = pc.prefecture_full_time_cohorts.filter((c) => c.entity_level === STATE.cohortSetter);

    const ftRows = ftCohorts.map((c) => `
      <tr>
        <th scope="row">${c.entry_cohort_fy}年度入学（R${c.entry_cohort_fy - 2018}）</th>
        <td class="num">${fmtInt(c.g1_may1)}</td>
        <td class="num">${fmtInt(c.g2_may1)}</td>
        <td class="num">${fmtSigned(c.net_change_g1_to_g2)} (${fmtPct(c.net_change_rate_g1_to_g2_pct, 2)})</td>
        <td class="num">${c.g3_may1 !== null ? fmtInt(c.g3_may1) : "未公表 (R9.2予定)"}</td>
        <td class="num">${c.net_change_g1_to_g3 !== null ? `${fmtSigned(c.net_change_g1_to_g3)} (${fmtPct(c.net_change_rate_g1_to_g3_pct, 2)})` : "—"}</td>
        <td class="num">${c.level_g3_vs_g1_pct !== null ? fmtPct(c.level_g3_vs_g1_pct, 2) : "—"}</td>
      </tr>
    `).join("");

    const ptRows = pc.prefecture_part_time_cohorts.map((c) => `
      <tr>
        <th scope="row">${c.entry_cohort_fy}年度入学（R${c.entry_cohort_fy - 2018}）</th>
        <td class="num">${fmtInt(c.g1_may1)}</td>
        <td class="num">${fmtInt(c.g2_may1)}</td>
        <td class="num">${fmtSigned(c.net_change_g1_to_g2)} (${fmtPct(c.net_change_rate_g1_to_g2_pct, 1)})</td>
        <td class="num">${fmtInt(c.g3_may1)}</td>
        <td class="num">${c.g4_may1 !== null ? fmtInt(c.g4_may1) : "未公表"}</td>
        <td><span class="badge badge-danger">3→4年比率：算出見合わせ</span><br><small>3年卒業・単位制混在のため比較不能</small></td>
      </tr>
    `).join("");

    const aprMayRows = pc.april_entrants_vs_may1_g1_alignment_check.map((a) => `
      <tr>
        <th scope="row">令和${a.fiscal_year - 2018}年度 (${a.fiscal_year})</th>
        <td class="num">${fmtInt(a.board_ft_actual_entrants_apr)}</td>
        <td class="num">${fmtInt(a.table29_public_ft_g1_may1)}</td>
        <td class="num">${fmtSigned(a.ft_may1_minus_apr_diff)}</td>
        <td class="num">${fmtInt(a.board_pt_actual_entrants_apr)}</td>
        <td class="num">${fmtInt(a.table30_public_pt_g1_may1)}</td>
        <td class="num">${fmtSigned(a.pt_may1_minus_apr_diff)}</td>
        <td class="num">${fmtSigned(a.table28_minus_board_entrants_diff)}</td>
      </tr>
    `).join("");

    const muniCohorts = pc.municipal_full_time_cohorts_public_private_combined
      .filter((m) => m.entry_cohort_fy === STATE.cohortMuniYear && m.g1_may1 > 0)
      .map((m) => {
        const flagBadge = m.comparability_status === "caution_school_type_transition_d1_to_d2"
          ? `<span class="badge badge-danger">学校種移行(D1→D2)注意</span>`
          : m.comparability_status === "caution_public_and_private_combined"
            ? `<span class="badge badge-warn">公私合算</span>`
            : m.comparability_status === "caution_small_base_n_under_50"
              ? `<span class="badge badge-warn">小規模母数(N&lt;50)</span>`
              : `<span class="badge badge-active">標準注記付き比較可</span>`;
        return `
          <tr>
            <th scope="row">${esc(m.municipality_name)}</th>
            <td>${esc(m.pref_5region)}</td>
            <td class="num">${fmtInt(m.g1_may1)}</td>
            <td class="num">${fmtInt(m.g2_may1)}</td>
            <td class="num">${fmtInt(m.g3_may1)}</td>
            <td class="num">${fmtSigned(m.net_change_g1_to_g3)}</td>
            <td class="num">${fmtPct(m.level_g3_vs_g1_pct, 1)}</td>
            <td>${flagBadge}${m.reorganization_note ? `<br><small>${esc(m.reorganization_note)}</small>` : ""}</td>
          </tr>
        `;
      }).join("");

    const drpRows = drp.yearly_trends.map((r) => `
      <tr>
        <th scope="row">${esc(r.japanese_era_year)} (${r.fiscal_year})</th>
        <td class="mono">${esc(r.denominator_reference_date)}</td>
        <td class="num">${fmtInt(r.enrolled_apr1_total)}</td>
        <td class="num">${fmtInt(r.dropouts_total)}</td>
        <td class="num"><strong>${fmtPct(r.official_dropout_rate_pct, 1)}</strong></td>
        <td class="num">${fmtInt(r.reason_school_life_maladjustment_count)} (${fmtPct(r.reason_school_life_maladjustment_share_pct, 1)})</td>
        <td class="num">${fmtInt(r.reason_career_path_change_count)} (${fmtPct(r.reason_career_path_change_share_pct, 1)})</td>
        <td class="num">${fmtInt(r.reason_academic_difficulty_count)} (${fmtPct(r.reason_academic_difficulty_share_pct, 1)})</td>
        <td class="num">${fmtInt(r.reason_economic_reason_count)} (${fmtPct(r.reason_economic_reason_share_pct, 1)})</td>
      </tr>
    `).join("");

    panel.innerHTML = `
      <div class="section-header">
        <h2>在学動態・疑似コホート・中途退学統計</h2>
        <p class="section-lead">
          学校基本調査（5月1日基準）から導出した疑似コホートと、文部科学省e-Stat中途退学統計（4月1日分母・全高校）を厳密に分離して提示します。
        </p>
      </div>

      <div class="alert-box alert-danger">
        <h3>厳守すべき解釈上の注意（混同禁止）</h3>
        <p><strong>1. 疑似コホートの学年次間純減は「中途退学者数」ではありません。</strong> 個人追跡ではないため、以下の未観測要因を含みます：${esc(pc.unobserved_factors.join(" ／ "))}。</p>
        <p><strong>2. 下段の文科省e-Stat中途退学統計は、県立全日制ではなく「国公私立・全日制/定時制/通信制・中等教育学校後期課程を含む全高校（4月1日分母）」の集計です。</strong> 県立疑似コホートと直接引き算・同一視しないでください。</p>
      </div>

      <div class="card">
        <h3>1. 全日制本科 疑似コホート（5月1日基準：令和4〜6年度入学）</h3>
        <div class="controls-bar">
          <div class="control-group">
            <label>設置者区分（分離表示）</label>
            <div class="btn-group" role="group" aria-label="疑似コホートの設置者選択">
              <button type="button" class="btn-toggle cohort-setter-btn" data-setter="setter_public" aria-pressed="${STATE.cohortSetter === "setter_public"}">公立（県立全校）</button>
              <button type="button" class="btn-toggle cohort-setter-btn" data-setter="setter_private" aria-pressed="${STATE.cohortSetter === "setter_private"}">私立（参考）</button>
              <button type="button" class="btn-toggle cohort-setter-btn" data-setter="prefecture_total" aria-pressed="${STATE.cohortSetter === "prefecture_total"}">茨城県計（公私計）</button>
            </div>
          </div>
        </div>
        ${buildCohortSvg(ftCohorts)}
        <div class="table-wrap" tabindex="0" role="region" aria-label="全日制疑似コホート詳細表">
          <table>
            <caption>全日制本科 疑似コホート（${esc(ftCohorts[0].scope_label)}・毎年5月1日現在・第29表）</caption>
            <thead>
              <tr>
                <th scope="col">入学コホート</th><th scope="col" class="num">1年 (t年度5/1)</th>
                <th scope="col" class="num">2年 (t+1年度5/1)</th><th scope="col" class="num">1→2年 純増減</th>
                <th scope="col" class="num">3年 (t+2年度5/1)</th><th scope="col" class="num">1→3年 純増減</th>
                <th scope="col" class="num">1年次比水準 (G3/G1)</th>
              </tr>
            </thead>
            <tbody>${ftRows}</tbody>
          </table>
        </div>
      </div>

      <div class="two-col">
        <div class="card" style="margin-bottom:0;">
          <h3>2. 定時制本科 疑似コホート（公立・算出見合わせあり）</h3>
          <div class="alert-box alert-warn">
            <p>定時制には3年卒業（単位制・三部制等）と4年修業が混在するため、<strong>3学年→4学年の純減率・残留率は構造的に比較不能として算出を見合わせています。</strong></p>
          </div>
          <div class="table-wrap" tabindex="0" role="region" aria-label="定時制疑似コホート表">
            <table>
              <caption>公立定時制本科 疑似コホート（第30表・5月1日現在）</caption>
              <thead>
                <tr>
                  <th scope="col">入学年度</th><th scope="col" class="num">1年</th><th scope="col" class="num">2年</th>
                  <th scope="col" class="num">1→2年純増減</th><th scope="col" class="num">3年</th><th scope="col" class="num">4年</th>
                  <th scope="col">3→4年の扱い</th>
                </tr>
              </thead>
              <tbody>${ptRows}</tbody>
            </table>
          </div>
        </div>

        <div class="card" style="margin-bottom:0;">
          <h3>3. 基準日・定義差の検証（4月入学実績 vs 5月1日1年次）</h3>
          <p style="font-size:0.86rem; color:var(--text-secondary);">
            県教委入試報告書（4月確定の実入学者）と学校基本調査（5月1日の第1学年在籍者）は無警告接続せず、差分（1年原級留置・4月中異動等）を独立検証しています。
          </p>
          <div class="table-wrap" tabindex="0" role="region" aria-label="4月実入学者と5月1日第1学年在籍者の差分検証表">
            <table>
              <caption>県立高校 4月実入学者 vs 5月1日第1学年在籍者・第28表入学者</caption>
              <thead>
                <tr>
                  <th scope="col">年度</th><th scope="col" class="num">全日4月入学</th><th scope="col" class="num">全日5/1 G1</th>
                  <th scope="col" class="num">全日差</th><th scope="col" class="num">定時4月入学</th>
                  <th scope="col" class="num">定時5/1 G1</th><th scope="col" class="num">定時差</th>
                  <th scope="col" class="num">第28表−入試計</th>
                </tr>
              </thead>
              <tbody>${aprMayRows}</tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <h3>4. 市町村別 全日制疑似コホート（公私合算・比較制約バッジ付）</h3>
        <div class="controls-bar">
          <div class="control-group">
            <label for="cohort-muni-year">入学コホート年度（3学年完結分）</label>
            <select id="cohort-muni-year">
              <option value="2023" ${STATE.cohortMuniYear === 2023 ? "selected" : ""}>2023年度入学（R5 G1 → R7 G3）</option>
              <option value="2022" ${STATE.cohortMuniYear === 2022 ? "selected" : ""}>2022年度入学（R4 G1 → R6 G3）</option>
            </select>
          </div>
        </div>
        <div class="table-wrap" tabindex="0" role="region" aria-label="市町村別全日制疑似コホート表">
          <table>
            <caption>${STATE.cohortMuniYear}年度入学 市町村別全日制疑似コホート（在籍校のある市町村・公私合算・5月1日基準）</caption>
            <thead>
              <tr>
                <th scope="col">市町村名</th><th scope="col">5地域</th>
                <th scope="col" class="num">1年 (5/1)</th><th scope="col" class="num">2年 (5/1)</th><th scope="col" class="num">3年 (5/1)</th>
                <th scope="col" class="num">1→3年純増減</th><th scope="col" class="num">G3/G1水準</th>
                <th scope="col">比較上の制約・警告</th>
              </tr>
            </thead>
            <tbody>${muniCohorts}</tbody>
          </table>
        </div>
      </div>

      <div class="card" style="border-top: 4px solid #D55E00;">
        <h3>5. 【別系列】文部科学省e-Stat 茨城県全高校 中途退学者・理由別推移（令和3〜7年度）</h3>
        <div class="alert-box alert-warn">
          <p><strong>対象範囲の相違：</strong>国公私立・全日制・定時制・<strong>広域通信制を含む通信制</strong>・中等教育学校後期課程の全在籍者（毎年4月1日分母）が対象です。令和3〜7年度の在籍者増加（91,465→105,850人）には通信制高校の増加が含まれます。</p>
        </div>
        ${buildDropoutStackedSvg()}
        <div class="table-wrap" tabindex="0" role="region" aria-label="文科省e-Stat中途退学統計表">
          <table>
            <caption>茨城県全高校 中途退学者数・公式中退率・主要理由別内訳（出典：文部科学省 e-Stat）</caption>
            <thead>
              <tr>
                <th scope="col">年度</th><th scope="col">分母基準日</th><th scope="col" class="num">4/1在籍者数</th>
                <th scope="col" class="num">中退者計</th><th scope="col" class="num">公式中退率</th>
                <th scope="col" class="num">学校生活不適応</th><th scope="col" class="num">進路変更</th>
                <th scope="col" class="num">学業不振</th><th scope="col" class="num">経済的理由</th>
              </tr>
            </thead>
            <tbody>${drpRows}</tbody>
          </table>
        </div>
      </div>
    `;

    panel.querySelectorAll(".cohort-setter-btn").forEach((b) => b.addEventListener("click", () => {
      STATE.cohortSetter = b.dataset.setter;
      renderDynamics();
      announce(`疑似コホートの設置者区分を${b.textContent}に切り替えました`);
    }));
    document.getElementById("cohort-muni-year").addEventListener("change", (e) => {
      STATE.cohortMuniYear = Number(e.target.value);
      renderDynamics();
    });
  }

  // -------------------------------------------------------------------------
  // Panel 5: Graduate Destinations (Exclusive A-G + Separate Non-additive R1/R2)
  // -------------------------------------------------------------------------
  function buildDestStackedSvg(rows, labelFn) {
    const W = 760, barH = 26, gap = 12, padL = 170, padR = 24, padT = 16, padB = 20;
    const H = padT + padB + rows.length * (barH + gap);
    const cw = W - padL - padR;

    let bars = "";
    rows.forEach((r, idx) => {
      const y = padT + idx * (barH + gap);
      bars += `<text x="${padL - 10}" y="${y + barH / 2 + 4}" text-anchor="end" font-size="11.5" font-weight="700" fill="#1A222D">${esc(labelFn(r))}</text>`;
      let x = padL;
      DEST_SERIES.forEach((st) => {
        const pct = r[st.shareKey] || 0;
        const w = (pct / 100) * cw;
        if (w > 0) {
          bars += `<rect x="${x.toFixed(1)}" y="${y}" width="${w.toFixed(1)}" height="${barH}" fill="${st.pattern}" stroke="#FFFFFF" stroke-width="1"/>`;
          if (pct >= 8.5) {
            bars += `<text x="${(x + w / 2).toFixed(1)}" y="${y + barH / 2 + 4}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF" stroke="#111827" stroke-width="2.4" paint-order="stroke">${pct.toFixed(1)}%</text>`;
          }
          x += w;
        }
      });
    });

    const legend = DEST_SERIES.map((st) => `
      <span class="legend-item">
        <svg width="20" height="14" aria-hidden="true"><rect width="20" height="14" fill="${st.pattern}" stroke="#1A222D"/></svg>
        ${esc(st.label)}
      </span>
    `).join("");

    return `
      <div class="chart-container">
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="高等学校卒業者の進路別構成比（排他分類A〜G 合計100%）">
          <title>高等学校卒業者の進路別構成比（排他分類A〜G 合計100%）</title>
          <desc>A大学等進学からG不詳・死亡までの排他7分類による100%積み上げ横棒グラフ。色とパターンで二重符号化。再掲R1・R2は非加算のため除外。</desc>
          ${bars}
        </svg>
        <div class="chart-legend" aria-label="進路排他分類の凡例">${legend}</div>
      </div>
    `;
  }

  function renderDestinations() {
    const panel = document.getElementById("panel-destinations");
    const dest = DB.destinations;

    let activeRows = [];
    let chartLabelFn = (r) => `${r.graduation_cohort} (${fmtInt(r.graduates_total)}人)`;
    let tableCaption = "";

    if (STATE.destMode === "pref_5yr") {
      activeRows = dest.prefecture_combined_5yr_r04_r08;
      tableCaption = "茨城県計（公私合算・全日制＋定時制・国立除く）卒業後の進路 5か年推移（令和4〜8年3月卒）";
    } else if (STATE.destMode === "setter_4yr") {
      activeRows = dest.setter_separated_4yr_r04_r07;
      chartLabelFn = (r) => `${r.graduation_cohort} ${r.entity_level === "setter_public" ? "公立" : "私立"}`;
      tableCaption = "設置者別（公立／私立）卒業後の進路 4か年推移（令和4〜7年3月卒 ※R8設置者別は県報告書令和9年2月予定）";
    } else {
      activeRows = dest.regional_combined_4yr_r04_r07.filter(
        (r) => r.region_scheme === STATE.destRegionScheme && r.fiscal_year === 2025
      );
      chartLabelFn = (r) => `${r.region_name} (${fmtInt(r.graduates_total)}人)`;
      tableCaption = `令和7年3月卒 地域別（公私合算）卒業後の進路（地域系統：${STATE.destRegionScheme}）`;
    }

    const exclRowsHtml = activeRows.map((r) => `
      <tr>
        <th scope="row">${esc(chartLabelFn(r))}</th>
        <td class="num"><strong>${fmtInt(r.graduates_total)}</strong></td>
        <td class="num">${fmtInt(r.A_university_etc)} <small>(${fmtPct(r.share_A_pct, 1)})</small></td>
        <td class="num">${fmtInt(r.B_vocational_spec)} <small>(${fmtPct(r.share_B_pct, 1)})</small></td>
        <td class="num">${fmtInt(r.C_vocational_gen)} <small>(${fmtPct(r.share_C_pct, 1)})</small></td>
        <td class="num">${fmtInt(r.D_public_training)} <small>(${fmtPct(r.share_D_pct, 1)})</small></td>
        <td class="num">${fmtInt(r.E_employed_total)} <small>(${fmtPct(r.share_E_pct, 1)})</small></td>
        <td class="num">${fmtInt(r.F_other)} <small>(${fmtPct(r.share_F_pct, 1)})</small></td>
        <td class="num">${fmtInt(r.G_unknown_deceased)} <small>(${fmtPct(r.share_G_pct, 1)})</small></td>
      </tr>
    `).join("");

    const repostSourceRows = STATE.destMode === "setter_4yr"
      ? dest.setter_separated_4yr_r04_r07
      : dest.prefecture_combined_5yr_r04_r08;

    const repostRowsHtml = repostSourceRows.map((r) => `
      <tr>
        <th scope="row">${esc(r.graduation_cohort)} ${r.entity_level === "setter_public" ? "（公立）" : r.entity_level === "setter_private" ? "（私立）" : "（県計・公私合算）"}</th>
        <td class="num">${fmtInt(r.E1_self_employed)}</td>
        <td class="num">${fmtInt(r.E2_permanent)}</td>
        <td class="num">${fmtInt(r.E3_fixed_term)}</td>
        <td class="num">${fmtInt(r.E4_temporary)}</td>
        <td class="num"><strong>${fmtInt(r.reposted_non_additive_R1_employed_among_ABCD)}</strong></td>
        <td class="num"><strong>${fmtInt(r.reposted_non_additive_R2_fixed_term_1yr_fulltime)}</strong></td>
        <td class="num">${fmtPct(r.recalculated_employment_ratio_pct, 1)}</td>
        <td class="num">${fmtPct(r.official_employment_ratio_pct, 1)}</td>
      </tr>
    `).join("");

    const muniGradRows = dest.municipal_combined_4yr_r04_r07
      .filter((r) => r.fiscal_year === STATE.destMuniYear && r.graduates_total > 0)
      .map((r) => `
        <tr>
          <th scope="row">${esc(r.entity_name)} ${r.private_hs_presence_detected ? `<span class="badge badge-warn">私立分を含む可能性</span>` : ""}</th>
          <td>${esc(r.pref_5region)}</td>
          <td class="num">${fmtInt(r.graduates_total)}</td>
          <td class="num">${fmtInt(r.A_university_etc)} (${fmtPct(r.share_A_pct, 1)})</td>
          <td class="num">${fmtInt(r.B_vocational_spec)} (${fmtPct(r.share_B_pct, 1)})</td>
          <td class="num">${fmtInt(r.E_employed_total)} (${fmtPct(r.share_E_pct, 1)})</td>
          <td class="num">${fmtInt(r.F_other)} (${fmtPct(r.share_F_pct, 1)})</td>
          <td class="num">${fmtPct(r.official_employment_ratio_pct, 1)}</td>
        </tr>
      `).join("");

    panel.innerHTML = `
      <div class="section-header">
        <h2>卒業後の進路（排他分類A〜G と 非加算再掲R1・R2の分離）</h2>
        <p class="section-lead">
          学校基本調査「卒業後の状況調査」（毎年5月1日現在・全日制＋定時制合算）に基づき、排他7分類と非加算再掲項目を明確に分離して可視化します。
        </p>
      </div>

      <div class="alert-box alert-info">
        <p><strong>令和8年3月卒（確報・2026年12月16日公表）の扱い：</strong>茨城県統計課確報HTMLは<strong>茨城県計（公私合算：21,756人）のみ</strong>公表済みのため、「全県計（公私合算・5か年）」系列に収録し、「設置者別（公立／私立・4か年）」系列とは厳密に分離しています。</p>
      </div>

      <div class="card">
        <h3>1. 排他分類（A〜G・合計100%）の推移・比較</h3>
        <div class="controls-bar">
          <div class="control-group">
            <label>表示系列の切替</label>
            <div class="btn-group" role="group" aria-label="卒業後進路の表示系列">
              <button type="button" class="btn-toggle dest-mode-btn" data-mode="pref_5yr" aria-pressed="${STATE.destMode === "pref_5yr"}">全県計・公私合算（R4〜R8・5か年）</button>
              <button type="button" class="btn-toggle dest-mode-btn" data-mode="setter_4yr" aria-pressed="${STATE.destMode === "setter_4yr"}">設置者別：公立／私立（R4〜R7・4か年）</button>
              <button type="button" class="btn-toggle dest-mode-btn" data-mode="regional_4yr" aria-pressed="${STATE.destMode === "regional_4yr"}">地域別・公私合算（R7・3系統対応）</button>
            </div>
          </div>
          ${STATE.destMode === "regional_4yr" ? `
            <div class="control-group">
              <label for="dest-region-scheme">地域区分系統</label>
              <select id="dest-region-scheme">
                <option value="pref_5region" ${STATE.destRegionScheme === "pref_5region" ? "selected" : ""}>茨城県5地域区分</option>
                <option value="board_search_area" ${STATE.destRegionScheme === "board_search_area" ? "selected" : ""}>県教委検索5地域</option>
                <option value="edu_office_jurisdiction" ${STATE.destRegionScheme === "edu_office_jurisdiction" ? "selected" : ""}>教育事務所5管内</option>
              </select>
            </div>
          ` : ""}
        </div>

        ${buildDestStackedSvg(activeRows, chartLabelFn)}

        <div class="table-wrap" tabindex="0" role="region" aria-label="進路排他分類詳細表">
          <table>
            <caption>${esc(tableCaption)}</caption>
            <thead>
              <tr>
                <th scope="col">区分</th><th scope="col" class="num">卒業者総数</th>
                <th scope="col" class="num">A 大学等</th><th scope="col" class="num">B 専修(専門)</th>
                <th scope="col" class="num">C 専修(一般)</th><th scope="col" class="num">D 職業訓練</th>
                <th scope="col" class="num">E 就職者等計</th><th scope="col" class="num">F 左記以外</th>
                <th scope="col" class="num">G 不詳・死亡</th>
              </tr>
            </thead>
            <tbody>${exclRowsHtml}</tbody>
          </table>
        </div>
      </div>

      <div class="card" style="border-top:4px solid #0072B2;">
        <h3>2. 【非加算・再掲】E就職者等内訳・R1・R2 および公式「卒業者に占める就職者の割合」</h3>
        <p style="font-size:0.88rem; color:var(--text-secondary);">
          公式の就職者割合は <code>(E1自営業主等 + E2無期雇用 + R1[A〜Dのうち就職] + R2[E3有期のうち1年以上フルタイム]) ÷ 卒業者総数 × 100</code> で算出されます。R1・R2は再掲項目であり、A〜Gに重複加算しません。
        </p>
        <div class="table-wrap" tabindex="0" role="region" aria-label="再掲項目と公式就職者割合の検算表">
          <table>
            <caption>就職者等E内訳・非加算再掲（R1・R2）および公式就職者割合の再計算照合</caption>
            <thead>
              <tr>
                <th scope="col">卒業年・区分</th>
                <th scope="col" class="num">E1 自営等</th><th scope="col" class="num">E2 無期雇用</th>
                <th scope="col" class="num">E3 有期雇用</th><th scope="col" class="num">E4 臨時</th>
                <th scope="col" class="num">R1 再掲(A-D就職)</th><th scope="col" class="num">R2 再掲(1年以上FT)</th>
                <th scope="col" class="num">再計算就職割合</th><th scope="col" class="num">原資料公表値</th>
              </tr>
            </thead>
            <tbody>${repostRowsHtml}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3>3. 44市町村別 卒業後の進路（公私合算・令和4〜7年3月卒）</h3>
        <div class="controls-bar">
          <div class="control-group">
            <label for="dest-muni-year">卒業年度</label>
            <select id="dest-muni-year">
              ${[2025, 2024, 2023, 2022].map((y) => `<option value="${y}" ${STATE.destMuniYear === y ? "selected" : ""}>令和${y - 2018}年3月卒 (${y})</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="table-wrap" tabindex="0" role="region" aria-label="市町村別卒業後進路表">
          <table>
            <caption>令和${STATE.destMuniYear - 2018}年3月卒 市町村別卒業後の状況（卒業者計&gt;0の市町村・公私合算）</caption>
            <thead>
              <tr>
                <th scope="col">市町村名</th><th scope="col">5地域</th><th scope="col" class="num">卒業者総数</th>
                <th scope="col" class="num">A 大学等</th><th scope="col" class="num">B 専修(専門)</th>
                <th scope="col" class="num">E 就職者等</th><th scope="col" class="num">F 左記以外</th>
                <th scope="col" class="num">公式就職者割合</th>
              </tr>
            </thead>
            <tbody>${muniGradRows}</tbody>
          </table>
        </div>
      </div>
    `;

    panel.querySelectorAll(".dest-mode-btn").forEach((b) => b.addEventListener("click", () => {
      STATE.destMode = b.dataset.mode;
      renderDestinations();
      announce(`卒業後進路の表示系列を${b.textContent}に切り替えました`);
    }));
    const drs = document.getElementById("dest-region-scheme");
    if (drs) drs.addEventListener("change", (e) => {
      STATE.destRegionScheme = e.target.value;
      renderDestinations();
    });
    document.getElementById("dest-muni-year").addEventListener("change", (e) => {
      STATE.destMuniYear = Number(e.target.value);
      renderDestinations();
    });
  }

  // -------------------------------------------------------------------------
  // Panel 6: Provenance, Source Registry, Discrepancies, Rights & Guide
  // -------------------------------------------------------------------------
  function renderProvenance() {
    const panel = document.getElementById("panel-provenance");
    const srcs = DB.sources.sources;
    const cats = Array.from(new Set(srcs.map((s) => s.category))).sort();

    const filtered = srcs.filter((s) => {
      if (STATE.sourceCategory !== "ALL" && s.category !== STATE.sourceCategory) return false;
      if (STATE.sourceQuery) {
        const q = STATE.sourceQuery.trim().toLowerCase();
        const hay = `${s.source_id} ${s.title} ${s.issuer} ${s.notes || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const srcRows = filtered.map((s) => `
      <tr class="${STATE.sourceQuery && STATE.sourceQuery.trim().toLowerCase() === s.source_id.toLowerCase() ? "source-row-exact" : ""}">
        <td class="mono">${esc(s.source_id)}</td>
        <th scope="row">
          ${esc(s.title)}
          <div><small style="color:var(--text-muted);">${esc(s.pages_or_tables)}</small></div>
        </th>
        <td>${esc(s.issuer)}</td>
        <td class="mono">${esc(s.reference_date)}</td>
        <td><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">一次資料URL</a></td>
        <td>
          <span class="badge ${String(s.rights_status).includes("cc_by") ? "badge-active" : "badge-warn"}">${esc(s.rights_status)}</span>
          <div><small>${esc(s.raw_file_redistribution)}</small></div>
        </td>
      </tr>
    `).join("");

    const discRows = (DB.overview.cross_source_discrepancies || []).map((d) => `
      <tr>
        <td class="mono">${esc(d.discrepancy_id)}</td>
        <td class="mono">${esc(d.fiscal_year)}</td>
        <td>${esc(d.metric)}</td>
        <td>${esc(d.source_a)}</td>
        <td>${esc(d.source_b)}</td>
        <td>${esc(d.note)}</td>
      </tr>
    `).join("");

    const errRows = (DB.overview.known_source_errors || []).map((e) => `
      <tr>
        <td class="mono">${esc(e.source_id)}</td>
        <td>${esc(e.sheet)}</td>
        <td class="num">${fmtInt(e.total_error_cells)}セル</td>
        <td>${esc(e.note)}</td>
      </tr>
    `).join("");

    // 代表資料のURLと名称は情報源台帳から取得する。
    const featuredIds = ["SRC-IBK-EDU-ADM-R08", "SRC-IBK-EDU-LIST-R08", "SRC-IBK-STAT-KIHON-R08-CONFIRMED", "SRC-ESTAT-DROPOUT-R07", "SRC-IBK-EDU-REFORM-II", "SRC-MEXT-KIHON-R08-ESTAT"];
    const featured = featuredIds.map((id) => srcs.find((source) => source.source_id === id)).filter(Boolean);
    const featuredLinks = featured.map((source) => `<li><a href="${esc(source.url)}" target="_blank" rel="noopener noreferrer">${esc(source.title)}</a> <small>（${esc(source.issuer)}）</small></li>`).join("");

    panel.innerHTML = `
      <div class="section-header">
        <h2>出典・来歴・原資料不一致・権利および再現手順</h2>
        <p class="section-lead">
          全観測値から一次資料まで遡れる情報源台帳（35件）、原資料間の不一致・既知エラーの透明な保持記録、および権利・ライセンスを提示します。
        </p>
      </div>

      <div class="card">
        <h3>主な参照先</h3>
        <p>県教育委員会、茨城県、文部科学省などの公開資料へ直接移動できます。</p>
        <ul class="featured-source-links">${featuredLinks}</ul>
      </div>
      <div class="card">
        <h3>1. 一次情報源台帳（全${srcs.length}件・2026年12月17日確認）</h3>
        <div class="controls-bar" role="search" aria-label="情報源台帳の絞り込み">
          <div class="control-group grow">
            <label for="source-search-input">資料ID・資料名・発行主体で検索</label>
            <input id="source-search-input" type="search" value="${esc(STATE.sourceQuery)}" placeholder="例：正誤表、e-Stat、入試、R08…">
          </div>
          <div class="control-group">
            <label for="source-cat-select">カテゴリ</label>
            <select id="source-cat-select">
              <option value="ALL">すべて（${srcs.length}件）</option>
              ${cats.map((c) => `<option value="${esc(c)}" ${STATE.sourceCategory === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="table-wrap" tabindex="0" role="region" aria-label="情報源台帳テーブル">
          <table>
            <caption>一次資料一覧（権利未確認の原ファイル自体はリポジトリに同梱せずURL・SHA-256で追跡）</caption>
            <thead>
              <tr>
                <th scope="col">資料ID</th><th scope="col">資料名称・該当表</th><th scope="col">発行主体</th>
                <th scope="col">基準日</th><th scope="col">一次URL</th><th scope="col">権利・原資料再配布</th>
              </tr>
            </thead>
            <tbody>${srcRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3>2. 原資料間不一致および原資料内既知エラーの記録</h3>
        <p style="font-size:0.88rem; color:var(--text-secondary);">
          異なる資料間や同一資料内の数値差異を隠蔽せず、事実として並存記録しています（入試報告書R5・R7の定時制合格者数1〜2名差を含む）。
        </p>
        <div class="table-wrap" tabindex="0" role="region" aria-label="原資料間不一致一覧" style="margin-bottom:14px;">
          <table>
            <caption>検出済みの原資料間・表間不一致</caption>
            <thead>
              <tr><th scope="col">ID</th><th scope="col">年度</th><th scope="col">項目</th><th scope="col">資料A</th><th scope="col">資料B</th><th scope="col">注記・採用判断</th></tr>
            </thead>
            <tbody>${discRows}</tbody>
          </table>
        </div>
        <div class="table-wrap" tabindex="0" role="region" aria-label="原資料既知エラー一覧">
          <table>
            <caption>原資料Excel内の既知数式エラー（補完せず source_error として記録）</caption>
            <thead>
              <tr><th scope="col">資料ID</th><th scope="col">シート名</th><th scope="col" class="num">該当セル数</th><th scope="col">詳細</th></tr>
            </thead>
            <tbody>${errRows}</tbody>
          </table>
        </div>
      </div>

      <div class="two-col">
        <div class="card" style="margin-bottom:0;">
          <h3>3. 権利・ライセンス</h3>
          <ul style="padding-left:20px; font-size:0.88rem; margin:8px 0;">
            <li><strong>構造化データ：</strong>YAML正本・生成CSV/JSONなどのうち本プロジェクトが権利を持つ部分は <a rel="license" href="https://creativecommons.org/licenses/by/4.0/deed.ja">CC BY 4.0</a> です。出典・ライセンス・変更の有無を明記してください。</li>
            <li><strong>Webページのソースコード：</strong>HTML・CSS・JavaScriptは <a href="https://github.com/kojikomatsuzaki/ibaraki-high-school-statistics/blob/main/LICENSES/GPL-3.0-only.txt">GPL-3.0-only</a> です。生成・検証用Pythonスクリプト等は対象外で、利用条件は未指定です。</li>
            <li><strong>原資料：</strong>原資料ファイルは同梱せず、各提供元のWebサイトへのリンクを掲載しています。第三者が権利を持つ部分には各提供元の利用条件が適用されます。</li>
            <li><strong>お問い合わせ：</strong>どなたも同じ利用条件で、事前連絡は不要です。ご利用報告や情報交換も歓迎します。</li>
          </ul>
        </div>

        <div class="card" style="margin-bottom:0;">
          <h3>4. 決定論的再生成・ローカル検証手順</h3>
          <pre style="background:#1F2937; color:#F9FAFB; padding:12px; border-radius:6px; overflow-x:auto; font-size:0.8rem;"><code># 1. YAML正本から機械可読CSV/JSONを再生成
python3 scripts/generate_outputs.py

# 2. YAML正本から導出統計・疑似コホートを再生成
python3 scripts/build_statistics.py

# 3. 静的サイト用バンドルを再生成
python3 scripts/build_site.py

# 4. 自動セルフチェックを実行
python3 scripts/self_check.py

# 5. ローカル閉域プレビュー（外部非公開）
python3 -m http.server --bind 127.0.0.1 8000 --directory site</code></pre>
        </div>
      </div>
    `;

    const si = document.getElementById("source-search-input");
    si.addEventListener("input", (e) => {
      STATE.sourceQuery = e.target.value;
      const pos = e.target.selectionStart;
      renderProvenance();
      const ni = document.getElementById("source-search-input");
      ni.focus();
      ni.setSelectionRange(pos, pos);
    });
    document.getElementById("source-cat-select").addEventListener("change", (e) => {
      STATE.sourceCategory = e.target.value;
      renderProvenance();
    });
  }

  // -------------------------------------------------------------------------
  // 表の列見出しによる並べ替え
  // -------------------------------------------------------------------------
  // 表示中の行・列をそのままCSVにする。先頭にBOMを付けExcelでも文字化けしにくくする。
  function csvField(value) {
    let text = String(value ?? "").replace(/\r\n?/g, "\n");
    // 表計算ソフトで数式として解釈される文字列は、文字列として扱う。
    if (/^\s*[=+@-]/.test(text) && !/^\s*[+-]?\d[\d,]*(?:\.\d+)?(?:%|人)?\s*$/.test(text)) {
      text = "'" + text;
    }
    return '"' + text.replace(/"/g, '""') + '"';
  }

  function exportVisibleTable(table) {
    const headers = Array.from(table.tHead?.rows[0]?.cells || []);
    const body = table.tBodies[0];
    if (!headers.length || !body) return;
    const cleanText = (cell) => {
      const copy = cell.cloneNode(true);
      copy.querySelectorAll(".sort-indicator, .open-school-btn").forEach((item) => item.remove());
      copy.querySelectorAll("br").forEach((item) => item.replaceWith(document.createTextNode("\n")));
      // 一次資料などのリンク先も、ダウンロード後にたどれる形で残す。
      copy.querySelectorAll("a[href]").forEach((item) => {
        const href = item.getAttribute("href");
        if (/^https?:\/\//i.test(href) && item.textContent.trim() !== href) {
          item.append(document.createTextNode(` (${href})`));
        }
      });
      return copy.textContent.replace(/\s*\n\s*/g, "\n").trim();
    };
    // 「詳細を見る」は操作ボタンなのでデータ列から除く。
    const indices = headers.map((cell, index) => ({ index, label: cleanText(cell) }))
      .filter(({ label }) => label && label !== "詳細").map(({ index }) => index);
    const rows = Array.from(body.rows)
      .filter((row) => row.cells.length === headers.length && Array.from(row.cells).every((cell) => cell.colSpan === 1 && cell.rowSpan === 1));
    const csvRows = [indices.map((i) => cleanText(headers[i])),
      ...rows.map((row) => indices.map((i) => cleanText(row.cells[i])))];
    const csv = "\uFEFF" + csvRows.map((row) => row.map(csvField).join(",")).join("\r\n") + "\r\n";
    const name = (table.caption?.textContent.trim() || "表データ").replace(/[\\\\/:*?"<>|\x00-\x1f]/g, "_").slice(0, 80);
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${name}.csv`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    announce(`${name}の表示中の表をCSVで保存します`);
  }

  function addTableDownload(table) {
    if (table.dataset.downloadReady || !table.tHead || !table.tBodies[0]) return;
    const wrap = table.closest(".table-wrap");
    if (!wrap || !wrap.parentNode) return;
    const button = document.createElement("button");
    const caption = table.caption?.textContent.trim() || "この表";
    button.type = "button";
    button.className = "btn-secondary table-download-btn";
    button.textContent = "表示中の表をCSVダウンロード";
    button.setAttribute("aria-label", `${caption}をCSVダウンロード`);
    button.addEventListener("click", () => exportVisibleTable(table));
    table.dataset.downloadReady = "true";
    wrap.parentNode.insertBefore(button, wrap);
  }

  function enhanceTableSorting() {
    document.querySelectorAll(".view-panel table, #school-modal table").forEach((table) => {
      addTableDownload(table);
      const headers = table.querySelectorAll("thead tr");
      const body = table.tBodies[0];
      if (headers.length !== 1 || !body || table.dataset.sortReady) return;
      const cells = Array.from(headers[0].cells);
      if (cells.some((cell) => cell.colSpan !== 1 || cell.rowSpan !== 1)) return;
      table.dataset.sortReady = "true";

      cells.forEach((header, index) => {
        if (header.tagName !== "TH" || header.textContent.trim() === "詳細") return;
        const label = header.textContent.trim();
        if (!label) return;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "table-sort-button";
        button.textContent = label;
        if (label.includes("実入学/定員")) button.title = "実入学者数の順に並べ替えます";
        button.setAttribute("aria-label", `${label}で昇順に並べ替え`);
        const indicator = document.createElement("span");
        indicator.className = "sort-indicator";
        indicator.setAttribute("aria-hidden", "true");
        indicator.textContent = " ↕";
        button.append(indicator);
        header.replaceChildren(button);

        button.addEventListener("click", () => {
          const rows = Array.from(body.rows);
          // 見出しをまとめた表や「該当なし」の表示は並べ替えない。
          if (rows.some((row) => row.cells.length !== cells.length || Array.from(row.cells).some((c) => c.colSpan !== 1 || c.rowSpan !== 1))) return;
          const direction = header.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
          cells.forEach((h) => {
            h.removeAttribute("aria-sort");
            const b = h.querySelector(".table-sort-button");
            if (b) {
              b.setAttribute("aria-label", `${b.firstChild.textContent}で昇順に並べ替え`);
              b.querySelector(".sort-indicator").textContent = " ↕";
            }
          });
          header.setAttribute("aria-sort", direction);
          button.setAttribute("aria-label", `${label}で${direction === "ascending" ? "降順" : "昇順"}に並べ替え`);
          indicator.textContent = direction === "ascending" ? " ↑" : " ↓";

          const numeric = header.classList.contains("num");
          const getValue = (row) => {
            const text = row.cells[index].textContent.trim();
            if (!text || /^[—–―-]+$/.test(text)) return null;
            if (!numeric) return text;
            const match = text.replace(/,/g, "").replace(/−/g, "-").match(/^\s*[-+]?\d+(?:\.\d+)?/);
            return match ? Number(match[0]) : null;
          };
          const collator = new Intl.Collator("ja", { numeric: true });
          rows.map((row, order) => ({ row, order, value: getValue(row) }))
            .sort((a, b) => {
              if (a.value === null && b.value === null) return a.order - b.order;
              if (a.value === null) return 1;
              if (b.value === null) return -1;
              const cmp = numeric ? a.value - b.value : collator.compare(a.value, b.value);
              return (direction === "ascending" ? cmp : -cmp) || a.order - b.order;
            }).forEach(({ row }) => body.append(row));
          announce(`${label}を${direction === "ascending" ? "昇順" : "降順"}に並べ替えました`);
        });
      });
    });
  }

  // -------------------------------------------------------------------------
  // Tab Navigation & Keyboard Support (WAI-ARIA Tabs Pattern)
  // -------------------------------------------------------------------------
  const RENDERERS = {
    overview: renderOverview,
    schools: renderSchools,
    regions: renderRegions,
    dynamics: renderDynamics,
    destinations: renderDestinations,
    provenance: renderProvenance,
  };

  function activateView(viewName, updateHash = true) {
    if (!RENDERERS[viewName]) viewName = "overview";
    STATE.view = viewName;

    const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
    tabs.forEach((t) => {
      const isActive = t.dataset.view === viewName;
      t.classList.toggle("active", isActive);
      t.setAttribute("aria-selected", String(isActive));
      t.setAttribute("tabindex", isActive ? "0" : "-1");
    });

    document.querySelectorAll(".view-panel").forEach((p) => {
      const match = p.id === `panel-${viewName}`;
      p.classList.toggle("hidden", !match);
    });

    RENDERERS[viewName]();

    if (updateHash && window.location.hash !== `#${viewName}`) {
      history.replaceState(null, "", `#${viewName}`);
    }
    const activeTab = document.getElementById(`tab-${viewName}`);
    if (activeTab) {
      document.getElementById("current-view-label").textContent = activeTab.textContent.trim().replace(/^\d+\.\s*/, "");
      announce(`${activeTab.textContent.trim()} を表示しています`);
    }
  }

  function setupTabsAndModal() {
    const tableObserver = new MutationObserver(enhanceTableSorting);
    tableObserver.observe(document.body, { childList: true, subtree: true });
    const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
    tabs.forEach((tab, idx) => {
      tab.addEventListener("click", () => {
        activateView(tab.dataset.view);
        const menu = document.getElementById("navigation-menu");
        menu.open = false;
        menu.querySelector("summary").focus();
      });
      tab.addEventListener("keydown", (e) => {
        let nextIdx = null;
        if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
        else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
        else if (e.key === "Home") nextIdx = 0;
        else if (e.key === "End") nextIdx = tabs.length - 1;
        if (nextIdx !== null) {
          e.preventDefault();
          tabs[nextIdx].focus();
          activateView(tabs[nextIdx].dataset.view);
        }
      });
    });

    document.addEventListener("keydown", (event) => {
      const menu = document.getElementById("navigation-menu");
      if (event.key === "Escape" && menu.open) {
        menu.open = false;
        menu.querySelector("summary").focus();
      }
    });

    // Modal close events
    document.getElementById("modal-close-btn").addEventListener("click", closeSchoolModal);
    document.getElementById("school-modal-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "school-modal-backdrop") closeSchoolModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeSchoolModal();
    });

    window.addEventListener("hashchange", () => {
      const h = window.location.hash.replace(/^#/, "");
      if (RENDERERS[h] && h !== STATE.view) activateView(h, false);
    });
  }

  // 公開版の更新日と、各統計の基準日・資料確認日は別に扱う。
  async function showSiteLastUpdated() {
    const element = document.getElementById("site-last-updated");
    if (!element) return;
    try {
      const response = await fetch("./last-updated.json", { cache: "no-store" });
      if (!response.ok) throw new Error("更新日を取得できません");
      const metadata = await response.json();
      if (!/^\d{4}-\d{2}-\d{2}$/.test(metadata.last_updated)) throw new Error("更新日の形式が不正です");
      element.dateTime = metadata.last_updated;
      const [year, month, day] = metadata.last_updated.split("-");
      element.textContent = `${year}年${Number(month)}月${Number(day)}日`;
    } catch (_) {
      element.textContent = "未確認";
    }
  }

  async function init() {
    setupTabsAndModal();
    showSiteLastUpdated();
    try {
      const res = await fetch("./data/bundle.json", { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      DB = await res.json();
      document.getElementById("loading-state").classList.add("hidden");
      document.getElementById("meta-source-count").textContent = `${DB.sources.total_sources}件`;
      document.getElementById("meta-school-count").textContent = `${DB.schools.total_schools}件`;
      const initial = window.location.hash.replace(/^#/, "");
      activateView(RENDERERS[initial] ? initial : "overview", false);
    } catch (err) {
      document.getElementById("loading-state").classList.add("hidden");
      document.getElementById("error-state").classList.remove("hidden");
      document.getElementById("error-message").textContent = String(err);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
