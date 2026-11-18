// Logs structurés : une ligne JSON par événement, facile à filtrer et à envoyer vers un outil de logs.
// Règle : ne jamais logger de secret, de jeton, ni le contenu des images.
type LogLevel = 'debug' | 'info' | 'warn' | 'error'
type LogFields = Record<string, unknown>

export interface Logger {
  debug: (message: string, fields?: LogFields) => void
  info: (message: string, fields?: LogFields) => void
  warn: (message: string, fields?: LogFields) => void
  error: (message: string, fields?: LogFields) => void
}

function serializeError(value: unknown): unknown {
  return value instanceof Error ? { name: value.name, message: value.message } : value
}

function write(level: LogLevel, scope: string, message: string, fields: LogFields = {}) {
  const entry: LogFields = { time: new Date().toISOString(), level, scope, message, ...fields }
  if ('error' in fields) entry.error = serializeError(fields.error)
  const line = JSON.stringify(entry)
  if (level === 'error') console.error(line)
  else if (level === 'warn') console.warn(line)
  else console.log(line)
}

export function useLogger(scope: string): Logger {
  return {
    debug: (message, fields) => write('debug', scope, message, fields),
    info: (message, fields) => write('info', scope, message, fields),
    warn: (message, fields) => write('warn', scope, message, fields),
    error: (message, fields) => write('error', scope, message, fields),
  }
}
