# Mermaid FPV drone wiring diagram — syntax + wiring errors: fixture fix

> **Issue:** [ankaboot-source/m3llm#181](https://github.com/ankaboot-source/m3llm/issues/181)
> **Date:** 2026-07-25
> **Status:** Implementation spec — fix a defective Mermaid `graph TB` diagram of a 5" FPV drone wiring and save the corrected version as a tracked fixture under `docs/`.
> **Base branch:** `main`

---

## Problem

A generated Mermaid `graph TB` diagram of a 5" FPV drone wiring has three classes of defects. The diagram was produced by the `engineer` tool (or an LLM pass) and is wrong both syntactically (render-breaking) and electrically (the wiring does not match a real 5" FPV build). The issue asks for a corrected `.mmd` fixture committed under `docs/` so it renders correctly on GitHub and reflects real FPV wiring.

### Defect 1 — `title` placement (render-breaking)

The source declares `title` as the **last** line of the diagram:

```
    FC -->|"SmartAudio/IRC"| VTX
title 🔌 Schéma de câblage - Drone FPV 5 pouces
```

Mermaid requires the title to be declared at the **top** of the diagram. A bare `title <text>` line at the end is not valid Mermaid syntax — the parser either fails or silently ignores it. Verified locally: with `mmdc` 11.12.0, a bare `title <text>` line at the top throws `UnknownDiagramError: No diagram type detected`, and a bare `title: <text>` directive (no frontmatter) also fails to render. The only syntax that renders cleanly is the **YAML frontmatter** form:

```
---
title: 🔌 Schéma de câblage - Drone FPV 5 pouces
---
graph TB
    ...
```

This is the form GitHub's Mermaid renderer and `mmdc` ≥ 10.x both accept.

### Defect 2 — `FC -->|"Signal vidéo"| VTX` is electrically wrong

The flight controller does **not** produce the analog video signal. The FPV video comes from the camera (`CAM -->|"Vidéo (CVBS)"| VTX`, already correct in the source). The FC only sends control telemetry to the VTX (SmartAudio / IRC Tramp). The `FC -->|"Signal vidéo"| VTX` edge:

- duplicates the camera→VTX video path,
- contradicts it (implies the FC is the video source),
- and is electrically false.

It must be removed. The FC→VTX edge that should remain is `FC -->|"SmartAudio/IRC"| VTX` (telemetry/control), which is already present.

### Defect 3 — power rails originate from the battery instead of the PDB

The four power edges in the source all originate from `B` (the battery):

```
B -->|"+5V / GND"| FC
B -->|"VBAT + GND"| CAM
B -->|"VBAT + GND"| VTX
B -->|"+5V / GND"| RX
```

This is wrong. A 4S LiPo outputs **14.8–16.8 V** at the pack terminals — it does **not** output +5 V. In a real 5" FPV build:

- The **battery (B)** feeds the **PDB / ESC 4-en-1** via XT60 (this edge is already correct in the source).
- The **PDB** (with its BEC/5 V rail and raw VBAT pad) is what actually distributes power to the peripherals:
  - `+5V / GND` → FC (the FC is a 5 V device),
  - `+5V / GND` → RX (receivers are 5 V),
  - `VBAT + GND` → VTX (most VTX are VBAT-powered, 7–26 V),
  - `+5V / GND` **or** `VBAT + GND` → CAM (depends on the camera: 5 V cameras like Caddx Ratel/Rush, or VBAT cameras like RunCam Phoenix). The fixture picks `VBAT + GND` for CAM to match the source's intent and because VBAT-powered cameras are common on 5" builds; the spec notes the alternative.

So all four power edges must be re-originated from `PDB`, and the `B --> ...` power edges removed. The only `B -->` edge that stays is `B -->|XT60| PDB`.

---

## Goals

### Primary goal
Produce a corrected Mermaid diagram that (a) renders without error on GitHub and in `mmdc`, and (b) reflects real 5" FPV wiring, and commit it as a tracked fixture under `docs/` so it can be referenced, diffed, and regression-checked.

### In scope (this spec)
- One new fixture file: `docs/fpv-wiring-diagram.mmd` containing the corrected Mermaid `graph TB` diagram with YAML-frontmatter title.
- The diagram fixes all three defects above.
- Verify the fixture renders with `mmdc` (locally available: `mmdc` 11.12.0) before committing.

