# Design system

The rules for the web page in `web/`. Read this before changing its look, layout or wording.

`web/src/styles.css` is the source of truth. When a token changes there, update the tables here in
the same change.

## Direction

- **Product.** Ranks a pile of resumes against one job description, by exact words and by meaning
- **Character.** Tactile, exact, unhurried
- **World.** Printed resumes laid out on a desk
- **Moment.** The stage, where sheets of paper stand at a distance set by their score. It is the only
  rich, bright thing on the page, so everything around it stays quiet
- **Signature.** The distance rule on the stage floor, marked from 1.00 to 0.00. It is not used
  anywhere else as decoration

## Themes

The control at the top right offers System, Light and Dark. System is the default and follows the
operating system. A choice is kept in `localStorage` under `theme`.

- A chosen theme is `data-theme` on `<html>`, which sets `color-scheme`. System has no attribute.
- Every color that differs between themes is one `light-dark(light, dark)` token. Do not write
  `prefers-color-scheme` or `[data-theme]` rules for single elements.
- A script in `web/index.html` sets the theme before the page is drawn. `web/src/theme.js` does the
  rest and uses the same storage key.
- The two `theme-color` values in `web/index.html` repeat `--background`. Change them together.

Check every visual change in both themes.

## Color

Use tokens only, never a color value inside a rule.

### Interface

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--background` | `#fafafa` | `#141415` | Page |
| `--surface` | `#ffffff` | `#19191b` | Text field, undo bar, empty sheet |
| `--raised` | `#f0f0f1` | `#232325` | Secondary button, selected option, highlighted row |
| `--pressed` | `#e4e4e6` | `#2e2e31` | Hover on a raised button |
| `--text` | `#171717` | `#ededed` | Main text |
| `--muted-text` | `#5c5c60` | `#a1a1a6` | Supporting text, icons that are not selected |
| `--hairline` | `rgb(23 23 23 / 0.1)` | `rgb(237 237 237 / 0.1)` | Row lines, quiet borders |
| `--control-border` | `#86868b` | `#707076` | Text field, selected option, score line |
| `--placeholder` | `#e2e2e4` | `#2e2e31` | Bars shown while ranking |
| `--primary` | `#171717` | `#ededed` | Main button |
| `--primary-hover` | `#38383b` | `#ffffff` | Main button, hover |
| `--primary-pressed` | `#4a4a4e` | `#d2d2d5` | Main button, pressed |
| `--on-primary` | `#ffffff` | `#171717` | Text on the main button |
| `--focus` | `var(--text)` | `var(--text)` | Focus ring, drop target |
| `--error` | `#c62828` | `#f2a09b` | Error text and borders |

### Meaning

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--keyword` | `#c2680a` | `#f59e0b` | Keyword scores, always with a square |
| `--meaning` | `#2563eb` | `#60a5fa` | Meaning scores, always with a circle |

These are the only two hues besides the error color. Amber and blue never appear on buttons, links or
decoration. The shape repeats what the color says, so use the `Mark` component and not a color alone.

### Stage

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--room` | `#e9e9ea` | `#0f0f10` | Space behind the sheets |
| `--floor-far` | `#dfdfe0` | `#18181a` | Floor at the back |
| `--floor-near` | `#f3f3f3` | `#242426` | Floor at the front |
| `--rule` | `#a9a9ad` | `#4b4b50` | Lines of the distance rule |
| `--rule-text` | `#58585c` | `#a1a1a6` | Its numbers and the caption |
| `--paper` | `#fffefa` | `#efe9de` | Sheets |
| `--ink` | `#1f1b16` | `#1f1b16` | File name on a sheet |
| `--muted-ink` | `#5e554a` | `#5e554a` | Resume text on a sheet |
| `--paper-edge` | `rgb(31 27 22 / 0.22)` | `rgb(31 27 22 / 0.22)` | Edge that keeps crowded sheets apart |
| `--shadow` | `rgb(23 23 23 / 0.24)` | `rgb(0 0 0 / 0.7)` | Shadow of a sheet on the floor |

Warm colors belong to paper. The interface around it stays neutral grey.

## Type

Instrument Sans for the interface. Newsreader only on the paper sheets.

| Token | Value | Use |
| --- | --- | --- |
| `--caption` | `0.75rem` | Numbers of the distance rule |
| `--small` | `0.875rem` | Details in a row, column names, options, notes |
| `--body` | `1rem` | Text, buttons, file names, page name |
| `--figure` | `1.25rem` | Score of a row |
| `--title` | `1.5rem` | Heading of the resume list |
| `--medium` | `500` | Headings, buttons, scores |
| `--strong` | `600` | Page name and field label only |

Size and color show importance, not weight. No italics, uppercase labels or letter spacing. Numbers
that line up or change use `font-variant-numeric: tabular-nums`. Text on the sheets scales with the
sheet and has no token.

## Space and shape

