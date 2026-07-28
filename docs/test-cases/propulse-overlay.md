# Test Cases: Propulsé par OpenWebUI overlay on mobile (Issue #226)

## Scope
CSS-only fix in `openweb-ui/static/static/custom.css` for the
`#chat-pane:has(> .flex.items-center.h-full)::after` watermark
("Propulsé par Open WebUI") overlapping prompt suggestions on mobile.

## Test scenarios

### TC-PROPULSE-001 — Mobile viewport: watermark below suggestions (happy path)
- **Precondition**: Page loaded on home view (chat input + prompt suggestions visible).
- **Setup**: Viewport width ≤ 767px (mobile breakpoint).
- **Expected**: "Propulsé par Open WebUI" renders BELOW the prompt suggestion chips,
  in normal document flow (not absolutely positioned, not overlapping).
- **Verify**: Watermark text is the last visible element in the chat pane; no overlap
  with suggestion chips or chat input.

### TC-PROPULSE-002 — Desktop viewport: watermark unchanged (regression)
- **Precondition**: Page loaded on home view.
- **Setup**: Viewport width ≥ 768px (desktop).
- **Expected**: Watermark stays absolutely positioned at `bottom: 0.75rem`, centered
  via `left: 50% + translateX(-50%)`, `z-index: 10`, opacity 0.45 — unchanged from
  current behavior.
- **Verify**: No visual regression on desktop home view.

### TC-PROPULSE-003 — Active chat (non-home): watermark absent
- **Precondition**: A conversation is open (messages visible, `#messages-container`
  present, `.flex.items-center.h-full` absent).
- **Setup**: Any viewport.
- **Expected**: `::after` is NOT generated (the `:has(> .flex.items-center.h-full)`
  selector does not match). No watermark under chat input.
- **Verify**: No "Propulsé par Open WebUI" text in active chat view.

### TC-PROPULSE-004 — Short content (no scroll): watermark at bottom of pane
- **Precondition**: Home view, mobile, content shorter than viewport.
- **Expected**: Watermark sits at the bottom of the chat pane (below suggestions),
  with `margin-top: auto` absorbing remaining space.
- **Verify**: Watermark is visible without scrolling, below suggestions.

### TC-PROPULSE-005 — Long content (scroll): watermark follows flow
- **Precondition**: Home view, mobile, content taller than viewport (many suggestions).
- **Expected**: Watermark follows normal flow at the end of content; scrolling reveals
  it at the bottom.
- **Verify**: Watermark is reachable by scrolling, not fixed/sticky over suggestions.

## Implementation note
The bug: on mobile, the "Propulsé par Open WebUI" watermark (`::after` on
`#chat-pane`) overlapped the prompt suggestions instead of sitting below them.
Two causes identified:

1. **z-index leak**: the desktop rule sets `z-index: 10` (needed for
   `position: absolute`). The pre-existing mobile media query reset `position`
   to `relative` but NOT `z-index`, so the watermark kept a stacking context on
   mobile and painted above the suggestions.
2. **No free space for `margin-top: auto`**: the global rule at custom.css line 1093
   (`html #chat-pane .flex.items-center.h-full { height: auto !important;
   min-height: 0 !important; }`) already neutralizes Tailwind `h-full` to
   `height: auto`, but leaves `flex-shrink: 1` + `min-height: 0`. On a short
   mobile viewport the wrapper can therefore shrink below its content size and
   consume the free space that `margin-top: auto` on the `::after` needs to push
   the watermark down.

Fix shipped (mobile media query, `max-width: 767px`):
- `#chat-pane:has(> .flex.items-center.h-full) > .flex.items-center.h-full { flex: 0 0 auto; }`
  — no grow, no shrink: the wrapper stays content-sized and leaves free space
  below for `margin-top: auto` on the `::after`.
- `#chat-pane:has(> .flex.items-center.h-full)::after { ...; z-index: auto; }`
  — resets the desktop `z-index: 10` leak so the watermark is in normal stacking.

Note: `height: auto` is NOT repeated in the mobile block because the global rule
at line 1093 already enforces it with `!important` (higher specificity wins).