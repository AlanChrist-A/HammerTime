---
name: Hammer Time
description: An unofficial F1 race-day programme, printed in white ink on black card, whose fold-out circuit map plays the race.
colors:
  ink: "#f4f1ea"
  hammer: "#e10600"
  hammer-ink: "#ff4136"
  card: "#000000"
  rule: "#2f2d29"
  ink-200: "#e2ded4"
  ink-300: "#c9c4b8"
  ink-400: "#aaa599"
  ink-500: "#8d887d"
  ink-600: "#6b675e"
  ink-700: "#4a4741"
  ink-900: "#1c1b18"
  ink-950: "#100f0d"
  fold-panel: "#070706"
typography:
  display:
    fontFamily: "Big Shoulders Variable, Geist Variable, sans-serif"
    fontSize: "6rem"
    fontWeight: 800
    lineHeight: 0.88
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Big Shoulders Variable, Geist Variable, sans-serif"
    fontSize: "3.75rem"
    fontWeight: 800
    lineHeight: 0.88
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Big Shoulders Variable, Geist Variable, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 800
    lineHeight: 1
  body:
    fontFamily: "Geist Variable, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.625
    fontFeature: "tnum"
  label:
    fontFamily: "Geist Variable, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 500
    letterSpacing: "0.14em"
rounded:
  none: "0px"
  dot: "9999px"
spacing:
  row: "7px"
  gutter-sm: "20px"
  gutter-lg: "40px"
  section: "96px"
components:
  button:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink-200}"
    rounded: "{rounded.none}"
    padding: "6px 12px"
  button-hover:
    textColor: "{colors.ink}"
  button-on:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.card}"
    rounded: "{rounded.none}"
  button-red:
    backgroundColor: "{colors.hammer}"
    textColor: "#ffffff"
    typography: "{typography.title}"
    rounded: "{rounded.none}"
    padding: "12px 24px"
  input:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "6px 8px"
  team-dot:
    rounded: "{rounded.dot}"
    size: "10px"
---

# Design System: Hammer Time

## Overview

**Creative North Star: "The Race-Day Programme"**

The whole site is one printed race programme: warm white ink on black card, with one spot of red. You read it like paper. Lines (rules) split the page, not boxes. Headlines are tall, narrow capitals. Numbers sit in straight columns. The circuit map is a fold-out page with two creases, and it opens from the middle when a race loads. That map plays the race; it is the proof that the data is real.

The page is dense but calm. There are no cards, no rounded panels and no shadows. Depth comes only from the fold: the two outer panels of the map are a shade lighter than the middle one, like folded card. Team colours and tyre colours are data, not decoration, so they only appear as small dots and marks.

The site must not look like a generic dashboard (panels, pills, a timing table in a box), and must not look like gamer racing art (glows, gradients, speed lines, neon). It must not copy official F1 branding.

**Key Characteristics:**
- White ink on pure black card, one spot red.
- Rules instead of boxes: a 2px ink rule under every heading, 1px faint rules between rows.
- A masthead with a double rule (2px, a 3px gap, then 1px).
- Big Shoulders capitals for headlines and huge car numbers; Geist with even-width digits for everything else.
- Dashed underline means "estimated"; solid means "measured".
- A fold-out three-panel circuit map that unfolds from the centre.
- A small sideways page number ("P. 02") in the right margin on large screens.
- The favicon: a condensed white "H" on black whose crossbar is the red start line, with a double rule at its foot.

## Colors

One warm white ink, a family of thinned-ink greys, black card, and a single spot red.

### Primary
- **Spot Red** (hammer): the one main action on a page ("Watch this race", Play/Pause), the red start line on the map and in the favicon, the active nav underline, text selection, the slider and text cursor.
- **Readable Red** (hammer-ink): the same red, lighter, for small red text such as error lines. Spot red is too dark for small text on black.

### Neutral
- **Warm White Ink** (ink): all main text, headline capitals, every heavy rule, the track line on the map.
- **Thinned Ink greys** (ink-200 to ink-950): warm greys, like ink watered down. ink-300 for body paragraphs, ink-400 for secondary text and quiet links, ink-500 for labels, notes and corner numbers, ink-600 for the dashed "estimate" underline and chevrons, ink-700 for button outlines, ink-900/950 for the hover wash and the flag strip under the slider.
- **Faint Rule** (rule): the thin lines between rows and the map's creases.
- **Black Card** (card): the page background everywhere.
- **Folded Panel** (fold-panel): the two outer panels of the fold-out map, a shade lighter than black.

### Named Rules
**The One Spot Rule.** Red is the only colour of the programme itself. Use it for one main action per screen, the start line and the "you are here" marks. Never for decoration, never as a big fill.

**The Data Colour Rule.** Team and tyre colours belong to the data. They appear only as dots, tyre marks and flag strips, never as backgrounds, borders or headings.

**The Warm Grey Rule.** Every grey is from the warm ink family. Never use a cold or blue grey; it breaks the "ink on card" feel.

