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
The bug: on mobile, the sibling `div.flex.items-center.h-full` has `height: 100%`,
consuming all vertical space inside `#chat-pane` (flex column). The `::after` with
`margin-top: auto` therefore resolves to 0 (no free space), so the watermark does
not get pushed below — combined with the desktop `z-index: 10` leaking, it overlays
the suggestions.

Fix approach: on mobile, ensure the watermark is in normal flow BELOW the
`.flex.items-center.h-full` wrapper. Options:
1. Reduce the wrapper height so `margin-top: auto` has space — risky, changes layout.
2. Make the `::after` a real flex item that follows the wrapper by giving the wrapper
   `flex: 0 0 auto` (not `h-full`) on mobile, so free space exists for `margin-top: auto`.
3. Position the watermark with `position: relative` + explicit `margin-top` after the
   wrapper, and ensure the wrapper does not consume 100% height on mobile.

Chosen: Option 2/3 hybrid — on mobile, override the wrapper's `h-full` to
`min-height: 100%` (fill available but allow growth) and keep `::after` as a flex
item with `margin-top: auto`. This guarantees the watermark sits below the wrapper
in flow with free space to push it down.