export interface ErrorDetail {
  code: string;
  message: string;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T | null;
  error: ErrorDetail | null;
  traceId: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface HealthPayload {
  status: string;
  service: string;
  version: string;
  environment: string;
  checks: Record<string, string>;
}

export interface SystemInfo {
  product: string;
  full_name: string;
  tagline: string;
  version: string;
  api_prefix: string;
  rag_enabled: boolean;
  ocr_provider: string;
  llm_provider: string;
}

export interface SessionInfo {
  subject: string;
  tenant_id: string;
  workspace_id: string | null;
  source_application_id: string | null;
  roles: string[];
  permissions: string[];
  enabled_features?: string[];
  auth_type: string;
}

export interface UserProfile {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  is_active: boolean;
  email_verified: boolean;
  last_login_at_utc?: string | null;
}

export interface TenantSummary {
  id: string;
  code: string;
  name: string;
  display_name?: string | null;
  is_active: boolean;
}

export interface WorkspaceOption {
  id: string;
  tenant_id?: string;
  name: string;
  code: string;
  is_default?: boolean;
  is_active?: boolean;
}

export interface AuthSessionOut {
  user: UserProfile;
  tenant_id: string;
  workspace_id: string | null;
  roles: string[];
  permissions: string[];
  enabled_features?: string[];
  tenants: TenantSummary[];
  workspaces: WorkspaceOption[];
  csrf_token?: string | null;
  access_token?: string | null;
}

export interface TenantItem {
  id: string;
  code: string;
  name: string;
  display_name?: string | null;
  email?: string | null;
  contact_number?: string | null;
  settings_json?: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  created_by?: string | null;
  updated_by?: string | null;
}

export interface WorkspaceItem {
  id: string;
  tenant_id: string;
  code: string;
  name: string;
  description?: string | null;
  is_default: boolean;
  settings_json?: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  created_by?: string | null;
  updated_by?: string | null;
}

export interface UserDetailItem {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  is_active: boolean;
  email_verified: boolean;
  last_login_at_utc?: string | null;
  created_at: string;
  updated_at: string;
  created_by?: string | null;
  updated_by?: string | null;
  roles: string[];
  role_ids: string[];
  workspace_ids: string[];
}

export interface PermissionItem {
  id: string;
  code: string;
  name: string;
  category: string;
  description?: string | null;
}

export interface RoleItem {
  id: string;
  tenant_id?: string | null;
  code: string;
  name: string;
  description?: string | null;
  is_system: boolean;
  is_active: boolean;
  permissions: PermissionItem[];
}

export interface CredentialMetadata {
  id: string;
  client_id?: string | null;
  label?: string | null;
  credential_type: string;
  is_active: boolean;
  expires_at_utc?: string | null;
  revoked_at_utc?: string | null;
  last_used_at_utc?: string | null;
  created_at: string;
  created_by?: string | null;
  updated_by?: string | null;
}

export interface CredentialCreated extends CredentialMetadata {
  client_secret: string;
}

export interface SourceApplicationItem {
  id: string;
  tenant_id: string;
  code: string;
  name: string;
  description?: string | null;
  authentication_type: string;
  allowed_operations: string[];
  is_active: boolean;
  created_at: string;
  created_by?: string | null;
  updated_by?: string | null;
  credentials: CredentialMetadata[];
}

export type DocumentStatus =
  | 'Uploaded'
  | 'Queued'
  | 'Processing'
  | 'Processed'
  | 'Review Required'
  | 'Failed';

export interface OcrWarning {
  page: number;
  text: string;
  confidence: number;
  bbox?: number[] | null;
  reason: string;
}

export interface PreviewPage {
  page_number: number;
  detected_content_type: string;
  selected_engine: string;
  text: string;
  tables: Array<{ table_index: number; rows: string[][]; html?: string }>;
  layout?: { region_count?: number; engine?: string } | null;
  low_confidence_spans?: Array<{ text: string; confidence: number; bbox?: number[] }>;
  width?: number | null;
  height?: number | null;
}

export interface DocumentPreviewExtract {
  original_file_name: string;
  content_type: string;
  file_size: number;
  sha256: string;
  page_count: number;
  pages: PreviewPage[];
  combined_text: string;
  structured_markdown?: string;
  ocr_warnings?: OcrWarning[];
  idp_data?: Record<string, unknown> | null;
}

export interface DocumentRecord {
  id: string;
  tenant_id: string;
  workspace_id?: string | null;
  original_file_name: string;
  content_type: string;
  file_size: number;
  sha256: string;
  document_type_hint?: string | null;
  status: string;
  submitted_by: string;
  created_at: string;
  updated_at: string;
  created_by?: string | null;
  updated_by?: string | null;
}

export interface DocumentDetailPage {
  page_number: number;
  detected_content_type: string;
  selected_engine: string;
  extraction_result: {
    text?: string;
    tables?: Array<{ table_index?: number; rows?: string[][] }>;
  };
}

export interface DocumentDetail extends DocumentRecord {
  pages: DocumentDetailPage[];
}

export interface DocumentTypeCount {
  document_type: string;
  count: number;
  pct: number;
}

export interface DocumentSummary {
  total_documents: number;
  processed_documents: number;
  processing_in_progress: number;
  pending_review: number;
  failed_processing: number;
  avg_processing_seconds: number | null;
  type_breakdown: DocumentTypeCount[];
  recent_documents: DocumentRecord[];
}

export interface DocumentTypeItem {
  id: string;
  tenant_id?: string | null;
  code: string;
  name: string;
  description?: string | null;
  industry_pack_code?: string | null;
  is_active: boolean;
}

export type FieldDataType = 'string' | 'number' | 'integer' | 'boolean';

export interface SchemaHeaderFieldRule {
  attributeName: string;
  dataType: FieldDataType;
  sourceLabel?: string;
  regex?: string;
  defaultValue?: string | number | boolean | null;
}

export interface SchemaLineItemColumnRule {
  attributeName: string;
  sourceHeader?: string;
  columnIndex?: number | null;
  dataType: FieldDataType;
}

export interface SchemaSectionMarker {
  marker: string;
  attributeName: string;
  value: string;
  defaultValue?: string;
}

export interface SchemaDefinition {
  headerFields: SchemaHeaderFieldRule[];
  lineItems?: {
    arrayAttributeName: string;
    sectionMarkers?: SchemaSectionMarker[];
    rowRegex?: string;
    columns: SchemaLineItemColumnRule[];
  } | null;
}

export interface ExtractionSchemaItem {
  id: string;
  tenant_id?: string | null;
  document_type_id: string;
  schema_code: string;
  version: string;
  schema_definition: SchemaDefinition;
  extraction_instructions?: string | null;
  status: string;
  created_at: string;
}

export interface MapDocumentResult {
  document_id: string;
  schema_id: string;
  saved: boolean;
  extraction_id?: string | null;
  version?: number | null;
  result_json: Record<string, unknown>;
}

export interface ExtractionResultItem {
  id: string;
  tenant_id: string;
  document_id: string;
  extraction_schema_id: string;
  schema_version: string;
  result_json: Record<string, unknown>;
  validation_status: string;
  review_status: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export type StorageProviderType = 'platform_managed' | 'google_drive' | 's3' | 'azure_blob';

export interface StorageProfileItem {
  id: string;
  tenant_id: string;
  provider_type: StorageProviderType;
  display_name: string;
  manage_by_platform: boolean;
  is_default: boolean;
  config_json: Record<string, unknown>;
  has_credentials: boolean;
  last_tested_at_utc?: string | null;
  last_test_status?: string | null;
  last_test_message?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface StorageProfileCreateRequest {
  provider_type: StorageProviderType;
  display_name: string;
  manage_by_platform: boolean;
  is_default: boolean;
  config_json: Record<string, unknown>;
  credentials?: Record<string, unknown>;
}

export interface StorageHealthResult {
  ok: boolean;
  provider: string;
  status_code?: number;
  message: string;
}

export interface SemanticSearchHit {
  id: string;
  document_id: string;
  workspace_id?: string | null;
  page_number: number;
  chunk_index: number;
  section_title?: string | null;
  chunk_type: string;
  content_text: string;
  metadata?: Record<string, unknown>;
  score: number;
}

export interface RagCitation {
  chunk_id: string;
  document_id: string;
  page_number: number;
  section_title?: string | null;
  file_name?: string | null;
  score: number;
  snippet: string;
}

export interface RagAskResponse {
  answer: string;
  citations: RagCitation[];
  model_used: string;
  retrieved_count: number;
}

export interface TenantKbConfig {
  enabled: boolean;
  auto_index_on_ingest: boolean;
  llm_provider: string;
  top_k_default: number;
}

export interface WatchedFolderItem {
  id: string;
  tenant_id: string;
  display_name: string;
  folder_path: string;
  processed_folder_path?: string | null;
  document_type_hint?: string | null;
  platform_code?: string | null;
  poll_interval_seconds: number;
  is_active: boolean;
  last_polled_at_utc?: string | null;
  last_error?: string | null;
}

export interface IntegrationDocumentTelemetry {
  document_id: string;
  external_document_id?: string | null;
  original_file_name: string;
  document_type?: string | null;
  status: string;
  processing_status: string;
  started_at_utc?: string | null;
  completed_at_utc?: string | null;
  duration_ms?: number | null;
  data_exposed_status: string;
  first_exposed_at_utc?: string | null;
  last_exposed_at_utc?: string | null;
}

export interface TenantFeatureFlag {
  key: string;
  category: string;
  label: string;
  description: string;
  default: boolean;
  enabled: boolean;
}

export interface TenantQuotas {
  max_users: number | null;
  active_users: number;
  remaining_users: number | null;
}

export interface SourceAppUsage {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
  allowed_operations: string[];
  documents_count: number;
  total_bytes_consumed: number;
  last_used_at_utc?: string | null;
}

export interface PlatformOverview {
  kpis: {
    total_tenants: number;
    active_tenants: number;
    total_documents: number;
    running_jobs: number;
    pending_outbox: number;
    dead_letter_outbox: number;
  };
  providers: {
    ocr_primary: string;
    ocr_fallback: string;
    llm_primary: string;
    llm_fallback: string;
    registered_llms: string[];
    embedding_provider: string;
    embedding_model: string;
    vector_store: string;
  };
}
