import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from './core/auth/auth.service';
import { UsersComponent } from './features/users/users.component';
import { AdminLayoutComponent } from './layouts/admin-layout/admin-layout.component';

describe('Phase 1 Multi-Tenant Auth & RBAC UI', () => {
  let auth: AuthService;
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AdminLayoutComponent, UsersComponent],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    auth = TestBed.inject(AuthService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('AuthService login stores tenants, workspaces, and permissions and supports switchContext', () => {
    auth.login('admin@docintel.local', 'Admin@123456').subscribe();
    const loginReq = httpMock.expectOne('/api/v1/auth/login');
    expect(loginReq.request.method).toBe('POST');
    loginReq.flush({
      success: true,
      traceId: 't1',
      error: null,
      data: {
        user: {
          id: 'u1',
          first_name: 'Admin',
          last_name: 'User',
          email: 'admin@docintel.local',
          is_active: true,
          email_verified: true,
        },
        tenant_id: 'ten-1',
        workspace_id: 'ws-1',
        roles: ['tenant_admin'],
        permissions: ['tenant.read', 'workspace.read', 'user.read'],
        tenants: [
          { id: 'ten-1', code: 't1', name: 'Tenant 1', is_active: true },
          { id: 'ten-2', code: 't2', name: 'Tenant 2', is_active: true },
        ],
        workspaces: [{ id: 'ws-1', code: 'w1', name: 'Workspace 1', is_default: true, is_active: true }],
        csrf_token: 'csrf-123',
      },
    });

    expect(auth.isAuthenticated()).toBe(true);
    expect(auth.activeTenantId()).toBe('ten-1');
    expect(auth.hasPermission('user.read')).toBe(true);
    expect(auth.hasPermission('tenant.manage')).toBe(false);

    auth.switchContext('ten-2').subscribe();
    const switchReq = httpMock.expectOne('/api/v1/auth/switch-context');
    expect(switchReq.request.body).toEqual({ tenant_id: 'ten-2', workspace_id: null });
    switchReq.flush({
      success: true,
      traceId: 't2',
      error: null,
      data: {
        user: {
          id: 'u1',
          first_name: 'Admin',
          last_name: 'User',
          email: 'admin@docintel.local',
          is_active: true,
          email_verified: true,
        },
        tenant_id: 'ten-2',
        workspace_id: 'ws-2',
        roles: ['read_only'],
        permissions: ['workspace.read'],
        tenants: [
          { id: 'ten-1', code: 't1', name: 'Tenant 1', is_active: true },
          { id: 'ten-2', code: 't2', name: 'Tenant 2', is_active: true },
        ],
        workspaces: [{ id: 'ws-2', code: 'w2', name: 'Workspace 2', is_default: true, is_active: true }],
      },
    });

    expect(auth.activeTenantId()).toBe('ten-2');
    expect(auth.activeWorkspaceId()).toBe('ws-2');
    expect(auth.hasPermission('user.read')).toBe(false);
  });

  it('AdminLayoutComponent filters navigation items by backend permissions', () => {
    auth.session.set({
      subject: 'reviewer@docintel.local',
      tenant_id: 'ten-1',
      workspace_id: 'ws-1',
      source_application_id: null,
      roles: ['document_reviewer'],
      permissions: ['document.read', 'document.review'],
      auth_type: 'jwt',
    });

    const fixture = TestBed.createComponent(AdminLayoutComponent);
    const routes = fixture.componentInstance.visibleNavItems().map((i) => i.route);
    expect(routes).toContain('/dashboard');
    expect(routes).toContain('/document-review');
    expect(routes).not.toContain('/tenants');
    expect(routes).not.toContain('/users');
    expect(routes).not.toContain('/roles-permissions');
  });

  it('UsersComponent validates user creation form', () => {
    const fixture = TestBed.createComponent(UsersComponent);
    const comp = fixture.componentInstance;
    comp.openCreate();
    expect(comp.form.invalid).toBe(true);

    comp.form.patchValue({
      firstName: 'Jane',
      lastName: 'Doe',
      email: 'jane@docintel.local',
      password: 'Password@123',
    });
    expect(comp.form.valid).toBe(true);
  });
});
