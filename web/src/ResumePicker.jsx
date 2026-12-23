import { useRef, useState } from 'react'

const ACCEPTED = ['.txt', '.pdf', '.docx']

export default function ResumePicker({ files, onAdd, onRemove }) {
  const input = useRef(null)
  const [dragging, setDragging] = useState(false)

  const drop = (event) => {
    event.preventDefault()
    setDragging(false)
    onAdd([...event.dataTransfer.files])
  }

  return (
    <div className="field">
      <div className="field-head">
        <h2 id="resumes-label">Resumes</h2>
        <span className="hint">{files.length > 0 && `${files.length} added`}</span>
      </div>
      <div
        className={dragging ? 'dropzone dragging' : 'dropzone'}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
      >
        <button type="button" className="secondary" onClick={() => input.current.click()}>
          Choose files
        </button>
        <span className="hint">or drop TXT, PDF or DOCX files here</span>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={ACCEPTED.join(',')}
          onChange={(event) => {
            onAdd([...event.target.files])
            event.target.value = ''
          }}
        />
      </div>
      {files.length > 0 && (
        <ul className="files" aria-labelledby="resumes-label">
          {files.map((file) => (
            <li key={file.name}>
              <span className="file-name">{file.name}</span>
              <button
                type="button"
                className="text-button"
                aria-label={`Remove ${file.name}`}
                onClick={() => onRemove(file.name)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