## Typography

**Display Font:** Big Shoulders Variable (falls back to Geist Variable, then sans-serif)
**Body Font:** Geist Variable (falls back to system-ui)

**Character:** Tall, heavy, narrow capitals shout like a programme cover; a clean modern sans with even-width digits keeps the timing tables tidy. Both fonts are self-hosted (no Google request).

### Hierarchy
- **Display** (800, 6rem to 8rem and up, line-height 0.88, uppercase): the race clock on the replay, and the circuit name set sideways down the left edge of the home page (sized to fit the height).
- **Headline** (800, 3rem to 4.5rem, line-height 0.88, uppercase): page titles and section headings ("The 2026 season", "How it is made").
- **Title** (800, 1.5rem to 1.9rem, uppercase): car numbers in the running order, winner codes, round numbers in the tabs, the wordmark, the red main button.
- **Body** (400, 15px, line-height 1.625): standfirst and explanation paragraphs, kept to about 52 to 60 characters wide. Small notes are 12px and at most 75 characters wide.
- **Label** (500, 11px, letter-spacing 0.14em, uppercase, ink-500): column heads, field names, the race issue line, the page number (letter-spacing 0.2em).

### Named Rules
**The Even Digits Rule.** All text uses tabular figures (every digit the same width), so times, gaps and positions line up in columns.

**The Huge Number Rule.** Car numbers are set in display capitals, bigger than the driver code, like an entry list. The number is the identity; the dot is the team.

**The Caps Only For Display Rule.** Big Shoulders is always uppercase and always heavy (800). Never set paragraphs or table cells in it.

## Layout

Content sits in one column up to 1440px wide, with 20px side padding on phones and 40px on large screens. The masthead stays stuck to the top on solid black.

Home on large screens is three columns: the circuit name set sideways at poster size, the fold-out map in the middle, and a 300px running order on the right. The name is sized from its real printed width and the screen height, so it is as big as possible and all of it shows without scrolling. "Watch this race" is printed in an empty corner of the map (below the map when the circuit fills every corner). Under it, a full-width row of season and round tabs. Sections further down the page are spaced far apart (96px). Driver names sit straight out from the track beside their dot and glide round corners; they never blink or jump. In a tight pack a name moves to a second row, tied to its dot by a thin line. The replay page fits its first screen: under the race header, the left column holds the message and commentary line, the analysis tabs, the map (sized to the height that is left) and the controls in one row; the 400px timing column on the right starts level with the message line and may run past the bottom. The key moments come below the controls. On phones everything stacks in one column, wide tables and charts scroll sideways inside their own block, the circuit name lies flat, the analysis tabs scroll sideways, and the page number in the margin is hidden.

Rows in lists and tables are tight (about 7px above and below) and split by faint rules. Pages read top to bottom: heading, heavy rule, content.

## Elevation & Depth

The programme is flat paper. There are no shadows anywhere. Depth is shown only by the fold: the map's outer panels are a shade lighter than the centre, and two faint creases (1px lines that fade out at the top and bottom) mark the folds. Hovering a list row adds a very faint warm wash (ink-950), not a lift.

### Named Rules
**The Flat Card Rule.** Nothing floats. If something needs to stand apart, put a rule above it, not a shadow or a box.

## Shapes

Every corner is square: buttons, tabs, fields, the map, the flag badge. The only round shapes are data marks: team dots (about 10px) and the car dots on the map. Lines do the work boxes would do: a 2px ink rule under every heading and over every section, a 1px faint rule between rows, and a 1px ink rule (60% strength) above each ruled block.

### Named Rules
**The Rules Not Boxes Rule.** A group of things gets a rule above it, never a border around it. A full outline is allowed only for buttons and form fields (they are printed tabs).

**The Dashed Means Estimated Rule.** A dashed underline (ink-600, 4px below the letters) marks any value that is estimated, such as gaps and car places. Measured values are never dashed. Every page with estimates keeps a short note saying so.

## Components

