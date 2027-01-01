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
- **Glass.** Paper is the content, glass is the interface in front of it. It shows that the stage and
  the list go on behind a pane or a bar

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
| `--surface` | `#ffffff` | `#19191b` | Text fields, open list of options, resume view, empty sheet, glass that has turned solid |
| `--raised` | `#f0f0f1` | `#232325` | Secondary button, selected or highlighted option, highlighted row |
| `--pressed` | `#e4e4e6` | `#2e2e31` | Hover on a raised button |
| `--text` | `#171717` | `#ededed` | Main text |
| `--muted-text` | `#5c5c60` | `#a1a1a6` | Supporting text, icons that are not selected |
| `--hairline` | `rgb(23 23 23 / 0.1)` | `rgb(237 237 237 / 0.1)` | Row lines, quiet borders |
| `--control-border` | `#86868b` | `#707076` | Text fields, open list of options, selected option, score line |
| `--placeholder` | `#e2e2e4` | `#2e2e31` | Bars shown while ranking, empty part of the progress bar |
| `--primary` | `#171717` | `#ededed` | Main button |
| `--primary-hover` | `#38383b` | `#ffffff` | Main button, hover |
| `--primary-pressed` | `#4a4a4e` | `#d2d2d5` | Main button, pressed |
| `--on-primary` | `#ffffff` | `#171717` | Text on the main button |
| `--focus` | `var(--text)` | `var(--text)` | Focus ring, drop target |
| `--error` | `#c62828` | `#f2a09b` | Error text and borders, the button that deletes for good |
| `--backdrop` | `rgb(23 23 23 / 0.4)` | `rgb(0 0 0 / 0.65)` | Dims the page behind the resume view |

### Glass

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--glass` | `rgb(255 255 255 / 0.5)` | `rgb(38 38 41 / 0.55)` | Panes, which only have the empty floor behind them |
| `--glass-dense` | `rgb(255 255 255 / 0.82)` | `rgb(25 25 27 / 0.86)` | Top bar and undo bar, which can pass over paper, text and buttons |
| `--glass-raised` | `rgb(23 23 23 / 0.07)` | `rgb(237 237 237 / 0.09)` | Replaces `--raised` on glass |
| `--glass-pressed` | `rgb(23 23 23 / 0.13)` | `rgb(237 237 237 / 0.15)` | Replaces `--pressed` on glass |

The rules for its use are under [Glass](#glass-1).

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
| `--room` | `#e9e9ea` | `#0f0f10` | Space behind the sheets, and around the pages of a PDF |
| `--floor-far` | `#dfdfe0` | `#18181a` | Floor at the back |
| `--floor-near` | `#f3f3f3` | `#242426` | Floor at the front |
| `--rule` | `#a9a9ad` | `#4b4b50` | Lines of the distance rule |
| `--rule-text` | `#58585c` | `#a1a1a6` | Its numbers and the caption |
| `--paper` | `#fffefa` | `#efe9de` | Sheets, text in the resume view, numbers of its sentences |
| `--ink` | `#1f1b16` | `#1f1b16` | File name on a sheet, text in the resume view, outline of a selected mark, focus ring on paper |
| `--muted-ink` | `#5e554a` | `#5e554a` | Resume text on a sheet, the two headings in the resume view |
| `--paper-edge` | `rgb(31 27 22 / 0.22)` | `rgb(31 27 22 / 0.22)` | Edge that keeps crowded sheets apart, line between the job description and the resume |
| `--keyword-mark` | `#ffe3ab` | `#f5cf8a` | Behind a matching keyword in the resume view |
| `--keyword-line` | `#a85805` | `#a85805` | Line under it |
| `--meaning-mark` | `#d3e1ff` | `#bdd0f2` | Behind a sentence that raises the meaning score |
| `--meaning-mark-strong` | `#a4c2ff` | `#8fb2f0` | The same for the strongest sentences |
| `--shadow` | `rgb(23 23 23 / 0.24)` | `rgb(0 0 0 / 0.7)` | Shadow of a sheet on the floor |

Warm colors belong to paper. The interface around it stays neutral grey.

## Type

Instrument Sans for the interface. Newsreader only on paper: the sheets and the two texts in
the resume view.

