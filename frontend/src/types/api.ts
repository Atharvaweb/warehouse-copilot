export type InvestigationStatus =
  | 'completed'
  | 'partial'
  | 'clarification_required'
  | 'insufficient_evidence'
  | 'limit_reached'
  | 'failed'

export type ToolStatus =
  | 'success'
  | 'no_results'
  | 'insufficient_evidence'
  | 'error'
  | 'rejected'

export type EvidenceSource =
  | 'database'
  | 'machine_learning'
  | 'sop'

export type ReadinessStatus =
  | 'ready'
  | 'degraded'
  | 'not_ready'


// ==========================================
// System
// ==========================================

export interface HealthResponse {
  status: string
  service: string
  version: string
}

export interface DependencyStatus {
  name: string
  status: 'available' | 'unavailable'
  required: boolean
  message: string
  execution_ms: number
}

export interface ReadinessResponse {
  status: ReadinessStatus
  dependencies: DependencyStatus[]
  execution_ms: number
  synthetic_data: boolean
  check_type: string
  limitations: string[]
}


// ==========================================
// Conversations
// ==========================================

export interface ConversationSummary {
  conversation_id: string
  title: string
  created_at: string
  updated_at: string
  turn_count: number
}

export interface ConversationTurn {
  request_id: string
  user_query: string
  resolved_query: string
  context_used: boolean
  assistant_response: string
  status: InvestigationStatus
  timestamp: string
  execution_ms: number
}

export interface ConversationDetail
  extends ConversationSummary {
  history: ConversationTurn[]
}

export interface ConversationListResponse {
  conversations: ConversationSummary[]
  total: number
}


// ==========================================
// Chat and intelligence
// ==========================================

export interface ChatRequest {
  conversation_id: string
  message: string
}

export interface Evidence {
  evidence_id: string
  source_type: EvidenceSource
  tool_name: string
  reference: string
  content: Record<string, unknown>
  synthetic: boolean
}

export interface ToolActivity {
  call_id: string
  tool_name: string
  arguments: Record<string, unknown>
  status: ToolStatus
  started_at: string
  execution_ms: number
  error: string | null
}

export interface ChatResponse {
  request_id: string
  conversation_id: string
  original_query: string
  resolved_query: string
  context_used: boolean
  answer: string
  status: InvestigationStatus
  evidence: Evidence[]
  citations: string[]
  tool_activity: ToolActivity[]
  warnings: string[]
  errors: string[]
  tool_call_count: number
  iteration_count: number
  execution_ms: number
  synthetic_data: boolean
}


// ==========================================
// Operational dashboard
// ==========================================

export interface DashboardOverview {
  warehouses: number
  storage_locations: number
  material_skus: number
  inventory_positions: number
  positive_stock_positions: number
  customer_orders: number
  stock_discrepancies: number
  unresolved_discrepancies: number
  unresolved_critical_discrepancies: number
  stock_movements: number
}

export interface OrderStatusMetric {
  status: string
  order_count: number
}

export interface DiscrepancyMetric {
  severity: string
  total: number
  unresolved: number
  resolved: number
}

export interface PickingTaskMetric {
  status: string
  task_count: number
}

export interface InventoryStatusMetric {
  stock_status: string
  inventory_positions: number
}

export interface DeliveryPerformance {
  matured_orders: number
  on_time_orders: number
  late_or_incomplete_orders: number
  censored_orders: number
  observed_through: string
  on_time_delivery_rate: number | null
  late_or_incomplete_rate: number | null
}

export interface DashboardResponse {
  status: string
  warehouse_filter: string | null
  overview: DashboardOverview
  order_statuses: OrderStatusMetric[]
  discrepancies: DiscrepancyMetric[]
  picking_tasks: PickingTaskMetric[]
  inventory_statuses: InventoryStatusMetric[]
  delivery_performance: DeliveryPerformance
  execution_ms: number
  interpretation_notes: string[]
}


// ==========================================
// Registered tools
// ==========================================

export interface RegisteredTool {
  name: string
  description: string
  input_schema: Record<string, unknown>
  read_only: boolean
}

export interface ToolsResponse {
  tools: RegisteredTool[]
  total: number
}


// ==========================================
// Application metadata
// ==========================================

export interface SystemInfoResponse {
  application: {
    name: string
    version: string
    environment: string
    api_prefix: string
  }

  dataset: {
    synthetic: boolean
    start_at: string
    end_at: string
    read_only_operations: boolean
  }

  agent: {
    llm_model: string
    routing_strategy: string
    response_strategy: string
    registered_tools: number
    max_iterations: number
    max_tool_calls: number
    max_tool_calls_per_iteration: number
    max_query_length: number
  }

  conversations: {
    storage: string
    active_conversations: number
    max_conversations: number
    max_history_messages: number
    ttl_minutes: number
    max_concurrent_investigations: number
  }

  capabilities: Record<string, boolean>
}


// ==========================================
// API errors
// ==========================================

export interface APIErrorDetail {
  code: string
  message: string
  request_id: string | null
  details?: {
    field: string
    type: string
  }[]
}

export interface APIErrorResponse {
  error: APIErrorDetail
}