| Token | Value | Use |
| --- | --- | --- |
| `--space-1` | `0.25rem` | Inside a group of options |
| `--space-2` | `0.5rem` | Icon to label, neighboring buttons |
| `--space-3` | `0.75rem` | Row padding, columns of a row |
| `--space-4` | `1rem` | Field padding, page edge on phones |
| `--space-6` | `1.5rem` | Between groups |
| `--space-8` | `2rem` | Between columns, page edge |
| `--radius` | `0.5rem` | Buttons, text field, messages |
| `--panel-radius` | `1rem` | Stage, undo bar |
| `--target` | `2.75rem` | Smallest height of anything that can be pressed |

An outer corner is the inner corner plus the padding between them, as in `.segments`. Paper keeps
nearly sharp 2px corners.

Areas are separated by space and hairlines, not by boxes. Only the text field and the stage have a
surface of their own.

## Depth and motion

| Token | Value | Use |
| --- | --- | --- |
| `--float-shadow` | `0 8px 24px light-dark(rgb(0 0 0 / 0.12), rgb(0 0 0 / 0.5))` | Things that float over the page, now only the undo bar |
| `--ease` | `cubic-bezier(0.22, 1, 0.36, 1)` | All movement |
| `--fast` | `150ms var(--ease)` | Hover, press, lifting a sheet |
| `--move-time` | `500ms` | Duration for view transitions |
| `--move` | `var(--move-time) var(--ease)` | Sheets and rows moving to a new place |

Movement explains a change of order or answers a press. Animate `transform` and `opacity`; small
controls may also change color. Only the loading spinner and placeholder bars loop. With reduced
motion, everything changes at once.

## Layout

| Width | Layout |
| --- | --- |
| Below 60rem | One column: job description, list heading, stage, list |
| From 60rem | Job description beside the stage and list |
| From 86rem | Job description, stage and list side by side |

The page is at most 104rem wide. From 60rem the job description stays in view while the list scrolls,
and from 86rem the stage does too.

## Stage

- **Distance is the score** in the chosen order, limited to 0 to 1. `web/src/stage.js` holds the
  formula, shared by the sheets and the rule. Never move a sheet closer for any other reason.
- **Before a ranking** all sheets stand at one distance and the rule has no numbers, because no order
  exists yet.
- **The best sheet stands front right.** The others step back to the left, so the start of each name
  stays visible.
- **Sheets show real content only.** TXT files show their first lines. PDF and DOCX files show their
  name and type, because the browser cannot read their text. Do not fill sheets with sample text.
- **Files that cannot be ranked** are in the list with a reason, and not on the stage.
- **The stage is `aria-hidden`.** Everything it shows must also be in the list.
- Sheets are drawn in the order of the files. Changing their order in the page would cut off their
  movement.

## Components

| Component | Rules |
| --- | --- |
| Main button, `.primary` | One per view: Choose files, or Rank resumes |
| Secondary button, `.secondary` | Everything else with a text label |
| Options, `.segments` | Two or more choices where one is active, marked with `aria-pressed`, a raised surface and a border. Used for the order and the theme |
| Icon | 16px line icon with a 1.5 stroke in the text color. An icon without text needs `aria-label` and `title` |
| Row | Position, name, details, scale, score, remove. Pointing at a row or focusing it lifts its sheet, and pointing at a sheet highlights its row |
| Undo bar, `.undo` | Appears after a removal and floats at the bottom, so nothing else moves |
| Error, `.error-box` and `.field-error` | Says what happened and what to do, next to where it happened |

Every control has hover, pressed and focus states. While ranking, the button uses `aria-disabled` and
not `disabled`, which would drop keyboard focus.

## Writing

- Plain words and sentence case. No exclamation marks, greetings or marketing words
- Buttons name the action: "Rank 5 resumes", "Remove all"
- Labels, headings and captions have no period. Full sentences in messages and notes do
- Errors give the next step: "Add a job description to rank against."
- Scores have two decimals. They compare the resumes with each other, so never call them a
  percentage, a match rate or a grade
- The notes on relative scores and on bias stay visible with every ranking

## Accessibility

- Text has a contrast of at least 4.5 to 1. Marks and control borders have at least 3 to 1
- The focus ring is 3px with a 2px gap and is never removed from a control
- Everything works with the keyboard. When a pressed button disappears, focus moves to the list heading
- Changes that are not next to the focus are announced with `role="status"` or `role="alert"`

## Do not

- Frosted glass, glows, gradients between hues, blurred color blobs or grain
- A new accent color, or amber and blue for anything but the two scores
- Boxes around areas that space already separates
- Charts, badges or icons that repeat what the row already says
- Parallax, floating or pulsing decoration

## Checklist

- [ ] Only tokens for color, type, space, radius and motion
- [ ] Checked in Light and Dark, and at about 390, 1100, 1440 and 2048px without sideways scrolling
- [ ] Checked with 1, 5 and 30 resumes, long file names and a file that cannot be ranked
- [ ] Works with the keyboard and with reduced motion
- [ ] The stage shows nothing that the list does not
- [ ] New or changed tokens are in the tables above

The direction was set with [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky.
