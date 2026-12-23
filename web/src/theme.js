export const THEMES = [
  { id: 'system', name: 'System' },
  { id: 'light', name: 'Light' },
  { id: 'dark', name: 'Dark' },
]

// index.html reads the same key, to set the theme before the page is drawn.
const KEY = 'theme'

const metas = [...document.querySelectorAll('meta[name="theme-color"]')]
// In the order of index.html: one color for light, one for dark.
const [lightColor, darkColor] = metas.map((meta) => meta.content)

/** The theme set by index.html. Without one, the page follows the operating system. */
export const currentTheme = () => document.documentElement.dataset.theme ?? 'system'

function applyTheme(theme) {
  if (theme === 'system') delete document.documentElement.dataset.theme
  else document.documentElement.dataset.theme = theme

  // The browser picks one of the two by the operating system, so a chosen theme goes into both.
  metas.forEach((meta, index) => {
    const own = index === 0 ? 'light' : 'dark'
    meta.content = (theme === 'system' ? own : theme) === 'light' ? lightColor : darkColor
  })
}

export function chooseTheme(theme) {
  applyTheme(theme)
  try {
    if (theme === 'system') localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, theme)
  } catch {
    // Storage can be blocked. The theme then lasts until the page is reloaded.
  }
}

applyTheme(currentTheme())
