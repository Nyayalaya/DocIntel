import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatListModule } from '@angular/material/list';
import { MatMenuModule } from '@angular/material/menu';
import { MatSelectModule } from '@angular/material/select';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { AuthService } from '../../core/auth/auth.service';
import { HealthService } from '../../core/services/health.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

interface NavItem {
  label: string;
  route: string;
  icon: string;
  permission?: string;
  feature?: string;
  scope?: 'platform' | 'tenant' | 'both';
}

@Component({
  selector: 'di-admin-layout',
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    MatSidenavModule,
    MatToolbarModule,
    MatListModule,
    MatIconModule,
    MatButtonModule,
    MatSelectModule,
    MatFormFieldModule,
    MatInputModule,
    MatMenuModule,
    StatusBadgeComponent,
  ],
  template: `
    <mat-sidenav-container class="di-shell">
      <mat-sidenav mode="side" [opened]="sidebarOpen()" class="di-sidenav">
        <div class="di-brand">
          <div class="di-brand-mark">DI</div>
          <div>
            <div class="di-brand-name">DocIntel™</div>
            <div class="di-brand-sub">Document Intelligence</div>
          </div>
        </div>

        <mat-nav-list class="di-nav-list">
          @for (item of visibleNavItems(); track item.route) {
            <a
              mat-list-item
              [routerLink]="item.route"
              routerLinkActive="di-nav-active"
              class="di-nav-item"
            >
              <mat-icon matListItemIcon>{{ item.icon }}</mat-icon>
              <span matListItemTitle>{{ item.label }}</span>
            </a>
          }
        </mat-nav-list>
      </mat-sidenav>

      <mat-sidenav-content class="di-main">
        <mat-toolbar class="di-topbar">
          <button mat-icon-button (click)="sidebarOpen.set(!sidebarOpen())" aria-label="Toggle navigation">
            <mat-icon>menu</mat-icon>
          </button>

          @if (auth.tenants().length > 0) {
            <mat-form-field appearance="outline" class="di-ws-select" subscriptSizing="dynamic">
              <mat-select
                [value]="auth.activeTenantId()"
                (selectionChange)="onTenantChange($event.value)"
                aria-label="Tenant selector"
              >
                @for (t of auth.tenants(); track t.id) {
                  <mat-option [value]="t.id">{{ t.display_name || t.name }}</mat-option>
                }
              </mat-select>
            </mat-form-field>
          }

          <mat-form-field appearance="outline" class="di-ws-select" subscriptSizing="dynamic">
            <mat-select
              [value]="auth.activeWorkspaceId()"
              (selectionChange)="auth.setActiveWorkspace($event.value)"
              aria-label="Workspace selector"
            >
              @for (ws of auth.workspaces(); track ws.id) {
                <mat-option [value]="ws.id">{{ ws.name }}</mat-option>
              }
            </mat-select>
          </mat-form-field>

          <div class="di-search-box">
            <mat-icon>search</mat-icon>
            <input type="search" placeholder="Search documents, jobs, schemas..." aria-label="Global search" />
          </div>

          <span class="di-spacer"></span>

          <a routerLink="/system-settings" class="di-health-link" title="Backend health status">
            <di-status-badge [status]="health.backendReachable() ? 'Alive' : 'Unavailable'" />
          </a>

          <button mat-icon-button aria-label="Notifications">
            <mat-icon>notifications</mat-icon>
          </button>
          <button mat-icon-button routerLink="/system-settings" aria-label="Help">
            <mat-icon>help_outline</mat-icon>
          </button>

          <button mat-button [matMenuTriggerFor]="userMenu" class="di-user-btn">
            <mat-icon>account_circle</mat-icon>
            <span>{{ auth.session()?.subject || 'User' }}</span>
          </button>
          <mat-menu #userMenu="matMenu">
            <div class="di-menu-meta">
              <div><strong>Tenant:</strong> {{ auth.session()?.tenant_id }}</div>
              <div><strong>Roles:</strong> {{ auth.session()?.roles?.join(', ') }}</div>
            </div>
            <button mat-menu-item routerLink="/change-password">
              <mat-icon>lock</mat-icon>
              <span>Change Password</span>
            </button>
            <button mat-menu-item (click)="logout()">
              <mat-icon>logout</mat-icon>
              <span>Sign out</span>
            </button>
          </mat-menu>
        </mat-toolbar>

        <main class="di-content">
          <router-outlet />
        </main>
      </mat-sidenav-content>
    </mat-sidenav-container>
  `,
  styles: `
    .di-shell { height: 100vh; }
    .di-sidenav {
      width: 256px;
      background: var(--di-sidebar-bg);
      color: #e2e8f0;
      border-right: none;
      --mat-list-list-item-label-text-color: #e2e8f0;
      --mat-list-list-item-hover-label-text-color: #ffffff;
      --mat-list-list-item-focus-label-text-color: #ffffff;
      --mat-list-list-item-leading-icon-color: #94a3b8;
      --mat-list-list-item-hover-leading-icon-color: #ffffff;
      --mdc-list-list-item-label-text-color: #e2e8f0;
      --mdc-list-list-item-leading-icon-color: #94a3b8;
    }
    .di-brand {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 18px 16px;
      border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .di-brand-mark {
      width: 36px;
      height: 36px;
      border-radius: 8px;
      background: var(--di-primary);
      color: #fff;
      font-weight: 700;
      display: grid;
      place-items: center;
    }
    .di-brand-name { font-weight: 700; font-size: 1rem; color: #fff; }
    .di-brand-sub { font-size: 0.72rem; color: #94a3b8; }
    .di-nav-item {
      color: #e2e8f0 !important;
      margin: 2px 8px;
      border-radius: 8px;
    }
    .di-nav-item mat-icon,
    .di-nav-item span {
      color: inherit !important;
    }
    .di-nav-item:hover {
      background: rgba(255, 255, 255, 0.08);
      color: #ffffff !important;
    }
    .di-nav-active {
      background: var(--di-sidebar-active) !important;
      color: #ffffff !important;
      --mat-list-list-item-label-text-color: #ffffff;
      --mat-list-list-item-leading-icon-color: #60a5fa;
      --mdc-list-list-item-label-text-color: #ffffff;
      --mdc-list-list-item-leading-icon-color: #60a5fa;
    }
    .di-topbar {
      background: var(--di-surface);
      border-bottom: 1px solid var(--di-border);
      gap: 12px;
      height: 64px;
    }
    .di-ws-select { width: 190px; font-size: 0.85rem; }
    .di-search-box {
      display: flex;
      align-items: center;
      gap: 8px;
      background: var(--di-surface-subtle);
      border: 1px solid var(--di-border);
      border-radius: 8px;
      padding: 6px 12px;
      width: 280px;
    }
    .di-search-box input {
      border: none;
      background: transparent;
      outline: none;
      width: 100%;
      font-size: 0.85rem;
    }
    .di-spacer { flex: 1; }
    .di-health-link { text-decoration: none; }
    .di-content { padding: 24px; max-width: 1440px; margin: 0 auto; }
    .di-menu-meta { padding: 8px 16px; font-size: 0.78rem; color: var(--di-text-muted); }
    @media (max-width: 900px) {
      .di-search-box { display: none; }
    }
  `,
})
export class AdminLayoutComponent implements OnInit {
  readonly auth = inject(AuthService);
  readonly health = inject(HealthService);
  private readonly router = inject(Router);