### Explicitly out of scope
- No runtime code changes (no plugin, no tool, no sync change). This is a documentation/fixture fix only.
- No change to the `engineer` tool's Mermaid generation logic. (A follow-up could teach `engineer` to emit the frontmatter title form, but that is not part of this issue.)
- No PDF/PNG export of the diagram — the `.mmd` source is the deliverable; GitHub renders it inline in markdown.
- No bilingual variant (the diagram is in French; the issue does not ask for a translation).

### Non-goals
- Re-architecting the diagram into a different Mermaid diagram type (sequence, class, etc.). The issue explicitly says `graph TB` and the corrected diagram stays `graph TB`.
- Adding a wiring legend / pinout table beyond what the node labels already convey.
- Covering non-5" FPV builds (micro drones, long-range 7" builds, etc.).

---

## Approach

### Decision
**Commit a single corrected `.mmd` fixture at `docs/fpv-wiring-diagram.mmd`, using the YAML-frontmatter title syntax.** No markdown wrapper needed — GitHub renders `.mmd` fenced blocks inside markdown, and a standalone `.mmd` is the cleanest fixture for diffing and `mmdc` validation.

Rationale: the issue explicitly suggests `docs/fpv-wiring-diagram.mmd` or a markdown doc embedding it. A standalone `.mmd` is preferable because (a) it can be validated directly with `mmdc -i`, (b) it diffs cleanly as a single-source file, (c) it can be embedded in any future markdown doc with a fenced block. A markdown wrapper would add an indirection layer with no benefit for a single diagram.

### Title syntax choice
Use the **YAML frontmatter** form, not the bare `title <text>` or `title: <text>` directive forms:

```
---
title: 🔌 Schéma de câblage - Drone FPV 5 pouces
---
graph TB
```

Verified locally with `mmdc` 11.12.0:
- ✅ Frontmatter `---\ntitle: ...\n---` → renders, title text appears in the SVG.
- ❌ Bare `title <text>` at top → `UnknownDiagramError: No diagram type detected`.
- ❌ Bare `title: <text>` directive (no frontmatter) → render error (puppeteer `$eval` failure).

GitHub's Mermaid renderer (mermaid ≥ 10.x) accepts the frontmatter form. This is the portable choice.

### Corrected diagram (the fixture content)

The corrected diagram keeps every node and subgraph from the source, fixes the three defects, and preserves all correct edges. The full corrected source:

```mermaid
---
title: 🔌 Schéma de câblage - Drone FPV 5 pouces
---
graph TB
    subgraph "⚡ ALIMENTATION (Power)"
        B[("🔋 Batterie LiPo 4S\n1300-1500mAh")] -->|XT60| PDB["🟦 PDU / ESC 4-en-1\n(Boitier d'alimentation)"]
    end

    subgraph "🧠 CONTRÔLEUR DE VOL (Flight Controller)"
        FC["🟩 Flight Controller\n(F4/F7 - Betaflight)"]
    end

    subgraph "🔧 MOTEURS (Motors)"
        M1["⚙️ Moteur 1\n(2207 - Avant Droit)"]
        M2["⚙️ Moteur 2\n(2207 - Arrière Gauche)"]
        M3["⚙️ Moteur 3\n(2207 - Avant Gauche)"]
        M4["⚙️ Moteur 4\n(2207 - Arrière Droit)"]
    end

    subgraph "📡 RÉCEPTEUR (RX)"
        RX["📻 Récepteur ELRS\n(ExpressLRS / FrSky)"]
    end

    subgraph "🎥 SYSTÈME FPV"
        CAM["📷 Caméra FPV\n(Caddx / RunCam)"]
        VTX["📡 VTX 5.8GHz\n(400-800mW)"]
        ANT["📶 Antenne\n(Lollipop/Pagoda)"]
    end

    PDB -->|"+5V / GND"| FC
    PDB -->|"VBAT + GND"| CAM
    PDB -->|"VBAT + GND"| VTX
    PDB -->|"+5V / GND"| RX

    FC -->|"Signal M1"| M1
    FC -->|"Signal M2"| M2
    FC -->|"Signal M3"| M3
    FC -->|"Signal M4"| M4

    PDB -->|"Puissance M1"| M1
    PDB -->|"Puissance M2"| M2
    PDB -->|"Puissance M3"| M3
    PDB -->|"Puissance M4"| M4

    RX -->|"UART TX/RX"| FC
    CAM -->|"Vidéo (CVBS)"| VTX
    VTX -->|"RF"| ANT

    FC -->|"SmartAudio/IRC"| VTX
```

