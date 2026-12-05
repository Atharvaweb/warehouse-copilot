import {
  useEffect,
  useState,
} from 'react'

import { warehouseAPI } from '../api/client'

import type {
  ConnectionStatus,
} from '../components/layout/Header'


export function useSystemStatus() {

  const [status, setStatus] =
    useState<ConnectionStatus>('checking')


  useEffect(() => {

    let disposed = false

    let controller: AbortController | null = null

    let timer: ReturnType<typeof setTimeout>


    async function check() {

      controller = new AbortController()

      try {

        const result =
          await warehouseAPI.getReadiness(
            controller.signal,
          )

        if (disposed) {
          return
        }

        if (result.status === 'ready') {

          setStatus('connected')

        } else if (result.status === 'degraded') {

          setStatus('degraded')

        } else {

          setStatus('offline')
        }

      } catch {

        if (!disposed) {

          setStatus('offline')
        }

      } finally {

        if (!disposed) {

          timer = setTimeout(check, 60000)
        }

      }
    }


    void check()


    return () => {

      disposed = true

      controller?.abort()

      clearTimeout(timer)
    }

  }, [])


  return status
}