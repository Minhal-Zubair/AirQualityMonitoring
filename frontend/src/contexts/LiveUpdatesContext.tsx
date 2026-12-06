import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { getWebSocketUrl } from '../api/client'

type ConnectionStatus = 'connecting' | 'connected' | 'reconnecting'
type DatabaseStatus = 'unknown' | 'available' | 'unavailable'

type LiveUpdatesValue = {
  connectionStatus: ConnectionStatus
  databaseStatus: DatabaseStatus
  revision: number
}

type Props = { children: ReactNode }

const LiveUpdatesContext = createContext<LiveUpdatesValue>({
  connectionStatus: 'connecting',
  databaseStatus: 'unknown',
  revision: 0,
})

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isDatabaseStatus(value: unknown): value is DatabaseStatus {
  return value === 'available' || value === 'unavailable' || value === 'unknown'
}

export function LiveUpdatesProvider({ children }: Props) {
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('connecting')
  const [databaseStatus, setDatabaseStatus] = useState<DatabaseStatus>('unknown')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    let active = true
    let connected = false
    let databaseAvailable = false
    let attempts = 0
    let socket: WebSocket | null = null
    let reconnectTimer: number | undefined
    let heartbeatTimer: number | undefined
    let fallbackTimer: number | undefined
    let refreshTimer: number | undefined

    const scheduleRefresh = () => {
      if (refreshTimer !== undefined) return
      refreshTimer = window.setTimeout(() => {
        refreshTimer = undefined
        if (active) setRevision((value) => value + 1)
      }, 400)
    }

    const connect = () => {
      if (!active) return
      setConnectionStatus(attempts === 0 ? 'connecting' : 'reconnecting')

      try {
        socket = new WebSocket(getWebSocketUrl())
      } catch {
        setConnectionStatus('reconnecting')
        scheduleReconnect()
        return
      }

      const connection = socket

      connection.onopen = () => {
        if (!active) return
        connected = true
        attempts = 0
        setConnectionStatus('connected')
        scheduleRefresh()
      }

      connection.onmessage = (event: MessageEvent<string>) => {
        let message: unknown
        try {
          message = JSON.parse(event.data)
        } catch {
          return
        }
        if (!isObject(message) || typeof message.type !== 'string') return

        if (message.type === 'connected' || message.type === 'status') {
          if (isDatabaseStatus(message.database)) {
            databaseAvailable = message.database === 'available'
            setDatabaseStatus(message.database)
          }
        } else if (message.type === 'record' && isObject(message.record)) {
          scheduleRefresh()
        }
      }

      connection.onerror = () => connection.close()
      connection.onclose = () => {
        connected = false
        databaseAvailable = false
        if (!active) return
        setConnectionStatus('reconnecting')
        setDatabaseStatus('unknown')
        scheduleRefresh()
        scheduleReconnect()
      }
    }

    const scheduleReconnect = () => {
      if (!active || reconnectTimer !== undefined) return
      const delay = Math.min(30_000, 1_000 * (2 ** Math.min(attempts, 5)))
      attempts += 1
      reconnectTimer = window.setTimeout(() => {
        reconnectTimer = undefined
        connect()
      }, delay)
    }

    connect()
    heartbeatTimer = window.setInterval(() => {
      if (socket?.readyState === WebSocket.OPEN) socket.send('{"type":"ping"}')
    }, 20_000)
    fallbackTimer = window.setInterval(() => {
      if (!connected || !databaseAvailable) scheduleRefresh()
    }, 30_000)

    return () => {
      active = false
      connected = false
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer)
      if (heartbeatTimer !== undefined) window.clearInterval(heartbeatTimer)
      if (fallbackTimer !== undefined) window.clearInterval(fallbackTimer)
      if (refreshTimer !== undefined) window.clearTimeout(refreshTimer)
      socket?.close()
    }
  }, [])

  return (
    <LiveUpdatesContext.Provider value={{ connectionStatus, databaseStatus, revision }}>
      {children}
    </LiveUpdatesContext.Provider>
  )
}

export function useLiveUpdates() {
  return useContext(LiveUpdatesContext)
}