### Edge-by-edge reconciliation (source → corrected)

| Edge | Source | Corrected | Reason |
|---|---|---|---|
| `B -->|XT60| PDB` | present | **kept** | Correct — battery feeds PDB via XT60. |
| `B -->|"+5V / GND"| FC` | present | **removed** (replaced by `PDB -->|"+5V / GND"| FC`) | Battery is 14.8–16.8 V, not 5 V. FC is a 5 V device fed by the PDB's BEC. |
| `B -->|"VBAT + GND"| CAM` | present | **removed** (replaced by `PDB -->|"VBAT + GND"| CAM`) | CAM power comes from the PDB VBAT pad (or 5 V pad for 5 V cameras). |
| `B -->|"VBAT + GND"| VTX` | present | **removed** (replaced by `PDB -->|"VBAT + GND"| VTX`) | VTX power comes from the PDB VBAT pad. |
| `B -->|"+5V / GND"| RX` | present | **removed** (replaced by `PDB -->|"+5V / GND"| RX`) | RX is a 5 V device fed by the PDB's BEC. |
| `FC -->|"Signal M1..M4"| M1..M4` | present | **kept** | Correct — FC sends ESC signal wires to motors (via the 4-in-1 ESC). |
| `PDB -->|"Puissance M1..M4"| M1..M4` | present | **kept** | Correct — the 4-in-1 ESC (in the PDB) drives motor power. |
| `RX -->|"UART TX/RX"| FC` | present | **kept** | Correct — RX talks to FC over UART. |
| `CAM -->|"Vidéo (CVBS)"| VTX` | present | **kept** | Correct — camera produces the analog video signal. |
| `VTX -->|"RF"| ANT` | present | **kept** | Correct — VTX feeds the antenna over RF. |
| `FC -->|"Signal vidéo"| VTX` | present | **removed** | Wrong — FC does not produce video. The camera does (CAM→VTX, already present). This edge duplicates and contradicts the camera path. |
| `FC -->|"SmartAudio/IRC"| VTX` | present | **kept** | Correct — FC sends VTX control/telemetry (SmartAudio / IRC Tramp) over a separate UART. |

### File placement
- Path: `docs/fpv-wiring-diagram.mmd`
- `docs/` is tracked in git (only `doc/` singular is gitignored per `.gitignore`). Confirmed: `git ls-files docs/` returns tracked files under `docs/superpowers/`.
- No `.gitignore` entry matches `docs/fpv-wiring-diagram.mmd`.

### Validation before commit
Run `mmdc` locally to confirm the fixture renders without error:

```bash
mmdc -i docs/fpv-wiring-diagram.mmd -o /tmp/fpv-wiring-diagram.svg
# expect: "Generating single mermaid chart" + exit 0 + non-empty SVG
```

This was already verified during spec preparation against the exact corrected source above (`mmdc` 11.12.0 → 39 KB SVG, title text present, exit 0).

---

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| GitHub's Mermaid renderer version differs from local `mmdc` 11.12.0 and rejects the frontmatter title | Low | Medium | The frontmatter `---\ntitle: ...\n---` form is supported by mermaid ≥ 10.x, which GitHub uses. If GitHub fails to render, fall back to a markdown doc with a fenced ```mermaid block (no frontmatter, title as a markdown heading above the block). Low risk — frontmatter is the documented Mermaid title syntax. |
| The `+5V / GND` edge label with a leading `+` confuses the Mermaid parser | Low | Low | Already mitigated: the corrected source quotes the label (`PDB -->|"+5V / GND"| FC`). Verified rendering with `mmdc`. |
| A reader misreads `PDB -->|"VBAT + GND"| CAM` as "all cameras are VBAT-powered" | Medium | Low | The spec notes the alternative (5 V cameras exist). The fixture picks VBAT to match the source's intent and common 5" practice. A comment in the fixture could note this, but Mermaid has no inline comment syntax inside edges; the spec documents it instead. |
| The diagram is a fixture only and the `engineer` tool keeps generating the defective form | Medium | Low | Out of scope for this issue. A follow-up issue could teach `engineer` to emit the frontmatter title and the PDB-originated power rails. This spec does not touch `engineer`. |
| `mmdc` is not installed in CI / on the reviewer's machine | Low | Low | The fixture is validated locally before commit. GitHub's native Mermaid rendering is the primary render target; `mmdc` is a secondary pre-commit check. The spec's acceptance criteria allow "at minimum ensure the Mermaid syntax is valid" if `mmdc` is unavailable. |

