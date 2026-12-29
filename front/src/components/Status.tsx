import type { Status } from '../api/types'
import { STATUS_LABELS } from '../lib/labels'
import { STATUSES } from '../lib/workflow'
import styles from './Status.module.css'

const CURRENT_COLOR = (status: Status) => ({ '--current': `var(--${status.toLowerCase()})` }) as React.CSSProperties

interface StatusLineProps {
  status: Status
  visited: Set<Status>
  /** Étapes vers lesquelles l'utilisateur peut faire passer le ticket. */
  targets: Status[]
  disabled?: boolean
  onChange: (status: Status) => void
}

export function StatusLine({ status, visited, targets, disabled, onChange }: StatusLineProps) {
  const position = STATUSES.indexOf(status)
  return (
    <ol className={styles.line} style={CURRENT_COLOR(status)} aria-label="Statut du ticket">
      {STATUSES.map((step, index) => {
        const isTarget = targets.includes(step)
        const content = (
          <>
            <span className={styles.dot} />
            <span className={styles.label}>
              {isTarget && <span className="visually-hidden">Passer à </span>}
              {STATUS_LABELS[step]}
            </span>
          </>
        )
        const classes = [
          styles.stop,
          index <= position && styles.reached,
          visited.has(step) && styles.visited,
          step === status && styles.now,
          isTarget && styles.go,
        ]
        return (
          <li key={step} className={classes.filter(Boolean).join(' ')} aria-current={step === status ? 'step' : undefined}>
            {isTarget ? (
              <button type="button" disabled={disabled} onClick={() => onChange(step)}>{content}</button>
            ) : (
              content
            )}
          </li>
        )
      })}
    </ol>
  )
}

export function StatusMark({ status }: { status: Status }) {
  const position = STATUSES.indexOf(status)
  return (
    <span className={styles.mark} data-status={status}>
      <span className={styles.mini} aria-hidden="true">
        {STATUSES.map((step, index) => <i key={step} className={index <= position ? styles.on : undefined} />)}
      </span>
      {STATUS_LABELS[status]}
    </span>
  )
}