  readonly sidebarOpen = signal(true);

  private readonly navItems: NavItem[] = [
    { label: 'Platform Overview', route: '/platform/dashboard', icon: 'dashboard', permission: 'tenant.manage', scope: 'platform' },
    { label: 'Tenants', route: '/tenants', icon: 'domain', permission: 'tenant.manage', scope: 'platform' },
    { label: 'Subscriptions', route: '/platform/subscriptions', icon: 'card_membership', permission: 'tenant.manage', scope: 'platform' },
    { label: 'Feature Catalog', route: '/platform/features', icon: 'toggle_on', permission: 'tenant.manage', scope: 'platform' },
    { label: 'API & Usage', route: '/platform/api-management', icon: 'api', permission: 'tenant.manage', scope: 'platform' },
    { label: 'Security & Ops', route: '/platform/security', icon: 'security', permission: 'tenant.manage', scope: 'platform' },
    { label: 'Dashboard', route: '/dashboard', icon: 'dashboard', scope: 'tenant' },
    { label: 'Documents', route: '/documents', icon: 'description', permission: 'document.read', feature: 'portal_upload', scope: 'tenant' },
    { label: 'Processing Jobs', route: '/processing', icon: 'settings_suggest', permission: 'document.read', feature: 'portal_upload', scope: 'tenant' },
    { label: 'Review Queue', route: '/document-review', icon: 'rate_review', permission: 'document.review', feature: 'hitl_review_queue', scope: 'tenant' },
    { label: 'Extraction Schemas', route: '/extraction-schemas', icon: 'schema', permission: 'document.read', feature: 'llm_extraction', scope: 'tenant' },
    { label: 'Knowledge Base', route: '/knowledge-base', icon: 'library_books', permission: 'document.read', feature: 'knowledge_base', scope: 'tenant' },
    { label: 'API & Usage', route: '/integrations', icon: 'hub', permission: 'integration.read', feature: 'api_ingest', scope: 'tenant' },
    { label: 'Team & Users', route: '/users', icon: 'group', permission: 'user.manage', feature: 'team_management', scope: 'tenant' },
    { label: 'Roles & Permissions', route: '/roles-permissions', icon: 'admin_panel_settings', permission: 'role.manage', feature: 'team_management', scope: 'tenant' },
    { label: 'Audit Logs', route: '/audit-logs', icon: 'history', permission: 'audit.read', feature: 'audit_logs', scope: 'both' },
    { label: 'System Settings', route: '/system-settings', icon: 'tune', permission: 'settings.manage', scope: 'platform' },
  ];

  readonly visibleNavItems = computed(() => {
    const isPlatformAdmin = this.auth.hasPermission('tenant.manage');
    return this.navItems.filter((item) => {
      if (item.scope === 'platform' && !isPlatformAdmin) return false;
      if (item.scope === 'tenant' && isPlatformAdmin) return false;
      return (
        (!item.permission || this.auth.hasPermission(item.permission)) &&
        (!item.feature || this.auth.hasFeature(item.feature))
      );
    });
  });

  ngOnInit(): void {
    this.health.checkLive().subscribe();
    this.health.checkReady().subscribe();
  }

  onTenantChange(tenantId: string): void {
    this.auth.switchContext(tenantId).subscribe();
  }

  logout(): void {
    this.auth.logout();
    this.router.navigate(['/auth/login']);
  }
}
