import { useId, useState } from 'react'

/**
 * A whole number from 1 to `max`, typed or picked from a list. A typed number counts once the field
 * is left or Enter is pressed. `onEnter` gets the number when Enter confirms it as it was typed.
 */
export default function NumberField({ label, value, options, max, onChange, onEnter }) {
  const id = useId()
  const [text, setText] = useState(String(value))
  const [open, setOpen] = useState(false)
  // The option that the arrow keys are on, or -1.
  const [active, setActive] = useState(-1)
  const [message, setMessage] = useState('')

  const show = (number) => {
    setText(String(number))
    setOpen(false)
  }

  const choose = (number) => {
    show(number)
    setMessage('')
    onChange(number)
  }

  /** Accept what was typed. Returns the number, or null if it had to be changed. */
  const confirm = () => {
    const typed = /^\d+$/.test(text.trim()) ? Number(text) : 0
    if (typed >= 1 && typed <= max) {
      show(typed)
      onChange(typed)
      return typed
    }
    if (typed > max) {
      choose(max)
      setMessage(`The most is ${max}.`)
    } else {
      show(value)
      setMessage(`Type a number from 1 to ${max}.`)
    }
    return null
  }

  const openList = () => {
    setOpen(true)
    setActive(options.indexOf(Number(text)))
  }

  const onKeyDown = (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (!open) openList()
      else if (event.key === 'ArrowDown') setActive(Math.min(active + 1, options.length - 1))
      else setActive(active === -1 ? options.length - 1 : Math.max(active - 1, 0))
    } else if (event.key === 'Enter') {
      // Enter would otherwise submit the form.
      event.preventDefault()
      if (open && active !== -1) {
        choose(options[active])
        return
      }
      const number = confirm()
      if (number !== null) onEnter(number)
    } else if (event.key === 'Escape') {
      if (open) {
        // Only the list closes, not a window that the field is in.
        event.preventDefault()
        setOpen(false)
      } else show(value)
      setMessage('')
    }
  }

  return (
    <>
      <div className="number-field">
        <input
          type="text"
          inputMode="numeric"
          autoComplete="off"
          role="combobox"
          aria-label={label}
          aria-autocomplete="none"
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-controls={open ? `${id}-list` : undefined}
          aria-activedescendant={open && active !== -1 ? `${id}-${active}` : undefined}
          aria-describedby={message ? `${id}-message` : undefined}
          value={text}
          onChange={(event) => {
            setText(event.target.value)
            setActive(-1)
            setMessage('')
          }}
          onClick={openList}
          onKeyDown={onKeyDown}
          onBlur={() => {
            // Leaving the field without a change keeps a message about the last one.
            if (text === String(value)) setOpen(false)
            else confirm()
          }}
        />
        {/* The arrow keys do the same, so the button is not a stop for the Tab key. */}
        <button
          type="button"
          tabIndex={-1}
          aria-label="Show suggested numbers"
          title="Show suggested numbers"
          // Keeps the focus in the field, because leaving it closes the list.
          onMouseDown={(event) => event.preventDefault()}
          onClick={(event) => {
            event.currentTarget.previousElementSibling.focus()
            if (open) setOpen(false)
            else openList()
          }}
        >
          <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
            <path
              d="M4 6.25l4 4 4-4"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </button>
        {open && (
          <ul id={`${id}-list`} role="listbox" aria-label={label}>
            {options.map((option, index) => (
              <li
                key={option}
                id={`${id}-${index}`}
                role="option"
                aria-selected={text === String(option)}
                className={index === active ? 'active' : undefined}
                onMouseEnter={() => setActive(index)}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => choose(option)}
              >
                {option}
              </li>
            ))}
          </ul>
        )}
      </div>
      <p id={`${id}-message`} className="number-message" role="status">
        {message}
      </p>
    </>
  )
}
