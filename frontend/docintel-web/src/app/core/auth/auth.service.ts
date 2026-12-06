import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, map, of, tap } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  AuthSessionOut,
  SessionInfo,
  TenantSummary,
  UserProfile,
  WorkspaceOption,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  private readonly accessTokenSignal = signal<string | null>(null);
  private readonly csrfTokenSignal = signal<string | null>(null);
  readonly currentUser = signal<UserProfile | null>(null);
  readonly session = signal<SessionInfo | null>(null);
  readonly tenants = signal<TenantSummary[]>([]);
  readonly activeTenantId = signal<string>('');
  readonly workspaces = signal<WorkspaceOption[]>([]);
  readonly activeWorkspaceId = signal<string>('');

  readonly isAuthenticated = computed(() => this.session() !== null);
  readonly permissions = computed(() => this.session()?.permissions ?? []);
  readonly enabledFeatures = signal<string[]>([]);

  getAccessToken(): string | null {
    return this.accessTokenSignal();
  }

  getCsrfToken(): string | null {
    if (this.csrfTokenSignal()) {
      return this.csrfTokenSignal();
    }
    if (typeof document !== 'undefined') {
      const match = document.cookie.match(/(?:^|;\s*)docintel_csrf_token=([^;]+)/);
      return match ? decodeURIComponent(match[1]) : null;
    }
    return null;
  }

  hasPermission(permission: string): boolean {
    const perms = this.permissions();
    return perms.includes('*') || perms.includes(permission);
  }

  hasFeature(featureKey: string): boolean {
    if (this.hasPermission('tenant.manage')) {
      return true;
    }
    const features = this.enabledFeatures();
    if (features.length === 0) {
      return false;
    }
    return features.includes(featureKey);
  }

  private applyAuthSession(out: AuthSessionOut, authType = 'jwt'): void {
    if (out.access_token) {
      this.accessTokenSignal.set(out.access_token);
    }
    if (out.csrf_token) {
      this.csrfTokenSignal.set(out.csrf_token);
    }
    this.enabledFeatures.set(out.enabled_features ?? []);
    this.currentUser.set(out.user);
    this.tenants.set(out.tenants);
    this.activeTenantId.set(out.tenant_id);
    this.workspaces.set(out.workspaces);
    this.activeWorkspaceId.set(out.workspace_id ?? '');
    this.session.set({
      subject: out.user.email,
      tenant_id: out.tenant_id,
      workspace_id: out.workspace_id,
      source_application_id: null,
      roles: out.roles,
      permissions: out.permissions,
      auth_type: authType,
    });
  }

  login(email: string, password: string, tenantId?: string, workspaceId?: string): Observable<AuthSessionOut | null> {
    return this.http
      .post<ApiResponse<AuthSessionOut>>(`${this.config.apiBaseUrl}/auth/login`, {
        email,
        password,
        tenant_id: tenantId ?? null,
        workspace_id: workspaceId ?? null,
      })
      .pipe(
        map((res) => (res.success && res.data ? res.data : null)),
        tap((data) => {
          if (data) this.applyAuthSession(data);
        }),
      );
  }

  refresh(): Observable<AuthSessionOut | null> {
    return this.http
      .post<ApiResponse<AuthSessionOut>>(`${this.config.apiBaseUrl}/auth/refresh`, {})
      .pipe(
        map((res) => (res.success && res.data ? res.data : null)),
        tap((data) => {
          if (data) this.applyAuthSession(data);
        }),
      );
  }

  loadMe(): Observable<AuthSessionOut | null> {
    return this.http.get<ApiResponse<AuthSessionOut>>(`${this.config.apiBaseUrl}/auth/me`).pipe(
      map((res) => (res.success && res.data ? res.data : null)),
      tap((data) => {
        if (data) this.applyAuthSession(data);
      }),
      catchError(() => of(null)),
    );
  }

  switchContext(tenantId: string, workspaceId?: string | null): Observable<AuthSessionOut | null> {
    return this.http
      .post<ApiResponse<AuthSessionOut>>(`${this.config.apiBaseUrl}/auth/switch-context`, {
        tenant_id: tenantId,
        workspace_id: workspaceId ?? null,
      })
      .pipe(
        map((res) => (res.success && res.data ? res.data : null)),
        tap((data) => {
          if (data) this.applyAuthSession(data);
        }),
      );
  }

  setActiveWorkspace(workspaceId: string): void {
    const tenantId = this.activeTenantId();
    if (tenantId) {
      this.switchContext(tenantId, workspaceId).subscribe();
    } else {
      this.activeWorkspaceId.set(workspaceId);
    }
  }

  forgotPassword(email: string): Observable<string> {
    return this.http
      .post<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/auth/forgot-password`, { email })
      .pipe(map((res) => res.data?.message ?? 'Request submitted.'));
  }

  resetPassword(token: string, newPassword: string): Observable<string> {
    return this.http
      .post<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/auth/reset-password`, {
        token,
        new_password: newPassword,
      })
      .pipe(map((res) => res.data?.message ?? 'Password reset.'));
  }

  changePassword(currentPassword: string, newPassword: string): Observable<string> {
    return this.http
      .post<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/auth/change-password`, {
        current_password: currentPassword,
        new_password: newPassword,
      })
      .pipe(map((res) => res.data?.message ?? 'Password changed.'));
  }

  verifyEmail(token: string): Observable<string> {
    return this.http
      .post<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/auth/verify-email`, { token })
      .pipe(map((res) => res.data?.message ?? 'Email verified.'));
  }

  acceptInvitation(payload: {
    token: string;
    new_password: string;
    first_name?: string;
    last_name?: string;
  }): Observable<string> {
    return this.http
      .post<ApiResponse<{ message: string }>>(`${this.config.apiBaseUrl}/auth/accept-invitation`, payload)
      .pipe(map((res) => res.data?.message ?? 'Invitation accepted.'));
  }

  loadSession(): Observable<SessionInfo | null> {
    return this.http
      .get<ApiResponse<SessionInfo>>(`${this.config.apiBaseUrl}/auth/session`)
      .pipe(
        map((res) => res.data),
        tap((session) => {
          this.session.set(session);
          this.enabledFeatures.set(session?.enabled_features ?? []);
        }),
        catchError(() => {
          this.session.set(null);
    this.enabledFeatures.set([]);
          return of(null);
        }),
      );
  }

  loginWithDevToken(subject = 'admin@docintel.local'): Observable<boolean> {
    return this.http
      .post<ApiResponse<{ access_token: string; token_type: string }>>(
        `${this.config.apiBaseUrl}/auth/dev-token`,
        { subject },
      )
      .pipe(
        tap((res) => {
          if (res.success && res.data?.access_token) {
            this.accessTokenSignal.set(res.data.access_token);
          }
        }),
        map((res) => Boolean(res.success && res.data?.access_token)),
      );
  }

  clearSessionState(): void {
    this.accessTokenSignal.set(null);
    this.csrfTokenSignal.set(null);
    this.currentUser.set(null);
    this.session.set(null);
    this.enabledFeatures.set([]);
    this.tenants.set([]);
    this.workspaces.set([]);
    this.activeTenantId.set('');
    this.activeWorkspaceId.set('');
  }

  logout(): void {
    this.http.post(`${this.config.apiBaseUrl}/auth/logout`, {}).pipe(catchError(() => of(null))).subscribe();
    this.clearSessionState();
  }
}
