import type {
  APIErrorResponse,
  HealthResponse,
  ReadinessResponse,
  ConversationSummary,
  ConversationDetail,
  ConversationListResponse,
  ChatRequest,
  ChatResponse,
  DashboardResponse,
  ToolsResponse,
  SystemInfoResponse,
} from '../types/api'


export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  'http://127.0.0.1:8000'
).replace(/\/+$/, '')

const API_PREFIX = '/api/v1'


export class APIError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null

  constructor(
    message: string,
    status: number,
    code: string,
    requestId: string | null = null,
  ) {
    super(message)

    this.name = 'APIError'
    this.status = status
    this.code = code
    this.requestId = requestId
  }
}


interface RequestOptions {
  method?: 'GET' | 'POST' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  acceptStatuses?: number[]
}


async function request<T>(
  endpoint: string,
  options: RequestOptions = {},
): Promise<T> {

  const headers = new Headers({
    Accept: 'application/json',
  })

  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response

  try {

    response = await fetch(
      `${API_BASE_URL}${endpoint}`,
      {
        method: options.method ?? 'GET',
        headers,
        signal: options.signal,

        body: options.body !== undefined
          ? JSON.stringify(options.body)
          : undefined,

        cache: 'no-store',
      },
    )

  } catch (error) {

    if (
      error instanceof Error &&
      error.name === 'AbortError'
    ) {
      throw error
    }

    throw new APIError(
      'Unable to connect to the Warehouse Copilot backend.',
      0,
      'CONNECTION_ERROR',
    )
  }

  const accepted =
    response.ok ||
    options.acceptStatuses?.includes(response.status)

  if (!accepted) {

    const requestId =
      response.headers.get('X-Request-ID')

    let payload: APIErrorResponse | null = null

    try {
      payload = await response.json()
    } catch {
      // A non-JSON HTTP error uses the fallback message.
    }

    throw new APIError(
      payload?.error?.message ??
        `Request failed with HTTP ${response.status}.`,

      response.status,

      payload?.error?.code ?? 'HTTP_ERROR',

      payload?.error?.request_id ?? requestId,
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  try {

    return await response.json() as T

  } catch {

    throw new APIError(
      'The backend returned an invalid JSON response.',
      response.status,
      'INVALID_RESPONSE',
      response.headers.get('X-Request-ID'),
    )
  }
}


// ==========================================
// Public API functions
// ==========================================

export const warehouseAPI = {

  getHealth(signal?: AbortSignal) {

    return request<HealthResponse>(
      '/health',
      { signal },
    )
  },


  getReadiness(signal?: AbortSignal) {

    return request<ReadinessResponse>(
      '/ready',
      {
        signal,
        acceptStatuses: [503],
      },
    )
  },


  getSystemInfo(signal?: AbortSignal) {

    return request<SystemInfoResponse>(
      `${API_PREFIX}/system/info`,
      { signal },
    )
  },


  getTools(signal?: AbortSignal) {

    return request<ToolsResponse>(
      `${API_PREFIX}/tools`,
      { signal },
    )
  },


  createConversation(
    title = 'New investigation',
  ) {

    return request<ConversationSummary>(
      `${API_PREFIX}/conversations`,
      {
        method: 'POST',
        body: { title },
      },
    )
  },


  listConversations(signal?: AbortSignal) {

    return request<ConversationListResponse>(
      `${API_PREFIX}/conversations`,
      { signal },
    )
  },


  getConversation(
    conversationId: string,
    signal?: AbortSignal,
  ) {

    return request<ConversationDetail>(
      `${API_PREFIX}/conversations/` +
        encodeURIComponent(conversationId),
      { signal },
    )
  },


  deleteConversation(conversationId: string) {

    return request<void>(
      `${API_PREFIX}/conversations/` +
        encodeURIComponent(conversationId),
      {
        method: 'DELETE',
      },
    )
  },


  sendMessage(
    payload: ChatRequest,
    signal?: AbortSignal,
  ) {

    return request<ChatResponse>(
      `${API_PREFIX}/chat`,
      {
        method: 'POST',
        body: payload,
        signal,
      },
    )
  },


  getDashboard(
    warehouse?: string,
    signal?: AbortSignal,
  ) {

    const params = new URLSearchParams()

    if (warehouse?.trim()) {
      params.set('warehouse', warehouse.trim())
    }

    const query = params.toString()

    return request<DashboardResponse>(
      `${API_PREFIX}/dashboard` +
        (query ? `?${query}` : ''),
      { signal },
    )
  },
}