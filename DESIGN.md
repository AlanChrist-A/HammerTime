# Design system

The look of the Hammer Time website, written down so every new page matches. The code lives in
[`web/src/index.css`](web/src/index.css) (colours, font, buttons) and [`web/src/components/ui.tsx`](web/src/components/ui.tsx) (page parts).

## Idea

A pit-wall timing screen at night: a **thin white track on pitch black**, cars as **team-coloured dots**, and numbers
that line up in columns. References: the OLED (pure black) mode of [f1-dash](https://f1-dash.com) and the track map of
[MultiViewer](https://multiviewer.app). No gradients, no glow, no purple or navy.

## Colour: the 60-30-10 rule

| Share | Colour | Where |
|---|---|---|
| 60% | `#000000` black, panels `#0b0b0b` (`bg-pit`), hairlines `#1c1c1c` (`border-line`) | Page ground, panels, row dividers |
| 30% | White and neutral greys (`neutral-100` to `neutral-600`) | Text, the track line, axes, chosen buttons |
| 10% | Hammer red `#e10600` (`hammer`) | The one main action per screen, the active nav link, start/finish line, fastest sector, highlighted numbers |

Team colours and Pirelli tyre colours are **data**, not decoration, so they sit outside the rule.

## Type

One family: **Archivo** (self-hosted, variable width). Headings use the `display` class (wide 112%, weight 800).
Small column names use `label` (uppercase, spaced). All digits are tabular (same width), so times line up. Monospace is
used only for SQL.

## Parts

| Part | Class / component | Rule |
|---|---|---|
| Button | `btn` | Hairline border; shrinks to 97% when pressed (120 ms, strong ease-out) |
| Chosen option | `btn btn-on` | White with black text |
| Main action | `btn btn-red` | At most one per screen |
| Page | `<Page title back tools>` | Wide heading, controls, "← Replay" link, hairline under it |
| Box | `<Panel>` | Bordered `bg-pit` box, 16 px padding |
| Headline number | `<Stat label value note>` | Label above, value large |
| Footnote | `<Note>` | Small grey text, at most 75 characters wide |
| Loading / error | `<Status error what>` | One line; errors in red |

## Motion

The race replay is the motion. Everything else is still, except button presses and the arrow on race rows.
"Reduce motion" in the operating system turns off transitions and stops the home page replay from auto-playing.

## Browser parts

Text selection is red, the keyboard focus ring is white, scrollbars and form controls are dark, the text cursor is red.
