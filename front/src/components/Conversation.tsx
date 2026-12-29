import type { ReactNode } from 'react'
import { formatDateTime } from '../lib/labels'
import styles from './Conversation.module.css'

export function Conversation({ children }: { children: ReactNode }) {
  return <ol className={styles.timeline} aria-label="Conversation">{children}</ol>
}

export function Message({
  name, date, body, internal = false,
}: { name: string; date: string; body?: string; internal?: boolean }) {
  return (
    <li className={`${styles.message} ${internal ? styles.internal : ''}`}>
      <header>
        <strong>{name}</strong>
        <time dateTime={date}>{formatDateTime(date)}</time>
        {internal && <span>Note interne, invisible pour le client</span>}
      </header>
      <p>{body}</p>
    </li>
  )
}

export function Event({ date, children }: { date: string; children: ReactNode }) {
  return <li className={styles.event} title={formatDateTime(date)}>{children}</li>
}

interface ComposerProps {
  label: string
  value: string
  onChange: (value: string) => void
  onSubmit: () => void
  note?: boolean
  maxLength?: number
  /** Erreur, options et bouton, sous la zone de texte. */
  children: ReactNode
}

export function Composer({ label, value, onChange, onSubmit, note = false, maxLength, children }: ComposerProps) {
  return (
    <form
      className={`${styles.composer} ${note ? styles.note : ''}`}
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <label htmlFor="reply">{label}</label>
      <textarea id="reply" value={value} maxLength={maxLength} required onChange={(event) => onChange(event.target.value)} />
      {children}
    </form>
  )
}

export function ComposerActions({ children }: { children: ReactNode }) {
  return <div className={styles.actions}>{children}</div>
}