### Buttons
Printed tabs with square corners. Pressing one shrinks it a little (to 97%), which feels physical.
- **Shape:** square corners (0px), 1px outline in ink-700.
- **Normal:** black card, ink-200 text, 13px medium, 6px by 12px padding.
- **Hover / Focus:** the outline and text turn full white ink (160ms). Keyboard focus shows a 2px white-ink outline, 2px clear of the edge.
- **Chosen (on):** printed solid: white ink fill, black text. Used for the active speed, season and round.
- **Main action (red):** spot red fill, white text, Big Shoulders capitals at about 1.05rem, 12px by 24px padding. One per screen. Hover goes a touch brighter (#f21a12).

### Inputs / Fields
- **Style:** black card, 1px ink-700 outline, square corners, white ink text.
- **Caret and slider:** spot red text cursor and slider.
- **Focus:** the shared 2px white-ink focus outline.

### Navigation
The masthead: the wordmark "Hammer·Time" in display caps with a red middle dot, then four links in 13px uppercase with wide letter-spacing. Links are ink-400 and turn white on hover; the open page is white with a 2px red underline. Under it sits the double rule. On phones the links drop to a second row.

### Season and round tabs
A row of buttons under a 2px rule: one per season, then one per round showing the round number in display caps and the 3-letter circuit name. The chosen round is printed solid. This is how you move around the programme: by handling its tabs.

### Running order (entry list)
Under a label heading and a 2px rule: position (small, ink-500), car number (huge display caps), team dot, driver code (semibold), and the gap on the right (dashed, because it is estimated). Rows are split by faint rules. A stopped car fades to 40%.

### Race index
A three-tier listing per race: the winner (team dot and code in display caps), then the Grand Prix name and place, then one small stat (laps and date). A thin chevron on the right slides right and turns red on hover. Races with no data fade to 40%.

### Fold-out circuit map (signature)
The circuit is a single 2.25px white-ink line on black card, with small corner numbers in ink-500 and a red start line. Cars are team-coloured dots ringed in black, with their driver code beside them. The map sits on three panels with two creases. When a race loads, it unfolds from the centre panel outward (1100ms, strong ease-out). With "reduce motion" switched on, it simply appears open.

### Race header (replay)
Left to right over the 2px ink rule: the Grand Prix with its year (h1, the largest), the leader's lap ("Lap 56 / 58", the total in ink-500), then the race clock in fixed-width figures. On large screens the three always share one line, whatever the lap number. Below 1024px the name takes its own line and lap and clock sit under it. The replay always starts at 1x.

### Key moments
The line right under the race header says what just happened, in one normal sentence that starts with its lap, next to the race control message. It wipes in like a race control strip and is white for 12 real seconds at any speed (24 for a famous story), then turns ink-400 and stays until the next one. Its space is always kept. Under the map is the same list, newest first: lap number, sentence, and a source link for famous stories. Clicking a row jumps there. Moments still to come are hidden until "Show the whole race" is pressed, so the list never gives the ending away.

### Safety car and race control message
The safety car is a yellow dot (#fdc700) with a yellow ring, named "SC", drawn just ahead of the leader. The ring is its lights: it goes out when the car is called in. A virtual safety car has no dot, because no car is on track. The message ("Safety car deployed", "Safety car in this lap", "Virtual safety car deployed", "Virtual safety car ending", "Red flag") is a solid strip in display caps right under the race header: black on yellow, or white on red. It wipes in from the left (320ms) and its space is always kept, so nothing jumps. This is the one flag colour used as a fill, and only while the flag is out.

### Other flags
- **Yellow:** the stretch of track under the flag turns yellow (5px, 8px for a double yellow) and the message names the turns, e.g. "Yellow flag: Turns 3-4". Where race control's sectors cannot be placed on our map, the message gives the sector number and nothing is drawn.
- **Blue:** a small square-cornered blue flag (#3b82f6) beside the driver in the running order and a blue ring round their dot, for 15 race seconds. Black and white works the same way, without the ring.
- **Restart and finish:** black on white: "Race restart: standing start", "Race restart: rolling start", "Chequered flag".
- One message at a time. The order is: chequered, red, safety car, virtual safety car, restart, double yellow, yellow.

### Chart notes (exact values)
Pointing at any chart shows a 1px ink-400 guide line, a white-ringed dot on each line, and a small black note with a 1px ink outline and the exact numbers. This is the one element allowed to sit on top of the page, because it is only there while you point. It has no shadow, and it also works by touch and with the arrow keys.

### 404 page
"404" at poster size with a spot-red zero, the heading "Did not finish", and the real pages as ruled rows. Its folio is "P. 404".

### Folio (page number)
"P. 01" to "P. 14", small, ink-400, set sideways in the right margin, fixed near the bottom. Large screens only. Each page has its own number in reading order.

## Do's and Don'ts

### Do:
- **Do** put a 2px white-ink rule under every page title and over every big section.
- **Do** use spot red (hammer) for one main action per screen, and readable red (hammer-ink) for any small red text.
- **Do** set car numbers, race clocks and headlines in Big Shoulders capitals at weight 800.
- **Do** give every estimated number a dashed underline, and keep the "estimated from lap timing" note nearby.
- **Do** use the warm ink greys from index.css (Tailwind's neutral names are already warm there).
- **Do** let the map unfold from the centre on load, and show it already open when motion is reduced.
- **Do** give each new page a number in the folio list.

### Don't:
- **Don't** use cards, rounded panels, borders around groups, or shadows.
- **Don't** use glows, gradients (other than the fold panels and creases), speed lines or neon.
- **Don't** use team or tyre colours for anything but data marks.
- **Don't** round any corner except data dots.
- **Don't** add a second accent colour or a cold grey.
- **Don't** load fonts or scripts from outside hosts; fonts are self-hosted.
- **Don't** copy official F1 or F1 TV logos, fonts or styling.
