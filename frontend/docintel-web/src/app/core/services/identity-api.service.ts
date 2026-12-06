import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  CredentialCreated,
  PaginatedResponse,
  PermissionItem,
  RoleItem,
  SourceAppUsage,
  SourceApplicationItem,
  TenantFeatureFlag,
  TenantItem,
  TenantQuotas,
  UserDetailItem,
  WorkspaceItem,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class IdentityApiService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  private unwrap<T>(obs: Observable<ApiResponse<T>>): Observable<T> {
    return obs.pipe(map((res) => res.data as T));
  }

  // --- Tenants ---
  listTenants(search = '', page = 1, pageSize = 10): Observable<PaginatedResponse<TenantItem>> {
    let params = new HttpParams().set('page', page).set('page_size', pageSize);
    if (search.trim()) params = params.set('search', search.trim());
    return this.unwrap(
      this.http.get<ApiResponse<PaginatedResponse<TenantItem>>>(`${this.config.apiBaseUrl}/tenants`, { params }),
    );
  }

  createTenant(body: {
    code: string;
    name: string;
    display_name?: string;
    email?: string;
    contact_number?: string;
    owner_name?: string;
    owner_password?: string;
    settings_json?: Record<string, unknown>;
  }): Observable<TenantItem> {
    return this.unwrap(
      this.http.post<ApiResponse<TenantItem>>(`${this.config.apiBaseUrl}/tenants`, body),
    );
  }

  getTenant(id: string): Observable<TenantItem> {
    return this.unwrap(
      this.http.get<ApiResponse<TenantItem>>(`${this.config.apiBaseUrl}/tenants/${id}`),
    );
  }

  updateTenant(
    id: string,
    body: {
      name: string;
      display_name?: string;
      email?: string;
      contact_number?: string;
      owner_name?: string;
      owner_password?: string;
      settings_json?: Record<string, unknown>;
    },
  ): Observable<TenantItem> {
    return this.unwrap(
      this.http.put<ApiResponse<TenantItem>>(`${this.config.apiBaseUrl}/tenants/${id}`, body),
    );
  }

  deleteTenant(id: string): Observable<{ deleted: string }> {
    return this.unwrap(
      this.http.delete<ApiResponse<{ deleted: string }>>(`${this.config.apiBaseUrl}/tenants/${id}`),
    );
  }

  getTenantFeatures(tenantId: string): Observable<TenantFeatureFlag[]> {
    return this.unwrap(
      this.http.get<ApiResponse<TenantFeatureFlag[]>>(
        `${this.config.apiBaseUrl}/tenants/${tenantId}/features`,
      ),
    );
  }

  updateTenantFeatures(
    tenantId: string,
    features: Record<string, boolean>,
  ): Observable<TenantFeatureFlag[]> {
    return this.unwrap(
      this.http.put<ApiResponse<TenantFeatureFlag[]>>(
        `${this.config.apiBaseUrl}/tenants/${tenantId}/features`,
        { features },
      ),
    );
  }

  getTenantQuotas(tenantId?: string): Observable<TenantQuotas> {
    const url = tenantId
      ? `${this.config.apiBaseUrl}/tenants/${tenantId}/quotas`
      : `${this.config.apiBaseUrl}/tenants/me/quotas`;
    return this.unwrap(this.http.get<ApiResponse<TenantQuotas>>(url));
  }

  updateTenantQuotas(tenantId: string, max_users: number | null): Observable<TenantQuotas> {
    return this.unwrap(
      this.http.put<ApiResponse<TenantQuotas>>(
        `${this.config.apiBaseUrl}/tenants/${tenantId}/quotas`,
        { max_users },
      ),
    );
  }

  listSourceAppUsage(tenantId?: string): Observable<SourceAppUsage[]> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.get<ApiResponse<SourceAppUsage[]>>(
        `${this.config.apiBaseUrl}/source-applications/usage${q}`,
      ),
    );
  }

  setTenantStatus(id: string, is_active: boolean): Observable<TenantItem> {
    return this.unwrap(
      this.http.patch<ApiResponse<TenantItem>>(`${this.config.apiBaseUrl}/tenants/${id}/status`, { is_active }),
    );
  }

  listTenantUsers(tenantId: string): Observable<UserDetailItem[]> {
    return this.unwrap(
      this.http.get<ApiResponse<UserDetailItem[]>>(`${this.config.apiBaseUrl}/tenants/${tenantId}/users`),
    );
  }

  // --- Workspaces ---
  listWorkspaces(search = '', page = 1, pageSize = 10): Observable<PaginatedResponse<WorkspaceItem>> {
    let params = new HttpParams().set('page', page).set('page_size', pageSize);
    if (search.trim()) params = params.set('search', search.trim());
    return this.unwrap(
      this.http.get<ApiResponse<PaginatedResponse<WorkspaceItem>>>(`${this.config.apiBaseUrl}/workspaces`, { params }),
    );
  }

  createWorkspace(body: {
    code: string;
    name: string;
    description?: string;
    is_default: boolean;
  }): Observable<WorkspaceItem> {
    return this.unwrap(
      this.http.post<ApiResponse<WorkspaceItem>>(`${this.config.apiBaseUrl}/workspaces`, body),
    );
  }

  updateWorkspace(
    id: string,
    body: { name: string; description?: string; is_default: boolean },
  ): Observable<WorkspaceItem> {
    return this.unwrap(
      this.http.put<ApiResponse<WorkspaceItem>>(`${this.config.apiBaseUrl}/workspaces/${id}`, body),
    );
  }

  setWorkspaceStatus(id: string, is_active: boolean): Observable<WorkspaceItem> {
    return this.unwrap(
      this.http.patch<ApiResponse<WorkspaceItem>>(`${this.config.apiBaseUrl}/workspaces/${id}/status`, { is_active }),
    );
  }

  listTenantWorkspaces(tenantId: string): Observable<WorkspaceItem[]> {
    return this.unwrap(
      this.http.get<ApiResponse<WorkspaceItem[]>>(
        `${this.config.apiBaseUrl}/tenants/${tenantId}/workspaces`,
      ),
    );
  }

  createTenantUser(
    tenantId: string,
    body: {
      first_name: string;
      last_name: string;
      email: string;
      password: string;
      role_ids: string[];
      workspace_ids: string[];
    },
  ): Observable<UserDetailItem> {
    return this.unwrap(
      this.http.post<ApiResponse<UserDetailItem>>(
        `${this.config.apiBaseUrl}/tenants/${tenantId}/users`,
        body,
      ),
    );
  }

  // --- Users ---
  listUsers(search = '', page = 1, pageSize = 10): Observable<PaginatedResponse<UserDetailItem>> {
    let params = new HttpParams().set('page', page).set('page_size', pageSize);
    if (search.trim()) params = params.set('search', search.trim());
    return this.unwrap(
      this.http.get<ApiResponse<PaginatedResponse<UserDetailItem>>>(`${this.config.apiBaseUrl}/users`, { params }),
    );
  }

  createUser(body: {
    first_name: string;
    last_name: string;
    email: string;
    password: string;
    role_ids: string[];
    workspace_ids: string[];
  }): Observable<UserDetailItem> {
    return this.unwrap(
      this.http.post<ApiResponse<UserDetailItem>>(`${this.config.apiBaseUrl}/users`, body),
    );
  }

  inviteUser(body: {
    first_name: string;
    last_name: string;
    email: string;
    role_ids: string[];
    workspace_ids: string[];
  }): Observable<UserDetailItem> {
    return this.unwrap(
      this.http.post<ApiResponse<UserDetailItem>>(`${this.config.apiBaseUrl}/users/invitations`, body),
    );
  }

  updateUser(id: string, body: { first_name: string; last_name: string }): Observable<UserDetailItem> {
    return this.unwrap(
      this.http.put<ApiResponse<UserDetailItem>>(`${this.config.apiBaseUrl}/users/${id}`, body),
    );
  }

  setUserStatus(id: string, is_active: boolean): Observable<UserDetailItem> {
    return this.unwrap(
      this.http.patch<ApiResponse<UserDetailItem>>(`${this.config.apiBaseUrl}/users/${id}/status`, { is_active }),
    );
  }

  assignUserRoles(id: string, role_ids: string[]): Observable<{ message: string }> {
    return this.unwrap(
      this.http.put<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/users/${id}/roles`, { role_ids }),
    );
  }

  assignUserWorkspaces(id: string, workspace_ids: string[]): Observable<{ message: string }> {
    return this.unwrap(
      this.http.put<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/users/${id}/workspaces`, {
        workspace_ids,
      }),
    );
  }

  // --- Roles & Permissions ---
  listRoles(): Observable<RoleItem[]> {
    return this.unwrap(this.http.get<ApiResponse<RoleItem[]>>(`${this.config.apiBaseUrl}/roles`));
  }

  listPermissions(): Observable<PermissionItem[]> {
    return this.unwrap(this.http.get<ApiResponse<PermissionItem[]>>(`${this.config.apiBaseUrl}/permissions`));
  }

  createRole(body: {
    code: string;
    name: string;
    description?: string;
    permission_ids: string[];
  }): Observable<RoleItem> {
    return this.unwrap(this.http.post<ApiResponse<RoleItem>>(`${this.config.apiBaseUrl}/roles`, body));
  }

  updateRole(id: string, body: { name: string; description?: string; is_active: boolean }): Observable<RoleItem> {
    return this.unwrap(this.http.put<ApiResponse<RoleItem>>(`${this.config.apiBaseUrl}/roles/${id}`, body));
  }

  assignRolePermissions(id: string, permission_ids: string[]): Observable<RoleItem> {
    return this.unwrap(
      this.http.put<ApiResponse<RoleItem>>(`${this.config.apiBaseUrl}/roles/${id}/permissions`, { permission_ids }),
    );
  }

  // --- Source Applications ---
  listSourceApplications(tenantId?: string): Observable<SourceApplicationItem[]> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.get<ApiResponse<SourceApplicationItem[]>>(
        `${this.config.apiBaseUrl}/source-applications${q}`,
      ),
    );
  }

  createSourceApplication(
    body: {
      code: string;
      name: string;
      description?: string;
      authentication_type: string;
      allowed_operations: string[];
    },
    tenantId?: string,
  ): Observable<SourceApplicationItem> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.post<ApiResponse<SourceApplicationItem>>(
        `${this.config.apiBaseUrl}/source-applications${q}`,
        body,
      ),
    );
  }

  setSourceApplicationStatus(id: string, is_active: boolean): Observable<SourceApplicationItem> {
    return this.unwrap(
      this.http.patch<ApiResponse<SourceApplicationItem>>(
        `${this.config.apiBaseUrl}/source-applications/${id}/status`,
        { is_active },
      ),
    );
  }

  createCredentials(id: string, label = 'default', tenantId?: string): Observable<CredentialCreated> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.post<ApiResponse<CredentialCreated>>(
        `${this.config.apiBaseUrl}/source-applications/${id}/credentials${q}`,
        { label },
      ),
    );
  }

  revokeCredentials(id: string, credentialId?: string): Observable<{ message: string }> {
    const url = credentialId
      ? `${this.config.apiBaseUrl}/source-applications/${id}/revoke-credentials?credential_id=${credentialId}`
      : `${this.config.apiBaseUrl}/source-applications/${id}/revoke-credentials`;
    return this.unwrap(this.http.post<ApiResponse<{ message: string }>>(url, {}));
  }
}
