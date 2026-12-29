/** Une erreur de l'API : un message général, et un message par champ de formulaire refusé. */
export class ApiError extends Error {
  readonly status: number
  readonly fields: Record<string, string> = {}

  constructor(status: number, body: unknown) {
    super()
    this.status = status
    if (Array.isArray(body)) {
      this.message = String(body[0])
    } else if (body && typeof body === 'object') {
      for (const [key, value] of Object.entries(body)) {
        const text = String(Array.isArray(value) ? value[0] : value)
        if (['detail', 'error', 'non_field_errors'].includes(key)) this.message = text
        else if (key !== 'code' && key !== 'messages') this.fields[key] = text
      }
    }
    this.message ||= Object.keys(this.fields).length
      ? 'Certaines informations sont à corriger.'
      : 'Le serveur ne répond pas correctement. Réessayez dans un instant.'
  }
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  // fetch signale toute panne réseau par une TypeError
  if (error instanceof TypeError) return 'Connexion au serveur impossible. Vérifiez votre réseau, puis réessayez.'
  return 'Une erreur inattendue est survenue. Rechargez la page.'
}

export const fieldErrors = (error: unknown): Record<string, string> =>
  error instanceof ApiError ? error.fields : {}

/** Lit le corps d'une réponse, en JSON si possible. */
export async function readBody(response: Response): Promise<unknown> {
  const text = await response.text()
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}