| Token | Value | Use |
| --- | --- | --- |
| `--caption` | `0.75rem` | Numbers of the distance rule and of matching sentences |
| `--small` | `0.875rem` | Details in a row, column names, options, notes |
| `--body` | `1rem` | Text, buttons, file names, page name |
| `--reading` | `1.125rem` | Text on paper in the resume view, with a line height of 1.6. Newsreader looks smaller than Instrument Sans at the same size |
| `--figure` | `1.25rem` | Score of a row |
| `--title` | `1.5rem` | Heading of the resume list and of the resume view |
| `--medium` | `500` | Headings, buttons, scores |
| `--strong` | `600` | Page name, field label and the headings in a resume, which stand between lines of the same size |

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
| `--panel-radius` | `1rem` | Stage, undo bar, resume view |
| `--pane-radius` | `calc(var(--radius) + var(--space-4))` | Glass panes. The stage around them adds `--space-4` |
| `--target` | `2.75rem` | Smallest height of anything that can be pressed |
| `--bar` | `4.5rem` | Height of the top bar from 60rem |
| `--job-pane` | `clamp(21rem, 24vw, 32rem)` | Width of the job description from 86rem |
| `--list-pane` | `29rem` | Width of the list from 86rem |

An outer corner is the inner corner plus the padding between them, as in `.segments`. Paper keeps
nearly sharp 2px corners.

Areas are separated by space and hairlines, not by boxes. Only the text fields, an open list of
options, the resume view, the stage and glass have a surface of their own.

## Depth and motion

| Token | Value | Use |
| --- | --- | --- |
| `--float-shadow` | `0 8px 24px light-dark(rgb(0 0 0 / 0.12), rgb(0 0 0 / 0.5))` | Things that float: the undo bar, the glass panes, the resume view and an open list of options |
| `--glass-edge` | `inset 0 1px light-dark(rgb(255 255 255 / 0.9), rgb(255 255 255 / 0.08))` | Light on the top edge of a pane and of the undo bar |
| `--glass-blur` | `blur(20px)` | Everything made of glass |
| `--ease` | `cubic-bezier(0.22, 1, 0.36, 1)` | All movement |
| `--fast` | `150ms var(--ease)` | Hover, press, lifting a sheet, opening the resume view |
| `--move-time` | `500ms` | Duration for view transitions |
| `--move` | `var(--move-time) var(--ease)` | Sheets and rows moving to a new place |

Movement explains a change of order or answers a press. Animate `transform` and `opacity`; small
controls may also change color. Only the loading spinner and placeholder bars loop. With reduced
motion, everything changes at once.

## Glass

- **Only where something passes behind it.** The undo bar always, the top bar from 60rem, and the job
  description, list heading and list from 86rem, where they float in front of the stage. Below that
  nothing overlaps the stage, so there are no panes.
- **Neutral and quiet.** No hue, no glow. The stage behind it is enough to make it visible.
- **Paper is never glass**, and no sheet or number of the rule stands behind a pane. The `--under-left`
  and `--under-right` of `.stage` keep them in the clear part.
- **Contrast is measured on the worst background:** a sheet or a white button behind the dark bars, a
  black button behind the light ones. Muted text on the bars is close to the limit of 4.5 to 1, so do
  not make `--glass-dense` more transparent.
- **It turns solid** with `prefers-reduced-transparency` and in browsers without `backdrop-filter`.
- **No `backdrop-filter` on `.scene` or `.sheet`,** which would flatten the sheets, nor on `main`,
  `.columns` or `.page`, which would tie the fixed undo bar to that element instead of the window.
- **The two bars have a `view-transition-name`,** so rows that move stay behind them.

## Layout

| Width | Layout |
| --- | --- |
| Below 60rem | One column: job description, list heading, stage, list |
| From 60rem | Job description beside the stage and list |
| From 86rem | The stage fills the width. The job description on the left and the list on the right are glass panes in front of it |

The page fills the window up to 160rem. From 60rem the top bar and the job description stay in view while the
list scrolls, and from 86rem the stage does too. The top bar has a fixed height, so longer messages go
below it.

## Stage

- **Distance is the score** in the chosen order, limited to 0 to 1. `web/src/stage.js` holds the
  formula, shared by the sheets and the rule. Never move a sheet closer for any other reason.
- **The front line is 12% above the bottom edge,** so the pile stands near the middle. On a small
  stage there is no room to go higher: a far sheet that slides up just fits.
- **The sheet that is pointed at slides up out of the pile** until its name is above the sheets in
  front of it, and stays behind them. A far sheet also grows to `--held`, so that its name can be read.
  It never comes to the front or covers the pile.
