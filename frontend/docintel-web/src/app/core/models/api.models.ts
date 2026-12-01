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

export interface PreviewPage {
  page_number: number;
  detected_content_type: string;
  selected_engine: string;
  text: string;
  tables: Array<{ table_index: number; rows: string[][] }>;
  layout?: { region_count?: number; engine?: string } | null;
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