---

## Validation

### Acceptance criteria (from the issue)
- [ ] A corrected `.mmd` file is added under `docs/` in this repo (`docs/fpv-wiring-diagram.mmd`).
- [ ] The corrected diagram renders without error in `mmdc` and on GitHub.
- [ ] `title` is at the top (YAML frontmatter form).
- [ ] The `FC -->|"Signal vidéo"| VTX` edge is removed.
- [ ] All four power edges originate from `PDB` (not `B`), with correct voltages (`+5V` for FC/RX, `VBAT` for VTX, `VBAT` for CAM).
- [ ] Motor signal edges (`FC -->|"Signal M1..M4"| M1..M4`) and motor power edges (`PDB -->|"Puissance M1..M4"| M1..M4`) are preserved.
- [ ] `RX -->|"UART TX/RX"| FC`, `CAM -->|"Vidéo (CVBS)"| VTX`, `VTX -->|"RF"| ANT`, `FC -->|"SmartAudio/IRC"| VTX` are preserved.

### Pre-commit verification (mechanical)
```bash
# 1. Renders without error
mmdc -i docs/fpv-wiring-diagram.mmd -o /tmp/fpv-wiring-diagram.svg

# 2. title at top (frontmatter)
head -3 docs/fpv-wiring-diagram.mmd
# expect:
# ---
# title: 🔌 Schéma de câblage - Drone FPV 5 pouces
# ---

# 3. no "Signal vidéo" edge from FC
grep -c 'FC -->|"Signal vidéo"| VTX' docs/fpv-wiring-diagram.mmd   # expect: 0

# 4. no power edges from B (only XT60)
grep -c '^    B -->|"+5V\|^    B -->|"VBAT\|^    B -->|+5V' docs/fpv-wiring-diagram.mmd   # expect: 0
grep -c '^    B -->|XT60| PDB' docs/fpv-wiring-diagram.mmd   # expect: 1

# 5. four power edges from PDB with correct voltages
grep -c '^    PDB -->|"+5V / GND"| FC'  docs/fpv-wiring-diagram.mmd   # expect: 1
grep -c '^    PDB -->|"VBAT + GND"| VTX' docs/fpv-wiring-diagram.mmd  # expect: 1
grep -c '^    PDB -->|"+5V / GND"| RX'  docs/fpv-wiring-diagram.mmd   # expect: 1
grep -c '^    PDB -->|"VBAT + GND"| CAM' docs/fpv-wiring-diagram.mmd  # expect: 1

# 6. motor signal + power edges preserved
grep -c '^    FC -->|"Signal M'   docs/fpv-wiring-diagram.mmd   # expect: 4
grep -c '^    PDB -->|"Puissance M' docs/fpv-wiring-diagram.mmd  # expect: 4

# 7. preserved control/video/RF edges
grep -c '^    RX -->|"UART TX/RX"| FC'      docs/fpv-wiring-diagram.mmd  # expect: 1
grep -c '^    CAM -->|"Vidéo (CVBS)"| VTX'  docs/fpv-wiring-diagram.mmd  # expect: 1
grep -c '^    VTX -->|"RF"| ANT'            docs/fpv-wiring-diagram.mmd  # expect: 1
grep -c '^    FC -->|"SmartAudio/IRC"| VTX' docs/fpv-wiring-diagram.mmd  # expect: 1
```

### Post-deploy check
None. This is a docs-only fixture; no deploy is triggered (the `docs/` path is not in any `paths:` filter of the deploy workflows per AGENTS.md § CI/CD). No browser E2E test is required — there is no user-facing feature change, no plugin, no sync, no model behavior change.

---

## References

- Issue: https://github.com/ankaboot-source/m3llm/issues/181
- Mermaid diagram directives (title / frontmatter): https://mermaid.js.org/syntax/directive.html
- `mmdc` (Mermaid CLI): https://github.com/mermaid-js/mermaid-cli
- Local validation: `mmdc` 11.12.0 at `/home/badreddine/.npm-global/bin/mmdc`
- Closest existing spec in this repo: `specs/2026-07-24-146-engineer-tool-2d-dimensioned.md` (style reference)
- Gitignore rule: `doc/` (singular) is gitignored; `docs/` (plural) is tracked — confirmed via `git ls-files docs/`