- **Before a ranking** all sheets stand at one distance and the rule has no numbers, because no order
  exists yet.
- **The best sheet stands front right.** The others step back to the left, so the start of each name
  stays visible.
- **Sheets show real content only.** TXT files show their first lines. PDF and DOCX files show their
  name and type, because the browser cannot read their text. In a saved pool every sheet shows its
  first lines, which the server has read. Do not fill sheets with sample text.
- **At most 50 sheets.** Of a larger list, the first 50 in the chosen order stand on the stage. The
  more sheets, the lighter each shadow (`--shadow-share`), because crowded shadows add up.
- **Files that cannot be ranked** are in the list with a reason, and not on the stage.
- **The stage is `aria-hidden`.** Everything it shows or does must also be in the list. Clicking a sheet
  opens the resume, and so does clicking its row.
- Sheets are drawn in the order of the files. Changing their order in the page would cut off their
  movement.

## Components

| Component | Rules |
| --- | --- |
| Main button, `.primary` | One per view: Choose files, Rank resumes, Save resumes in a pool, or Add files in an empty pool |
| Secondary button, `.secondary` | Everything else with a text label |
| Options, `.segments` | Two or more choices where one is active, marked with `aria-pressed`, a raised surface and a border. Used for the order, the theme and what the resume view shows |
| Keywords, `KeywordFilters` | Three fields below the job description: must have, nice to have and exclude. Enter or a comma adds a keyword, and Enter in an empty field starts the ranking. Each keyword is a secondary button that removes it, and the focus goes back to its field. Muted text beside it names what else counts, such as "also JS". Never amber or blue, because these do not score. What is typed but not entered is added when the ranking starts. From 60rem the fields scroll inside the pane |
| Hidden resumes, `HiddenLine` | Below the order, whenever the keywords can leave a resume out, also when they leave out none. Says how many are hidden and shows them in place of the others. They leave the stage too. Never hide a resume without this line |
| Number field, `NumberField` | A number to type or to pick from a list, where any number up to a limit is allowed. A number that is too high changes to the limit and says so. The open list is solid, because glass on glass does not blur |
| Slider, in `AdjustMarks` | The browser's own range input, in the text color, because amber and blue belong to the scores. Its value is beside it, and below it what the value leads to in this resume. Changes apply while it moves. "Use standard values" appears only when something differs, and the focus then goes to the first slider. Folded under "Adjust the marks", and disabled while Meaning is hidden |
| Icon | 16px line icon with a 1.5 stroke in the text color. An icon without text needs `aria-label` and `title` |
| Row | Position, name, details, scale, score, remove. Pointing at a row or focusing it lifts its sheet, and pointing at a sheet highlights its row. With keywords, a line below the scores says how many nice-to-haves it has, or why it is hidden. It is plain text and not an error. The file name is a button that covers the row and opens the resume, except for a file that is too large or of the wrong type |
| Resume view, `ResumeView` | A modal `<dialog>` with one resume in full, on a solid surface because it is for reading. TXT and DOCX are text on paper. Headings are strong and list items have a hanging indent (`lines.js`). That is a guess from the text, so it changes only the look and never the text. A PDF shows its pages, see below. Closes with its button, Escape or a click outside. Rows do not slide while it is open, because they would be drawn in front of it |
| Pages of a PDF, `PdfPages` | Drawn by PDF.js and not by the viewer of the browser, because a phone may have none and Chrome draws its own too small while it imitates a phone. Pages stand below each other on `--room`, as wide as the window allows but at most 56rem. "Smaller" and "Larger" go from 100% to 300%, and only the area with the pages scrolls sideways. The middle of what shows stays in place. The buttons stand in one row with "Marked text" and "Original" if there is room. "Open in a new tab" stays, also when a PDF cannot be shown, because the browser's viewer can print, save, follow links and ask for a password. PDF.js is loaded only when it is needed, and from this server |
| Reasons, `Reason` and `MarkedText` | Only after a ranking, in the resume view. One line per score: a button that shows or hides its marks, and what the score comes from. An open eye and a filled mark mean shown; a struck-through eye, a hollow mark and muted text mean hidden, and the text never describes hidden marks. The rules are folded under "How to read this", but that the blue is an estimate and the numbers are often wrong stays visible with them. Keywords have an amber tint and a line, sentences a blue tint without one, so the two differ without color. Amber appears at once; blue and the numbers follow when the server has found them. Pressing a job sentence outlines the closest resume sentence in ink, without a tint, because blue means that a sentence raises the score. The text beside Meaning says that it can be unrelated, or that none is clearly close, with the similarity rounded down, and a small window scrolls to that text if nothing is close. Sentences that lead to one in the other text are underlined while pointed at. A ranked PDF opens as marked text, and "Original" shows its pages |
| Checklist, `Checklist` | Above the reasons in the resume view: one line per field in use, with the keywords that the resume has and lacks. Words say it, no ticks or colors |
| Comparison, in `ResumeView` | After a ranking, the job description is on paper too, left of the resume. Without a job description, the keywords that the resumes were ranked by stand there under the name Keywords. A window narrower than 60rem or lower than 36rem has no room for two texts: it shows one, the resume first, and a switch that stays in view flips to the other one with a short fade. Each text keeps its place. The window is at most 104rem wide, with two equal columns and lines of at most 75ch. "Original" keeps that width, so switching does not move the buttons. Both have the same marks. A number, ink on paper reversed, joins a job sentence with the resume sentence that pressing it finds, so pairs show without pressing. The two always agree. A number needs no blue, and blue needs no number, because one says what matches and the other what raises the score. Pressing a mark outlines it on both sides and scrolls the other one, and a small window flips to it. Without a partner nothing flips. Pressing again clears it. The outline is ink and not a new color. Marks and sentences in the job description are also reached with the Tab key, each word once. Its number belongs to the sentence and is no button of its own. A sentence holds other buttons, so its own button is not visible and the sentence shows the focus. They are part of a text, so they are smaller than `--target` |
| Saved pools, `SavedPools` | A list of names that open a pool, and a field to make one. Says that resumes are stored, and until when |
| Open pool, `PoolView` | Like the resume list, for thousands of resumes. Shows 50 rows and "Show 50 more". Only the first 50 rows slide. Rows have no remove button; a resume is deleted from its full view |
| Progress, `.progress` | One bar for sending and reading, with the numbers below it. Ranking works before it is full |
| Deleting for good, `.danger` | Two steps, because there is no undo. The first press asks, and the focus then starts on the choice that keeps things |
| Undo bar, `.undo` | Appears after a removal and floats at the bottom on glass, so nothing else moves |
| Error, `.error-box` and `.field-error` | Says what happened and what to do, next to where it happened |

