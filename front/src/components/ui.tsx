import {
  useId, useState, type ButtonHTMLAttributes, type ComponentProps, type FormEvent, type ReactNode,
} from 'react'
import { errorMessage, fieldErrors } from '../api/errors'
import styles from './ui.module.css'

type Variant = 'primary' | 'quiet' | 'danger' | 'link'

export const buttonClass = (variant: Variant = 'primary'): string | undefined =>
  variant === 'link'
    ? styles.link
    : [styles.button, variant !== 'primary' && styles[variant]].filter(Boolean).join(' ')

export function Button({
  variant, type = 'button', ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button type={type} className={buttonClass(variant)} {...props} />
}

/** Un bouton qui demande une confirmation sur place avant une action difficile à annuler. */
export function ConfirmButton({
  children, confirm, dismiss = 'Annuler', onConfirm, disabled,
}: { children: ReactNode; confirm: string; dismiss?: string; onConfirm: () => void; disabled?: boolean }) {
  const [asking, setAsking] = useState(false)
  if (!asking) {
    return <Button variant="link" disabled={disabled} onClick={() => setAsking(true)}>{children}</Button>
  }
  return (
    <span className={styles.row}>
      <Button variant="danger" autoFocus onClick={() => { setAsking(false); onConfirm() }}>{confirm}</Button>
      <Button variant="link" onClick={() => setAsking(false)}>{dismiss}</Button>
    </span>
  )
}

interface FieldProps {
  label: string
  name: string
  hint?: string
  /** Erreur de la dernière requête : le message de ce champ s'affiche dessous. */
  error?: unknown
}

function useField({ name, hint, error }: FieldProps) {
  const id = useId()
  const message = fieldErrors(error)[name]
  return {
    message,
    control: {
      id,
      name,
      'aria-invalid': message ? true : undefined,
      'aria-describedby': message || hint ? `${id}-help` : undefined,
    },
    help: message ? (
      <p id={`${id}-help`} className={styles.error} role="alert">{message}</p>
    ) : (
      hint && <p id={`${id}-help`} className={styles.hint}>{hint}</p>
    ),
  }
}

export function Field({ label, hint, error, ...input }: FieldProps & ComponentProps<'input'>) {
  const { control, help } = useField({ label, name: input.name, hint, error })
  return (
    <div className={styles.field}>
      <label htmlFor={control.id}>{label}</label>
      <input {...input} {...control} />
      {help}
    </div>
  )
}

export function TextAreaField({ label, hint, error, ...input }: FieldProps & ComponentProps<'textarea'>) {
  const { control, help } = useField({ label, name: input.name, hint, error })
  return (
    <div className={styles.field}>
      <label htmlFor={control.id}>{label}</label>
      <textarea {...input} {...control} />
      {help}
    </div>
  )
}

export function SelectField({ label, hint, error, ...input }: FieldProps & ComponentProps<'select'>) {
  const { control, help } = useField({ label, name: input.name, hint, error })
  return (
    <div className={styles.field}>
      <label htmlFor={control.id}>{label}</label>
      <select {...input} {...control} />
      {help}
    </div>
  )
}

export function Form({ onSubmit, children }: { onSubmit: (values: Record<string, string>) => void; children: ReactNode }) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    onSubmit(Object.fromEntries([...data].map(([key, value]) => [key, String(value)])))
  }
  return <form className={styles.form} onSubmit={submit}>{children}</form>
}

export function Notice({ children, success = false }: { children: ReactNode; success?: boolean }) {
  return (
    <p className={`${styles.notice} ${success ? styles.success : ''}`} role={success ? 'status' : 'alert'}>
      {children}
    </p>
  )
}

/** Message général d'une erreur. `fields` : champs qui affichent déjà leur propre message. */
export function ErrorNotice({ error, fields = [] }: { error: unknown; fields?: string[] }) {
  if (!error) return null
  const others = Object.entries(fieldErrors(error)).filter(([name]) => !fields.includes(name))
  if (Object.keys(fieldErrors(error)).length && !others.length) return null
  return <Notice>{others.length ? others.map(([, message]) => message).join(' ') : errorMessage(error)}</Notice>
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className={styles.empty}><h2>{title}</h2>{children}</div>
}

export function Loading() {
  return <p role="status">Chargement…</p>
}
