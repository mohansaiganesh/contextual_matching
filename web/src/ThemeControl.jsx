import { useState } from 'react'
import { chooseTheme, currentTheme, THEMES } from './theme.js'

const ICONS = {
  system: 'M2.5 3h11v7.5h-11zM8 10.5v3M5.5 13.5h5',
  light:
    'M8 5.25a2.75 2.75 0 100 5.5 2.75 2.75 0 000-5.5zM8 1.5v1M8 13.5v1M1.5 8h1M13.5 8h1M3.4 3.4l.7.7M11.9 11.9l.7.7M3.4 12.6l.7-.7M11.9 4.1l.7-.7',
  dark: 'M13.5 9.6A5.75 5.75 0 016.4 2.5a5.75 5.75 0 107.1 7.1z',
}

export default function ThemeControl() {
  const [theme, setTheme] = useState(currentTheme)
  return (
    <div className="segments themes" role="group" aria-label="Theme">
      {THEMES.map(({ id, name }) => (
        <button
          key={id}
          type="button"
          aria-pressed={theme === id}
          aria-label={name}
          title={name}
          onClick={() => {
            chooseTheme(id)
            setTheme(id)
          }}
        >
          <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
            <path
              d={ICONS[id]}
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </button>
      ))}
    </div>
  )
}