Every control has hover, pressed and focus states. While ranking, the button uses `aria-disabled` and
not `disabled`, which would drop keyboard focus.

## Writing

- Plain words and sentence case. No exclamation marks, greetings or marketing words
- Buttons name the action: "Rank 5 resumes", "Remove all"
- Labels, headings and captions have no period. Full sentences in messages and notes do
- Errors give the next step: "Add a job description or keywords to rank by."
- Scores have two decimals. They compare the resumes with each other, so never call them a
  percentage, a match rate or a grade
- Say where resumes are: up to 50 are ranked without being stored, a pool is stored on the server
- The notes on relative scores and on bias stay visible with every ranking

## Accessibility

- Text has a contrast of at least 4.5 to 1. Marks and control borders have at least 3 to 1
- The focus ring is 3px with a 2px gap and is never removed from a control
- Everything works with the keyboard. When a pressed button disappears, focus moves to the list heading
- Changes that are not next to the focus are announced with `role="status"` or `role="alert"`

## Do not

- Glass with nothing behind it, glass with a hue, or glass on paper
- Glows, gradients between hues, blurred color blobs or grain
- A new accent color, or amber and blue for anything but the two scores
- Boxes around areas that space already separates
- Charts, badges or icons that repeat what the row already says
- Parallax, floating or pulsing decoration

## Checklist

- [ ] Only tokens for color, type, space, radius and motion
- [ ] Checked in Light and Dark, and at about 390, 1100, 1440 and 2048px without sideways scrolling
- [ ] Checked with 1, 5 and 50 resumes, long file names and a file that cannot be ranked
- [ ] Checked with keywords that hide some, all and none of the resumes, and without a job description
- [ ] Checked with a saved pool: empty, while resumes are being read, and with thousands of them
- [ ] Works with the keyboard, with reduced motion and with reduced transparency
- [ ] The stage shows nothing that the list does not
- [ ] New or changed tokens are in the tables above

The direction was set with [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky.
