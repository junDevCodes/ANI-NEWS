type LogLevel = 'debug' | 'info' | 'warn' | 'error'

interface LogContext {
  [key: string]: unknown
}

const LOG_PREFIX = '[ANI]'

function writeLog(level: LogLevel, message: string, context?: LogContext): void {
  const payload = context ? { ...context, ts: new Date().toISOString() } : { ts: new Date().toISOString() }
  if (level === 'debug' && !import.meta.env.DEV) {
    return
  }

  const writer = level === 'error' ? console.error : level === 'warn' ? console.warn : console.log
  writer(`${LOG_PREFIX} ${message}`, payload)
}

export function logDebug(message: string, context?: LogContext): void {
  writeLog('debug', message, context)
}

export function logInfo(message: string, context?: LogContext): void {
  writeLog('info', message, context)
}

export function logWarn(message: string, context?: LogContext): void {
  writeLog('warn', message, context)
}

export function logError(message: string, context?: LogContext): void {
  writeLog('error', message, context)
}
