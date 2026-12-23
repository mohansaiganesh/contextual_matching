import { Fragment } from 'react'

/** A file name that wraps at its separators instead of inside a word. */
export default function FileName({ name }) {
  return name.split(/(?<=[_-])/).map((part, index) => (
    <Fragment key={index}>
      {index > 0 && <wbr />}
      {part}
    </Fragment>
  ))
}
