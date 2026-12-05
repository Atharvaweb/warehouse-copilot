import {
  useState,
  useEffect,
  useRef,
  useCallback,
} from 'react'

import {
  warehouseAPI,
  APIError,
} from '../api/client'

import type {
  ChatResponse,
  ConversationSummary,
  ConversationTurn,
} from '../types/api'


export interface DisplayTurn {
  id: string
  query: string
  answer: string
  status: ConversationTurn['status']
  executionMs: number
  contextUsed: boolean
  timestamp: string
  response?: ChatResponse
}


function getErrorMessage(error: unknown) {

  return error instanceof APIError
    ? error.message
    : 'An unexpected application error occurred.'
}


export function useConversations() {

  const [conversations, setConversations] =
    useState<ConversationSummary[]>([])

  const [activeConversationId, setActiveConversationId] =
    useState<string | null>(null)

  const [turns, setTurns] =
    useState<DisplayTurn[]>([])

  const [pendingQuery, setPendingQuery] =
    useState<string | null>(null)

  const [busy, setBusy] =
    useState(false)

  const [error, setError] =
    useState<string | null>(null)

  const operationLock = useRef(false)

  const responseCache = useRef(
    new Map<string, ChatResponse>(),
  )


  const refreshConversations = useCallback(
    async (signal?: AbortSignal) => {

      const result =
        await warehouseAPI.listConversations(signal)

      setConversations(result.conversations)
    },
    [],
  )


  useEffect(() => {

    const controller = new AbortController()

    warehouseAPI
      .listConversations(controller.signal)
      .then((result) => {

        if (!controller.signal.aborted) {

          setConversations(result.conversations)

        }
      })
      .catch((err: unknown) => {

        if (!controller.signal.aborted) {

          setError(getErrorMessage(err))

        }
      })

    return () => controller.abort()

  }, [])


  function beginOperation() {

    if (operationLock.current) {
      return false
    }

    operationLock.current = true

    setBusy(true)
    setError(null)

    return true
  }


  function finishOperation() {

    operationLock.current = false

    setBusy(false)
  }


  async function newConversation() {

    if (!beginOperation()) {
      return
    }

    try {

      const result =
        await warehouseAPI.createConversation()

      setActiveConversationId(
        result.conversation_id,
      )

      setTurns([])

      await refreshConversations()

    } catch (err) {

      setError(getErrorMessage(err))

    } finally {

      finishOperation()
    }
  }


  async function selectConversation(
    conversationId: string,
  ) {

    if (!beginOperation()) {
      return
    }

    try {

      const result =
        await warehouseAPI.getConversation(
          conversationId,
        )

      setActiveConversationId(
        conversationId,
      )

      setTurns(
        result.history.map((turn) => ({

          id: turn.request_id,

          query: turn.user_query,

          answer: turn.assistant_response,

          status: turn.status,

          executionMs: turn.execution_ms,

          contextUsed: turn.context_used,

          timestamp: turn.timestamp,

          response: responseCache.current.get(
            turn.request_id,
          ),
        })),
      )

    } catch (err) {

      setError(getErrorMessage(err))

    } finally {

      finishOperation()
    }
  }


  async function deleteConversation(
    conversationId: string,
  ) {

    if (!beginOperation()) {
      return
    }

    try {

      await warehouseAPI.deleteConversation(
        conversationId,
      )

      for (const [id, response] of responseCache.current) {

        if (
          response.conversation_id
          === conversationId
        ) {

          responseCache.current.delete(id)
        }
      }

      if (
        conversationId === activeConversationId
      ) {

        setActiveConversationId(null)
        setTurns([])
      }

      await refreshConversations()

    } catch (err) {

      setError(getErrorMessage(err))

    } finally {

      finishOperation()
    }
  }


  async function sendMessage(message: string) {

    const query = message.trim()

    if (
      !query ||
      query.length > 2000 ||
      !beginOperation()
    ) {
      return
    }

    setPendingQuery(query)

    try {

      let conversationId =
        activeConversationId

      if (!conversationId) {

        const title =
          query.length > 80
            ? `${query.slice(0, 77)}...`
            : query

        const created =
          await warehouseAPI.createConversation(
            title,
          )

        conversationId =
          created.conversation_id

        setActiveConversationId(
          conversationId,
        )

        setTurns([])
      }

      const result =
        await warehouseAPI.sendMessage({

          conversation_id: conversationId,

          message: query,
        })

      responseCache.current.set(
        result.request_id,
        result,
      )

      // Bound the browser's structured-response cache.
      while (
        responseCache.current.size > 50
      ) {

        const oldest =
          responseCache.current.keys().next().value

        if (oldest === undefined) {
          break
        }

        responseCache.current.delete(oldest)
      }

      setTurns((previous) => [

        ...previous,

        {
          id: result.request_id,

          query: result.original_query,

          answer: result.answer,

          status: result.status,

          executionMs: result.execution_ms,

          contextUsed: result.context_used,

          timestamp: new Date().toISOString(),

          response: result,
        },

      ].slice(-6))

      await refreshConversations()

    } catch (err) {

      setError(getErrorMessage(err))

    } finally {

      setPendingQuery(null)

      finishOperation()
    }
  }


  return {

    conversations,

    activeConversationId,

    turns,

    pendingQuery,

    busy,

    error,

    clearError: () => setError(null),

    refreshConversations,

    newConversation,

    selectConversation,

    deleteConversation,

    sendMessage,
  }
}