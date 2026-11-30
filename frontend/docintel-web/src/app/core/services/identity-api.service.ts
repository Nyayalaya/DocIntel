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
  SourceApplicationItem,
  TenantItem,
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
  }): Observable<TenantItem> {
    return this.unwrap(
      this.http.post<ApiResponse<TenantItem>>(`${this.config.apiBaseUrl}/tenants`, body),
    );
  }

  updateTenant(
    id: string,
    body: { name: string; display_name?: string; email?: string; contact_number?: string },
  ): Observable<TenantItem> {
    return this.unwrap(
      this.http.put<ApiResponse<TenantItem>>(`${this.config.apiBaseUrl}/tenants/${id}`, body),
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
  listSourceApplications(): Observable<SourceApplicationItem[]> {
    return this.unwrap(
      this.http.get<ApiResponse<SourceApplicationItem[]>>(`${this.config.apiBaseUrl}/source-applications`),
    );
  }

  createSourceApplication(body: {
    code: string;
    name: string;
    description?: string;
    authentication_type: string;
    allowed_operations: string[];
  }): Observable<SourceApplicationItem> {
    return this.unwrap(
      this.http.post<ApiResponse<SourceApplicationItem>>(`${this.config.apiBaseUrl}/source-applications`, body),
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

  createCredentials(id: string, label = 'default'): Observable<CredentialCreated> {
    return this.unwrap(
      this.http.post<ApiResponse<CredentialCreated>>(
        `${this.config.apiBaseUrl}/source-applications/${id}/credentials`,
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
