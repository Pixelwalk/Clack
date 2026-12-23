/* Clack Split-Flap Mechanical Engine — Phase 2 (zero external dependencies) */
(function () {
  "use strict";

  const DEFAULT_DRUM =
    " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.:,-/!?+'\"()";

  const TOKEN_REGEX = /\{(HH:MM:SS|HH:MM|TIME|DATE|DAY|MONTH|YEAR)\}/gi;
  const SECOND_TOKEN_REGEX = /\{HH:MM:SS\}/i;
  const DAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];
  const MONTHS = [
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
  ];

  const HEADER_ICON_SVGS = {
    plane:
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg>',
    train:
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="16" height="15" rx="3"/><path d="M4 11h16"/><path d="M12 3v8"/><path d="m8 18-2 3"/><path d="m16 18 2 3"/><circle cx="9" cy="14.5" r="0.8" fill="currentColor"/><circle cx="15" cy="14.5" r="0.8" fill="currentColor"/></svg>',
    bus:
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M3 11h18"/><path d="M7 17v3"/><path d="M17 17v3"/><circle cx="7.5" cy="14" r="0.8" fill="currentColor"/><circle cx="16.5" cy="14" r="0.8" fill="currentColor"/></svg>',
    ferry:
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 18c2 1.2 4 1.2 6 0 2 1.2 4 1.2 6 0 2 1.2 4 1.2 6 0"/><path d="M4 14l1.5-5h13L20 14"/><path d="M9 9V5h6v4"/></svg>',
    rocket:
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/></svg>',
  };

  const state = {
    config: {
      preset: "minimal",
      rows: 4,
      cols: 16,
      flipSpeedMs: 55,
      staggerMs: 28,
      drum: DEFAULT_DRUM,
      backgroundColor: "#0b0c0e",
      tileColor: "#0f1014",
      textColor: "#f7f7f5",
      accentColor: "#e5e7eb",
      headerIconColor: "#e5e7eb",
      headerTitleColor: "#e5e7eb",
      statusOkColor: "#22c55e",
      statusWarnColor: "#f59e0b",
      statusAlertColor: "#ef4444",
      title: "DEPARTURES",
      subtitle: "",
      showHeader: false,
      headerIcon: "plane",
      headers: [],
      forExport: false,
      fillFrame: false,
      marginPct: 6,
    },
    content: [], // Raw content with dynamic tokens preserved
    cells: [], // Flat list of tile controllers
    gridCols: 16,
    animatingCount: 0,
    lastFlipAt: null,
    truncatedItems: [],
    hasClockTokens: false,
    hasSecondTokens: false,
    clockEnabled: true,
    clockTimer: null,
    exportPlan: null,
  };

  const dom = {
    stage: document.getElementById("stage"),
    board: document.getElementById("board"),
    boardHeader: document.getElementById("board-header"),
    boardIcon: document.getElementById("board-icon"),
    boardTitle: document.getElementById("board-title"),
    boardSubtitle: document.getElementById("board-subtitle"),
    colHeaders: document.getElementById("column-headers"),
    grid: document.getElementById("grid"),
  };

  function getDrum() {
    const raw = state.config.drum || DEFAULT_DRUM;
    return raw.length >= 2 ? raw : DEFAULT_DRUM;
  }

  function normalizeChar(ch) {
    if (!ch) return " ";
    const upper = String(ch).toUpperCase().slice(0, 1);
    const drum = getDrum();
    return drum.includes(upper) ? upper : " ";
  }

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  function resolveTokens(text, now) {
    const raw = String(text === undefined || text === null ? "" : text);
    if (!raw.includes("{")) return raw;
    const d = now || new Date();
    const hh = pad2(d.getHours());
    const mm = pad2(d.getMinutes());
    const ss = pad2(d.getSeconds());
    const dateStr = `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
    const dayStr = DAYS[d.getDay()];
    const monthStr = MONTHS[d.getMonth()];
    const yearStr = String(d.getFullYear());

    return raw.replace(TOKEN_REGEX, (_match, token) => {
      const upper = token.toUpperCase();
      if (upper === "HH:MM:SS") return `${hh}:${mm}:${ss}`;
      if (upper === "HH:MM" || upper === "TIME") return `${hh}:${mm}`;
      if (upper === "DATE") return dateStr;
      if (upper === "DAY") return dayStr;
      if (upper === "MONTH") return monthStr;
      if (upper === "YEAR") return yearStr;
      return _match;
    });
  }

  function inspectContentTokens(content) {
    let hasClock = false;
    let hasSecond = false;
    const checkStr = (s) => {
      if (typeof s !== "string" || !s.includes("{")) return;
      if (TOKEN_REGEX.test(s)) {
        hasClock = true;
      }
      TOKEN_REGEX.lastIndex = 0;
      if (SECOND_TOKEN_REGEX.test(s)) {
        hasSecond = true;
      }
    };

    (content || []).forEach((row) => {
      if (typeof row === "string") {
        checkStr(row);
      } else if (row && typeof row === "object") {
        Object.keys(row).forEach((k) => {
          if (k !== "state") checkStr(String(row[k] || ""));
        });
      }
    });
    return { hasClock, hasSecond };
  }

  function scheduleClockTimer() {
    if (state.clockTimer !== null) {
      clearInterval(state.clockTimer);
      state.clockTimer = null;
    }
    const info = inspectContentTokens(state.content);
    state.hasClockTokens = info.hasClock;
    state.hasSecondTokens = info.hasSecond;

    if (!state.clockEnabled || !info.hasClock) {
      return;
    }
    const intervalMs = info.hasSecond ? 1000 : 10000;
    state.clockTimer = setInterval(() => {
      // Only update tiles whose resolved character actually changed
      applyContent(true, false, true);
    }, intervalMs);
  }

  function fitText(text, width) {
    const str = String(text || "").toUpperCase();
    const truncated = str.length > width;
    const fitted = truncated ? str.slice(0, width) : str + " ".repeat(width - str.length);
    return { fitted, truncated, original: str, width };
  }

  function computeLayout(preset, cols) {
    if (preset === "status") {
      // Ensure status column fits "BOARDING" (8 chars) whenever cols permits
      let statusWidth = cols >= 22 ? Math.max(8, Math.min(10, Math.round(cols * 0.30))) : Math.max(4, Math.round(cols * 0.34));
      let metaWidth = cols >= 20 ? Math.max(5, Math.min(8, Math.round(cols * 0.20))) : Math.max(3, Math.round(cols * 0.24));
      if (statusWidth + metaWidth + 4 > cols) {
        metaWidth = Math.max(3, Math.min(metaWidth, cols - statusWidth - 4));
      }
      const labelWidth = Math.max(2, cols - statusWidth - metaWidth);
      return {
        type: "status",
        segments: [
          { key: "label", width: labelWidth, kind: "text" },
          { key: "meta", width: metaWidth, kind: "text" },
          { key: "status", width: statusWidth, kind: "status" },
        ],
      };
    }

    if (preset === "airport") {
      const col3Width = Math.max(4, Math.min(7, Math.round(cols * 0.18)));
      const col2Width = Math.max(5, Math.min(8, Math.round(cols * 0.22)));
      const col1Width = Math.max(6, cols - col2Width - col3Width);
      return {
        type: "airport",
        segments: [
          { key: "col1", width: col1Width, kind: "text" },
          { key: "col2", width: col2Width, kind: "text" },
          { key: "col3", width: col3Width, kind: "text" },
        ],
      };
    }

    return {
      type: "minimal",
      segments: [{ key: "text", width: cols, kind: "text" }],
    };
  }

  function extractRowCells(rowData, layout, rowIdx, now, truncatedOut) {
    const cells = [];
    const preset = state.config.preset;

    if (preset === "status") {
      const obj =
        typeof rowData === "object" && rowData !== null
          ? rowData
          : { label: String(rowData || ""), meta: "", status: "", state: "ok" };
      const statusState = ["ok", "warn", "alert"].includes(obj.state)
        ? obj.state
        : "ok";
      layout.segments.forEach((seg) => {
        const resolved = resolveTokens(obj[seg.key] || "", now);
        const res = fitText(resolved, seg.width);
        if (res.truncated && truncatedOut) {
          truncatedOut.push({
            row: rowIdx + 1,
            field: seg.key,
            text: res.original.trim(),
            maxWidth: res.width,
          });
        }
        for (let i = 0; i < seg.width; i++) {
          cells.push({
            ch: normalizeChar(res.fitted[i]),
            kind: seg.kind,
            statusState: seg.kind === "status" ? statusState : null,
          });
        }
      });
      return cells;
    }

    if (preset === "airport") {
      const obj =
        typeof rowData === "object" && rowData !== null
          ? rowData
          : { col1: String(rowData || ""), col2: "", col3: "" };
      layout.segments.forEach((seg) => {
        const resolved = resolveTokens(obj[seg.key] || "", now);
        const res = fitText(resolved, seg.width);
        if (res.truncated && truncatedOut) {
          truncatedOut.push({
            row: rowIdx + 1,
            field: seg.key,
            text: res.original.trim(),
            maxWidth: res.width,
          });
        }
        for (let i = 0; i < seg.width; i++) {
          cells.push({
            ch: normalizeChar(res.fitted[i]),
            kind: "text",
            statusState: null,
          });
        }
      });
      return cells;
    }

    const rawLine =
      typeof rowData === "object" && rowData !== null
        ? rowData.text || rowData.label || ""
        : String(rowData || "");
    const resolved = resolveTokens(rawLine, now);
    const res = fitText(resolved, layout.segments[0].width);
    if (res.truncated && truncatedOut) {
      truncatedOut.push({
        row: rowIdx + 1,
        field: "text",
        text: res.original.trim(),
        maxWidth: res.width,
      });
    }
    for (let i = 0; i < res.fitted.length; i++) {
      cells.push({
        ch: normalizeChar(res.fitted[i]),
        kind: "text",
        statusState: null,
      });
    }
    return cells;
  }

  function applyThemeVariables() {
    const c = state.config;
    const root = document.documentElement;
    root.style.setProperty("--bg-color", c.backgroundColor);
    root.style.setProperty("--tile-color", c.tileColor);
    root.style.setProperty("--tile-text", c.textColor);
    root.style.setProperty("--accent-color", c.accentColor);
    root.style.setProperty("--header-icon-color", c.headerIconColor || c.accentColor);
    root.style.setProperty("--header-title-color", c.headerTitleColor || c.accentColor);
    root.style.setProperty("--status-ok", c.statusOkColor);
    root.style.setProperty("--status-warn", c.statusWarnColor);
    root.style.setProperty("--status-alert", c.statusAlertColor);

    document.body.classList.remove(
      "preset-minimal",
      "preset-status",
      "preset-airport",
      "preset-calendar",
      "export-mode",
      "fill-frame"
    );
    document.body.classList.add(`preset-${c.preset}`);
    if (c.forExport) document.body.classList.add("export-mode");
    if (c.fillFrame) document.body.classList.add("fill-frame");

    const showHeader = Boolean(c.showHeader && (c.title || c.subtitle));
    dom.boardHeader.hidden = !showHeader;
    dom.boardTitle.textContent = resolveTokens(c.title || "");
    dom.boardSubtitle.textContent = resolveTokens(c.subtitle || "");

    const iconKey = String(c.headerIcon || "plane").toLowerCase();
    if (dom.boardIcon) {
      if (iconKey === "none" || !HEADER_ICON_SVGS[iconKey]) {
        dom.boardIcon.hidden = true;
        dom.boardIcon.innerHTML = "";
      } else {
        dom.boardIcon.hidden = false;
        dom.boardIcon.innerHTML = HEADER_ICON_SVGS[iconKey];
      }
    }
  }

  function updateTileSizing() {
    const rows = Math.max(1, Number(state.config.rows) || 4);
    const cols = Math.max(1, Number(state.config.cols) || 16);
    const layout = computeLayout(state.config.preset, cols);
    const spacers = Math.max(0, layout.segments.length - 1);
    const effectiveCols = cols + spacers * 0.48;

    const vw = window.innerWidth || 1280;
    const vh = window.innerHeight || 720;

    // Proportional padding based on marginPct (or tighter when fillFrame is enabled)
    const marginPct = state.config.fillFrame
      ? 2.0
      : Math.max(1, Math.min(25, Number(state.config.marginPct) || 6));
    const padX = Math.max(20, vw * (marginPct / 100));
    const padY = Math.max(20, vh * (marginPct / 100));

    // Reserve extra room for board frame/padding on status & airport presets
    const framePad = state.config.preset === "minimal" ? 16 : Math.round(Math.min(vw, vh) * 0.055);
    const headerReserve = state.config.showHeader ? Math.round(Math.min(vw, vh) * 0.115) : 0;

    const availW = Math.max(160, vw - padX * 2 - framePad * 2);
    const availH = Math.max(100, vh - padY * 2 - framePad * 2 - headerReserve);

    const gapRatio = 0.14;
    const rowGapRatio = 0.18;
    const aspect = 1.44; // height / width

    const maxTileWByWidth = availW / (effectiveCols + Math.max(0, cols - 1) * gapRatio);
    const maxTileHByHeight = availH / (rows + Math.max(0, rows - 1) * rowGapRatio);
    const maxTileWByHeight = maxTileHByHeight / aspect;

    // Scale proportionally for 1080p, 1440p, and 4K (no low 72px cap!)
    const proportionalCap = Math.round(Math.min(vw, vh) * 0.34);
    const tileW = Math.max(
      10,
      Math.min(proportionalCap, Math.floor(Math.min(maxTileWByWidth, maxTileWByHeight)))
    );
    const tileH = Math.round(tileW * aspect);
    const tileGap = Math.max(2, Math.round(tileW * gapRatio));
    const rowGap = Math.max(4, Math.round(tileH * rowGapRatio));
    const fontSize = Math.max(8, Math.round(tileH * 0.64));
    const radius = Math.max(3, Math.round(tileW * 0.14));
    const boardPad = Math.max(12, Math.round(framePad * 0.72));
    const headerTitleSize = Math.max(14, Math.round(tileH * 0.44));
    const colHeaderSize = Math.max(9, Math.round(tileH * 0.22));
    const hingePinSize = Math.max(3, Math.round(tileW * 0.08));

    const root = document.documentElement;
    root.style.setProperty("--tile-w", `${tileW}px`);
    root.style.setProperty("--tile-h", `${tileH}px`);
    root.style.setProperty("--tile-gap", `${tileGap}px`);
    root.style.setProperty("--row-gap", `${rowGap}px`);
    root.style.setProperty("--font-size", `${fontSize}px`);
    root.style.setProperty("--tile-radius", `${radius}px`);
    root.style.setProperty("--board-pad", `${boardPad}px`);
    root.style.setProperty("--header-title-size", `${headerTitleSize}px`);
    root.style.setProperty("--col-header-size", `${colHeaderSize}px`);
    root.style.setProperty("--hinge-pin-size", `${hingePinSize}px`);
    root.style.setProperty("--stage-pad-x", `${Math.round(padX)}px`);
    root.style.setProperty("--stage-pad-y", `${Math.round(padY)}px`);

    // Resize column headers to match segments exactly
    const headerEls = dom.colHeaders.querySelectorAll(".column-header-cell");
    if (headerEls.length === layout.segments.length) {
      layout.segments.forEach((seg, idx) => {
        const segWidthPx = seg.width * tileW + Math.max(0, seg.width - 1) * tileGap;
        headerEls[idx].style.width = `${segWidthPx}px`;
        headerEls[idx].style.flex = `0 0 ${segWidthPx}px`;
      });
    }
  }

  function createTileElement(rowIdx, colIdx, kind, statusState) {
    const el = document.createElement("div");
    el.className = "tile";
    if (kind === "status" && statusState) {
      el.classList.add("status-tile", `status-${statusState}`);
    }

    const staticTop = document.createElement("div");
    staticTop.className = "half half-top";
    const staticTopGlyph = document.createElement("span");
    staticTopGlyph.className = "glyph";
    staticTop.appendChild(staticTopGlyph);

    const staticBottom = document.createElement("div");
    staticBottom.className = "half half-bottom";
    const staticBottomGlyph = document.createElement("span");
    staticBottomGlyph.className = "glyph";
    staticBottom.appendChild(staticBottomGlyph);

    const flapTop = document.createElement("div");
    flapTop.className = "half half-top flap-top";
    const flapTopGlyph = document.createElement("span");
    flapTopGlyph.className = "glyph";
    flapTop.appendChild(flapTopGlyph);

    const flapBottom = document.createElement("div");
    flapBottom.className = "half half-bottom flap-bottom";
    const flapBottomGlyph = document.createElement("span");
    flapBottomGlyph.className = "glyph";
    flapBottom.appendChild(flapBottomGlyph);

    const hinge = document.createElement("div");
    hinge.className = "hinge";

    el.appendChild(staticTop);
    el.appendChild(staticBottom);
    el.appendChild(flapTop);
    el.appendChild(flapBottom);
    el.appendChild(hinge);

    const tile = {
      el,
      rowIdx,
      colIdx,
      kind,
      statusState,
      current: " ",
      target: " ",
      timer: null,
      staticTopGlyph,
      staticBottomGlyph,
      flapTop,
      flapBottom,
      flapTopGlyph,
      flapBottomGlyph,
      setInstant(ch) {
        const safe = normalizeChar(ch);
        this.current = safe;
        this.target = safe;
        this.staticTopGlyph.textContent = safe;
        this.staticBottomGlyph.textContent = safe;
        this.flapTopGlyph.textContent = safe;
        this.flapBottomGlyph.textContent = safe;
        this.el.classList.remove("flipping");
      },
      setStatusState(newState) {
        this.el.classList.remove("status-tile", "status-ok", "status-warn", "status-alert");
        this.statusState = newState;
        if (this.kind === "status" && newState) {
          this.el.classList.add("status-tile", `status-${newState}`);
        }
      },
      cancel() {
        if (this.timer !== null) {
          clearTimeout(this.timer);
          this.timer = null;
        }
        this.el.classList.remove("flipping");
      },
    };

    tile.setInstant(" ");
    return tile;
  }

  function rebuildGrid() {
    state.cells.forEach((tile) => tile.cancel());
    state.cells = [];
    dom.grid.innerHTML = "";
    dom.colHeaders.innerHTML = "";

    const rows = Math.max(1, Number(state.config.rows) || 4);
    const cols = Math.max(1, Number(state.config.cols) || 16);
    const layout = computeLayout(state.config.preset, cols);
    state.gridCols = cols;

    // Column headers
    const headers = state.config.headers || [];
    if (headers.length > 0 && layout.segments.length > 1) {
      dom.colHeaders.hidden = false;
      layout.segments.forEach((seg, segIdx) => {
        const h = document.createElement("div");
        h.className = "column-header-cell";
        h.textContent = headers[segIdx] || "";
        dom.colHeaders.appendChild(h);
        if (segIdx < layout.segments.length - 1) {
          const sp = document.createElement("div");
          sp.className = "col-spacer";
          dom.colHeaders.appendChild(sp);
        }
      });
    } else {
      dom.colHeaders.hidden = true;
    }

    // Build rows and tiles
    for (let r = 0; r < rows; r++) {
      const rowEl = document.createElement("div");
      rowEl.className = "flap-row";

      let colCursor = 0;
      layout.segments.forEach((seg, segIdx) => {
        for (let i = 0; i < seg.width; i++) {
          const tile = createTileElement(
            r,
            colCursor,
            seg.kind,
            seg.kind === "status" ? "ok" : null
          );
          rowEl.appendChild(tile.el);
          state.cells.push(tile);
          colCursor += 1;
        }
        if (segIdx < layout.segments.length - 1) {
          const spacer = document.createElement("div");
          spacer.className = "col-spacer";
          rowEl.appendChild(spacer);
        }
      });

      dom.grid.appendChild(rowEl);
    }

    updateTileSizing();
  }

  function stepTileTo(tile, targetChar, delayMs, forceFlip) {
    tile.cancel();
    const goal = normalizeChar(targetChar);
    tile.target = goal;

    const drum = getDrum();
    const stepMs = Math.max(15, Number(state.config.flipSpeedMs) || 55);
    const halfMs = Math.max(8, Math.round(stepMs / 2));

    let curIdx = drum.indexOf(tile.current);
    if (curIdx === -1) curIdx = 0;
    const goalIdx = drum.indexOf(goal);

    if (curIdx === goalIdx && !forceFlip) {
      return;
    }

    const maxSteps = forceFlip && curIdx === goalIdx ? Math.min(8, drum.length) : drum.length;
    let stepsRemaining =
      curIdx === goalIdx
        ? maxSteps
        : (goalIdx - curIdx + drum.length) % drum.length;

    const runStep = () => {
      if (stepsRemaining <= 0) {
        tile.setInstant(goal);
        tile.timer = null;
        state.animatingCount = Math.max(0, state.animatingCount - 1);
        return;
      }

      const prevChar = drum[curIdx];
      curIdx = (curIdx + 1) % drum.length;
      const nextChar = drum[curIdx];
      stepsRemaining -= 1;

      tile.el.style.setProperty("--flap-top-ms", `${halfMs}ms`);
      tile.el.style.setProperty("--flap-bottom-ms", `${halfMs}ms`);

      tile.staticTopGlyph.textContent = nextChar;
      tile.staticBottomGlyph.textContent = prevChar;
      tile.flapTopGlyph.textContent = prevChar;
      tile.flapBottomGlyph.textContent = nextChar;

      tile.el.classList.remove("flipping");
      void tile.el.offsetWidth;
      tile.el.classList.add("flipping");

      tile.current = nextChar;

      tile.timer = setTimeout(() => {
        tile.staticBottomGlyph.textContent = nextChar;
        if (stepsRemaining > 0) {
          runStep();
        } else {
          tile.setInstant(goal);
          tile.timer = null;
          state.animatingCount = Math.max(0, state.animatingCount - 1);
        }
      }, stepMs);
    };

    state.animatingCount += 1;
    tile.timer = setTimeout(runStep, Math.max(0, delayMs));
  }

  function applyContent(animate, forceFlip, onlyChanged) {
    const rows = Math.max(1, Number(state.config.rows) || 4);
    const cols = Math.max(1, Number(state.config.cols) || 16);
    const layout = computeLayout(state.config.preset, cols);
    const stagger = Math.max(0, Number(state.config.staggerMs) || 24);
    const now = new Date();
    const truncatedOut = [];

    let cellCursor = 0;
    for (let r = 0; r < rows; r++) {
      const rowData = state.content[r] !== undefined ? state.content[r] : "";
      const rowCells = extractRowCells(rowData, layout, r, now, truncatedOut);

      for (let i = 0; i < rowCells.length; i++) {
        const tile = state.cells[cellCursor];
        if (!tile) break;
        const spec = rowCells[i];
        tile.setStatusState(spec.statusState);

        if (onlyChanged && tile.target === spec.ch && !forceFlip) {
          cellCursor += 1;
          continue;
        }

        if (animate) {
          const delay = onlyChanged ? 0 : r * Math.round(stagger * 1.4) + i * stagger;
          stepTileTo(tile, spec.ch, delay, forceFlip);
        } else {
          tile.cancel();
          tile.setInstant(spec.ch);
        }
        cellCursor += 1;
      }
    }

    state.truncatedItems = truncatedOut;
    if (animate && !onlyChanged) {
      state.lastFlipAt = Date.now();
    }
  }

  function setConfig(configJson) {
    const incoming =
      typeof configJson === "string" ? JSON.parse(configJson) : configJson || {};
    const prevRows = state.config.rows;
    const prevCols = state.config.cols;
    const prevPreset = state.config.preset;
    const prevHeaders = JSON.stringify(state.config.headers || []);

    Object.assign(state.config, incoming);
    applyThemeVariables();

    const headersChanged = JSON.stringify(state.config.headers || []) !== prevHeaders;
    if (
      prevRows !== state.config.rows ||
      prevCols !== state.config.cols ||
      prevPreset !== state.config.preset ||
      headersChanged ||
      state.cells.length === 0
    ) {
      rebuildGrid();
      applyContent(false, false, false);
    } else {
      updateTileSizing();
    }
  }

  function setContent(rowsArray, options) {
    const opts = options || {};
    state.content = Array.isArray(rowsArray) ? rowsArray : [];
    const animate = opts.animate !== false;
    const onlyChanged = opts.onlyChanged !== undefined ? Boolean(opts.onlyChanged) : false;
    applyContent(animate, false, onlyChanged);
    scheduleClockTimer();
  }

  function triggerFlip() {
    state.animatingCount = 0;
    applyContent(true, true, false);
  }

  function renderImmediate() {
    state.cells.forEach((tile) => tile.cancel());
    state.animatingCount = 0;
    applyContent(false, false, false);
  }

  function applyDeterministicFlap(tile, prevChar, nextChar, progress) {
    // progress in [0, 1): [0, 0.5) top flap falls, [0.5, 1) bottom flap lands
    tile.el.classList.remove("flipping");
    tile.staticTopGlyph.textContent = nextChar;
    tile.staticBottomGlyph.textContent = prevChar;
    tile.flapTopGlyph.textContent = prevChar;
    tile.flapBottomGlyph.textContent = nextChar;

    // Clear animations so inline transforms govern exact frame state
    tile.flapTop.style.animation = "none";
    tile.flapBottom.style.animation = "none";

    if (progress < 0.5) {
      const p = progress * 2.0; // 0 -> 1
      const eased = p * p; // ease-in
      const deg = -90 * eased;
      const bright = 1 - 0.55 * eased;
      tile.flapTop.style.transform = `rotateX(${deg.toFixed(2)}deg)`;
      tile.flapTop.style.filter = `brightness(${bright.toFixed(3)})`;
      tile.flapBottom.style.transform = "rotateX(90deg)";
      tile.flapBottom.style.filter = "brightness(1.32)";
      tile.staticBottomGlyph.textContent = prevChar;
    } else {
      const p = (progress - 0.5) * 2.0; // 0 -> 1
      const eased = 1 - (1 - p) * (1 - p); // ease-out
      const deg = 90 * (1 - eased);
      const bright = 1.32 - 0.32 * eased;
      tile.flapTop.style.transform = "rotateX(-90deg)";
      tile.flapTop.style.filter = "brightness(0.45)";
      tile.flapBottom.style.transform = `rotateX(${deg.toFixed(2)}deg)`;
      tile.flapBottom.style.filter = `brightness(${bright.toFixed(3)})`;
      tile.staticBottomGlyph.textContent = nextChar;
    }
  }

  function clearDeterministicFlap(tile, ch) {
    tile.flapTop.style.animation = "";
    tile.flapBottom.style.animation = "";
    tile.flapTop.style.transform = "";
    tile.flapTop.style.filter = "";
    tile.flapBottom.style.transform = "";
    tile.flapBottom.style.filter = "";
    tile.setInstant(ch);
  }

  function prepareExportAnimation(baseTimestampMs) {
    // Cancel live timers and precompute initial sweep plan from a short drum offset
    state.cells.forEach((tile) => tile.cancel());
    state.clockEnabled = false;
    if (state.clockTimer !== null) {
      clearInterval(state.clockTimer);
      state.clockTimer = null;
    }

    const drum = getDrum();
    const rows = Math.max(1, Number(state.config.rows) || 4);
    const cols = Math.max(1, Number(state.config.cols) || 16);
    const layout = computeLayout(state.config.preset, cols);
    const stagger = Math.max(0, Number(state.config.staggerMs) || 24);
    const stepMs = Math.max(15, Number(state.config.flipSpeedMs) || 55);
    const baseNow = new Date(baseTimestampMs || Date.now());
    const spinSteps = Math.min(6, Math.max(3, Math.floor(drum.length / 8)));

    const plan = [];
    let cellCursor = 0;
    for (let r = 0; r < rows; r++) {
      const rowData = state.content[r] !== undefined ? state.content[r] : "";
      const rowCells = extractRowCells(rowData, layout, r, baseNow, null);
      for (let i = 0; i < rowCells.length; i++) {
        const tile = state.cells[cellCursor];
        if (!tile) break;
        const spec = rowCells[i];
        const goalIdx = Math.max(0, drum.indexOf(spec.ch));
        const startIdx = (goalIdx - spinSteps + drum.length) % drum.length;
        const delayMs = r * Math.round(stagger * 1.4) + i * stagger;
        plan.push({
          tile,
          row: r,
          col: i,
          startIdx,
          goalIdx,
          steps: spinSteps,
          delayMs,
          stepMs,
          statusState: spec.statusState,
          prevChar: spec.ch,
          lastTickSec: Math.floor(baseNow.getTime() / 1000),
          tickFlipStartMs: null,
          tickFromChar: spec.ch,
          tickToChar: spec.ch,
        });
        tile.setStatusState(spec.statusState);
        cellCursor += 1;
      }
    }

    state.exportPlan = {
      baseTimestampMs: baseNow.getTime(),
      drum,
      layout,
      rows,
      cols,
      plan,
    };
  }

  function renderAtTime(elapsedMs, baseTimestampMs) {
    if (
      !state.exportPlan ||
      (baseTimestampMs && state.exportPlan.baseTimestampMs !== baseTimestampMs)
    ) {
      prepareExportAnimation(baseTimestampMs || Date.now());
    }

    const ep = state.exportPlan;
    const drum = ep.drum;
    const nowMs = ep.baseTimestampMs + Math.max(0, Number(elapsedMs) || 0);
    const nowDate = new Date(nowMs);
    const curSec = Math.floor(nowMs / 1000);

    // Resolve live clock tokens for this exact video timestamp
    let cellCursor = 0;
    for (let r = 0; r < ep.rows; r++) {
      const rowData = state.content[r] !== undefined ? state.content[r] : "";
      const rowCells = extractRowCells(rowData, ep.layout, r, nowDate, null);
      for (let i = 0; i < rowCells.length; i++) {
        const entry = ep.plan[cellCursor];
        if (!entry) break;
        const spec = rowCells[i];
        const sweepEndMs = entry.delayMs + entry.steps * entry.stepMs;

        if (elapsedMs < entry.delayMs) {
          // Waiting to start initial sweep
          clearDeterministicFlap(entry.tile, drum[entry.startIdx]);
        } else if (elapsedMs < sweepEndMs) {
          // Actively stepping through initial split-flap sweep
          const localMs = elapsedMs - entry.delayMs;
          const stepIndex = Math.min(
            entry.steps - 1,
            Math.floor(localMs / entry.stepMs)
          );
          const progress = (localMs - stepIndex * entry.stepMs) / entry.stepMs;
          const fromChar = drum[(entry.startIdx + stepIndex) % drum.length];
          const toChar = drum[(entry.startIdx + stepIndex + 1) % drum.length];
          applyDeterministicFlap(entry.tile, fromChar, toChar, progress);
          entry.prevChar = spec.ch;
          entry.lastTickSec = curSec;
        } else {
          // Initial sweep finished: check if a live clock token ticked to a new char
          if (spec.ch !== entry.prevChar && entry.lastTickSec !== curSec) {
            entry.tickFromChar = entry.prevChar;
            entry.tickToChar = spec.ch;
            entry.tickFlipStartMs = elapsedMs;
            entry.prevChar = spec.ch;
            entry.lastTickSec = curSec;
          }

          if (entry.tickFlipStartMs !== null) {
            const flipDur = Math.max(120, entry.stepMs * 2.4);
            const flipLocal = elapsedMs - entry.tickFlipStartMs;
            if (flipLocal < flipDur) {
              applyDeterministicFlap(
                entry.tile,
                entry.tickFromChar,
                entry.tickToChar,
                flipLocal / flipDur
              );
            } else {
              entry.tickFlipStartMs = null;
              clearDeterministicFlap(entry.tile, spec.ch);
            }
          } else {
            clearDeterministicFlap(entry.tile, spec.ch);
          }
        }
        cellCursor += 1;
      }
    }
  }

  function setClockEnabled(enabled) {
    state.clockEnabled = Boolean(enabled);
    scheduleClockTimer();
  }

  function getTruncatedItems() {
    return state.truncatedItems.slice();
  }

  function getState() {
    return {
      preset: state.config.preset,
      rows: state.config.rows,
      cols: state.config.cols,
      flipSpeedMs: state.config.flipSpeedMs,
      staggerMs: state.config.staggerMs,
      tileCount: state.cells.length,
      animatingCount: state.animatingCount,
      lastFlipAt: state.lastFlipAt,
      content: state.content,
      truncatedItems: state.truncatedItems,
      hasClockTokens: state.hasClockTokens,
      hasSecondTokens: state.hasSecondTokens,
    };
  }

  window.addEventListener("resize", () => {
    updateTileSizing();
  });

  window.ClackEngine = {
    setConfig,
    setContent,
    triggerFlip,
    renderImmediate,
    prepareExportAnimation,
    renderAtTime,
    setClockEnabled,
    getTruncatedItems,
    getState,
  };

  // Boot with clean default minimal view until host pushes config
  applyThemeVariables();
  rebuildGrid();
  setContent(["HELLO FEDORA", "SPLIT FLAP", "CLACK DISPLAY", "{DAY} {HH:MM:SS}"], {
    animate: false,
  });
})();
