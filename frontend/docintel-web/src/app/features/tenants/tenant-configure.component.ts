import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTableModule } from '@angular/material/table';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import {
  RoleItem,
  SourceAppUsage,
  StorageProfileItem,
  TenantFeatureFlag,
  TenantItem,
  TenantKbConfig,
  TenantQuotas,
  UserDetailItem,
  WatchedFolderItem,
  WorkspaceItem,
} from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { RagApiService } from '../../core/services/rag-api.service';
import { StorageApiService } from '../../core/services/storage-api.service';
import { WatchedFolderApiService } from '../../core/services/watched-folder-api.service';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { TenantFolderDialogComponent } from './dialogs/tenant-folder-dialog.component';
import { TenantIntegrationDialogComponent } from './dialogs/tenant-integration-dialog.component';
import { TenantKbDialogComponent } from './dialogs/tenant-kb-dialog.component';
import { TenantStorageDialogComponent } from './dialogs/tenant-storage-dialog.component';
import { TenantUserDialogComponent } from './dialogs/tenant-user-dialog.component';

@Component({
  selector: 'di-tenant-configure',
  standalone: true,
  imports: [
    FormsModule,
    RouterLink,
    MatTabsModule,
    MatTableModule,
    MatFormFieldModule,
    MatInputModule,
    MatSlideToggleModule,
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    PageHeaderComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      [title]="tenant() ? (tenant()!.display_name || tenant()!.name) : 'Tenant Configuration'"
      [subtitle]="tenant() ? 'Tenant Code: ' + tenant()!.code + ' · Centralized Enterprise Configuration' : 'Loading tenant...'"
    >
      @if (tenant()) {
        <di-status-badge [status]="tenant()!.is_active ? 'Active' : 'Inactive'" />
      }
      <a mat-stroked-button routerLink="/tenants">
        <mat-icon>arrow_back</mat-icon> Back to Tenants
      </a>
    </di-page-header>

    <div class="di-card di-tabs-shell">
      <mat-tab-group animationDuration="150ms">
        <!-- TAB 1: USER MANAGEMENT -->
        <mat-tab label="User Management">
          <div class="di-tab-content">
            <div class="di-table-toolbar">
              <h3>Tenant Users ({{ quotas()?.active_users ?? users().length }} / {{ quotas()?.max_users ?? 'Unlimited' }})</h3>
              <div class="di-toolbar-actions">
                <mat-form-field appearance="outline" subscriptSizing="dynamic" style="width: 140px">
                  <mat-label>Max Users</mat-label>
                  <input matInput type="number" min="1" [(ngModel)]="maxUsersInput" placeholder="Unlimited" />
                </mat-form-field>
                <button mat-stroked-button (click)="saveUserQuota()">Save Limit</button>
                <button mat-stroked-button (click)="exportCsv('users', users())">
                  <mat-icon>download</mat-icon> Export
                </button>
                <button mat-flat-button color="primary" (click)="openUserDialog()">
                  <mat-icon>person_add</mat-icon> Configure User
                </button>
              </div>
            </div>

            <table mat-table [dataSource]="users()" class="di-table">
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>Name</th>
                <td mat-cell *matCellDef="let u">{{ u.first_name }} {{ u.last_name }}</td>
              </ng-container>
              <ng-container matColumnDef="email">
                <th mat-header-cell *matHeaderCellDef>Email</th>
                <td mat-cell *matCellDef="let u">{{ u.email }}</td>
              </ng-container>
              <ng-container matColumnDef="roles">
                <th mat-header-cell *matHeaderCellDef>Roles</th>
                <td mat-cell *matCellDef="let u">{{ (u.roles || []).join(', ') || '—' }}</td>
              </ng-container>
              <ng-container matColumnDef="status">
                <th mat-header-cell *matHeaderCellDef>Status</th>
                <td mat-cell *matCellDef="let u">
                  <di-status-badge [status]="u.is_active ? 'Active' : 'Inactive'" />
                </td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef>Action</th>
                <td mat-cell *matCellDef="let u">
                  <button mat-icon-button matTooltip="Edit User" (click)="openUserDialog(u, 'edit')">
                    <mat-icon>edit</mat-icon>
                  </button>
                  <button
                    mat-icon-button
                    color="primary"
                    matTooltip="Change Permissions & Workspaces"
                    (click)="openUserDialog(u, 'permissions')"
                  >
                    <mat-icon>admin_panel_settings</mat-icon>
                  </button>
                  <button
                    mat-icon-button
                    color="warn"
                    matTooltip="Deactivate / Remove User"
                    (click)="deactivateUser(u)"
                  >
                    <mat-icon>delete</mat-icon>
                  </button>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="['name', 'email', 'roles', 'status', 'actions']"></tr>
              <tr mat-row *matRowDef="let row; columns: ['name', 'email', 'roles', 'status', 'actions']"></tr>
            </table>
          </div>
        </mat-tab>

        <!-- TAB 2: KNOWLEDGE BASE SETTINGS -->
        <mat-tab label="Knowledge Base Settings">
          <div class="di-tab-content">
            <div class="di-table-toolbar">
              <h3>Knowledge Base & BGE-M3 RAG Policy</h3>
              <div class="di-toolbar-actions">
                <button mat-stroked-button (click)="exportCsv('knowledge-base', kbRows())">
                  <mat-icon>download</mat-icon> Export
                </button>
                <button mat-flat-button color="primary" (click)="openKbDialog()">
                  <mat-icon>tune</mat-icon> Configure Knowledge Base
                </button>
              </div>
            </div>

            <table mat-table [dataSource]="kbRows()" class="di-table">
              <ng-container matColumnDef="status">
                <th mat-header-cell *matHeaderCellDef>RAG Enabled</th>
                <td mat-cell *matCellDef="let k">
                  <di-status-badge [status]="k.enabled ? 'Active' : 'Inactive'" />
                </td>
              </ng-container>
              <ng-container matColumnDef="autoIndex">
                <th mat-header-cell *matHeaderCellDef>Auto-Index on Ingest</th>
                <td mat-cell *matCellDef="let k">{{ k.auto_index_on_ingest ? 'Yes (BGE-M3)' : 'Manual' }}</td>
              </ng-container>
              <ng-container matColumnDef="llm">
                <th mat-header-cell *matHeaderCellDef>Default LLM</th>
                <td mat-cell *matCellDef="let k"><code>{{ k.llm_provider }}</code></td>
              </ng-container>
              <ng-container matColumnDef="topK">
                <th mat-header-cell *matHeaderCellDef>Top-K Chunks</th>
                <td mat-cell *matCellDef="let k">{{ k.top_k_default }}</td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef>Action</th>
                <td mat-cell *matCellDef="let k">
                  <button mat-icon-button matTooltip="Edit Knowledge Base Policy" (click)="openKbDialog()">
                    <mat-icon>edit</mat-icon>
                  </button>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="['status', 'autoIndex', 'llm', 'topK', 'actions']"></tr>
              <tr mat-row *matRowDef="let row; columns: ['status', 'autoIndex', 'llm', 'topK', 'actions']"></tr>
            </table>
          </div>
        </mat-tab>

        <!-- TAB 3: DOCUMENT STORAGE SETTINGS -->
        <mat-tab label="Document Storage Settings">
          <div class="di-tab-content">
            <div class="di-table-toolbar">
              <h3>Tenant Storage Profiles (BYOS / Platform-Managed)</h3>
              <div class="di-toolbar-actions">
                <button mat-stroked-button (click)="exportCsv('storage-profiles', storageProfiles())">
                  <mat-icon>download</mat-icon> Export
                </button>
                <button mat-flat-button color="primary" (click)="openStorageDialog()">
                  <mat-icon>cloud_upload</mat-icon> Configure Storage
                </button>
              </div>
            </div>

            <table mat-table [dataSource]="storageProfiles()" class="di-table">
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>Profile Name</th>
                <td mat-cell *matCellDef="let p">{{ p.display_name }}</td>
              </ng-container>
              <ng-container matColumnDef="provider">
                <th mat-header-cell *matHeaderCellDef>Provider</th>
                <td mat-cell *matCellDef="let p"><code>{{ p.provider_type }}</code></td>
              </ng-container>
              <ng-container matColumnDef="default">
                <th mat-header-cell *matHeaderCellDef>Default</th>
                <td mat-cell *matCellDef="let p">
                  <di-status-badge [status]="p.is_default ? 'Default' : 'Secondary'" />
                </td>
              </ng-container>
              <ng-container matColumnDef="health">
                <th mat-header-cell *matHeaderCellDef>Connection</th>
                <td mat-cell *matCellDef="let p">
                  <di-status-badge [status]="p.last_test_status || 'Untested'" />
                </td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef>Action</th>
                <td mat-cell *matCellDef="let p">
                  <button mat-icon-button matTooltip="Test Connection" (click)="testStorage(p.id)">
                    <mat-icon>bolt</mat-icon>
                  </button>
                  <button mat-icon-button color="primary" matTooltip="Set Default" (click)="setDefaultStorage(p.id)">
                    <mat-icon>check_circle</mat-icon>
                  </button>
                  <button mat-icon-button color="warn" matTooltip="Delete Storage Profile" (click)="deleteStorage(p.id)">
                    <mat-icon>delete</mat-icon>
                  </button>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="['name', 'provider', 'default', 'health', 'actions']"></tr>
              <tr mat-row *matRowDef="let row; columns: ['name', 'provider', 'default', 'health', 'actions']"></tr>
            </table>
          </div>
        </mat-tab>

        <!-- TAB 4: DOCUMENT FOLDER SETTINGS -->
        <mat-tab label="Document Folder Settings">
          <div class="di-tab-content">
            <div class="di-table-toolbar">
              <h3>Watched Scanner Folders</h3>
              <div class="di-toolbar-actions">
                <button mat-stroked-button (click)="exportCsv('watched-folders', watchedFolders())">
                  <mat-icon>download</mat-icon> Export
                </button>
                <button mat-flat-button color="primary" (click)="openFolderDialog()">
                  <mat-icon>create_new_folder</mat-icon> Configure Folder
                </button>
              </div>
            </div>

            <table mat-table [dataSource]="watchedFolders()" class="di-table">
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>Display Name</th>
                <td mat-cell *matCellDef="let f">{{ f.display_name }}</td>
              </ng-container>
              <ng-container matColumnDef="path">
                <th mat-header-cell *matHeaderCellDef>Folder Path</th>
                <td mat-cell *matCellDef="let f"><code>{{ f.folder_path }}</code></td>
              </ng-container>
              <ng-container matColumnDef="platform">
                <th mat-header-cell *matHeaderCellDef>Target Platform</th>
                <td mat-cell *matCellDef="let f">{{ f.platform_code || '—' }}</td>
              </ng-container>
              <ng-container matColumnDef="status">
                <th mat-header-cell *matHeaderCellDef>Status</th>
                <td mat-cell *matCellDef="let f">
                  <di-status-badge [status]="f.is_active ? 'Active' : 'Inactive'" />
                </td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef>Action</th>
                <td mat-cell *matCellDef="let f">
                  <button mat-icon-button color="primary" matTooltip="Scan Folder Now" (click)="scanFolder(f.id)">
                    <mat-icon>play_arrow</mat-icon>
                  </button>
                  <button mat-icon-button color="warn" matTooltip="Delete Folder" (click)="deleteFolder(f.id)">
                    <mat-icon>delete</mat-icon>
                  </button>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="['name', 'path', 'platform', 'status', 'actions']"></tr>
              <tr mat-row *matRowDef="let row; columns: ['name', 'path', 'platform', 'status', 'actions']"></tr>
            </table>
          </div>
        </mat-tab>

        <!-- TAB 5: INTEGRATION SETTINGS -->
        <mat-tab label="Integration Settings">
          <div class="di-tab-content">
            <div class="di-table-toolbar">
              <h3>3rd-Party REST API Applications & Data Usage</h3>
              <div class="di-toolbar-actions">
                <button mat-stroked-button (click)="exportCsv('integrations', appUsage())">
                  <mat-icon>download</mat-icon> Export
                </button>
                <button mat-flat-button color="primary" (click)="openIntegrationDialog()">
                  <mat-icon>hub</mat-icon> Configure Integration
                </button>
              </div>
            </div>

            @if (issuedCredential(); as cred) {
              <div class="di-secret-banner">
                <strong>One-Time API Key Issued (copy now):</strong>
                <code>client_id={{ cred.client_id }}</code> ·
                <code>client_secret={{ cred.client_secret }}</code>
                <button mat-button (click)="issuedCredential.set(null)">Dismiss</button>
              </div>
            }

            <table mat-table [dataSource]="appUsage()" class="di-table">
              <ng-container matColumnDef="code">
                <th mat-header-cell *matHeaderCellDef>Code</th>
                <td mat-cell *matCellDef="let a"><code>{{ a.code }}</code></td>
              </ng-container>
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>API Name</th>
                <td mat-cell *matCellDef="let a">{{ a.name }}</td>
              </ng-container>
              <ng-container matColumnDef="ops">
                <th mat-header-cell *matHeaderCellDef>Permitted APIs</th>
                <td mat-cell *matCellDef="let a"><code>{{ a.allowed_operations.join(', ') }}</code></td>
              </ng-container>
              <ng-container matColumnDef="usage">
                <th mat-header-cell *matHeaderCellDef>Data Consumed</th>
                <td mat-cell *matCellDef="let a">
                  {{ a.documents_count }} docs · {{ (a.total_bytes_consumed / 1024).toFixed(1) }} KB
                </td>
              </ng-container>
              <ng-container matColumnDef="status">
                <th mat-header-cell *matHeaderCellDef>Status</th>
                <td mat-cell *matCellDef="let a">
                  <di-status-badge [status]="a.is_active ? 'Active' : 'Inactive'" />
                </td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef>Action</th>
                <td mat-cell *matCellDef="let a">
                  <button mat-icon-button color="primary" matTooltip="Issue API Key (Client Secret)" (click)="issueSecret(a.id)">
                    <mat-icon>vpn_key</mat-icon>
                  </button>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="['code', 'name', 'ops', 'usage', 'status', 'actions']"></tr>
              <tr mat-row *matRowDef="let row; columns: ['code', 'name', 'ops', 'usage', 'status', 'actions']"></tr>
            </table>
          </div>
        </mat-tab>

        <!-- TAB 6: FEATURE FLAGS -->
        <mat-tab label="Feature Flags">
          <div class="di-tab-content">
            <div class="di-table-toolbar">
              <h3>Tenant Feature Enable / Disable Matrix</h3>
              <div class="di-toolbar-actions">
                <button mat-stroked-button (click)="exportCsv('feature-flags', featureFlags())">
                  <mat-icon>download</mat-icon> Export
                </button>
                <button mat-flat-button color="primary" (click)="saveFeatures()">
                  <mat-icon>save</mat-icon> Save Feature Flags
                </button>
              </div>
            </div>

            <table mat-table [dataSource]="featureFlags()" class="di-table">
              <ng-container matColumnDef="category">
                <th mat-header-cell *matHeaderCellDef>Category</th>
                <td mat-cell *matCellDef="let f">{{ f.category }}</td>
              </ng-container>
              <ng-container matColumnDef="label">
                <th mat-header-cell *matHeaderCellDef>Feature</th>
                <td mat-cell *matCellDef="let f">
                  <strong>{{ f.label }}</strong>
                  <div class="di-muted"><code>{{ f.key }}</code></div>
                </td>
              </ng-container>
              <ng-container matColumnDef="description">
                <th mat-header-cell *matHeaderCellDef>Description</th>
                <td mat-cell *matCellDef="let f">{{ f.description }}</td>
              </ng-container>
              <ng-container matColumnDef="enabled">
                <th mat-header-cell *matHeaderCellDef>Status</th>
                <td mat-cell *matCellDef="let f">
                  <mat-slide-toggle [checked]="f.enabled" (change)="toggleFeature(f, $event.checked)">
                    {{ f.enabled ? 'Enabled' : 'Disabled' }}
                  </mat-slide-toggle>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="['category', 'label', 'description', 'enabled']"></tr>
              <tr mat-row *matRowDef="let row; columns: ['category', 'label', 'description', 'enabled']"></tr>
            </table>
          </div>
        </mat-tab>
      </mat-tab-group>
    </div>
  `,
  styles: `
    .di-tabs-shell { padding: 8px 20px 24px; }
    .di-tab-content { padding-top: 16px; }
    .di-table-toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
      flex-wrap: wrap;
      gap: 12px;
    }
    .di-table-toolbar h3 { margin: 0; font-size: 1.05rem; font-weight: 600; }
    .di-toolbar-actions { display: flex; gap: 10px; align-items: center; }
    .di-table { width: 100%; }
    .di-secret-banner {
      background: #eff6ff;
      border: 1px solid #93c5fd;
      border-radius: 8px;
      padding: 10px 14px;
      margin-bottom: 12px;
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
  `,
})
export class TenantConfigureComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly dialog = inject(MatDialog);
  private readonly identityApi = inject(IdentityApiService);
  private readonly ragApi = inject(RagApiService);
  private readonly storageApi = inject(StorageApiService);
  private readonly wfApi = inject(WatchedFolderApiService);
  private readonly notify = inject(NotificationService);

  tenantId = '';
  readonly tenant = signal<TenantItem | null>(null);
  readonly users = signal<UserDetailItem[]>([]);
  readonly roles = signal<RoleItem[]>([]);
  readonly workspaces = signal<WorkspaceItem[]>([]);
  readonly kbRows = signal<TenantKbConfig[]>([]);
  readonly storageProfiles = signal<StorageProfileItem[]>([]);
  readonly watchedFolders = signal<WatchedFolderItem[]>([]);
  readonly appUsage = signal<SourceAppUsage[]>([]);
  readonly featureFlags = signal<TenantFeatureFlag[]>([]);
  readonly quotas = signal<TenantQuotas | null>(null);
  readonly issuedCredential = signal<{ client_id: string; client_secret: string } | null>(null);
  maxUsersInput: number | null = null;

  ngOnInit(): void {
    this.tenantId = this.route.snapshot.paramMap.get('id') || '';
    if (!this.tenantId) return;

    this.identityApi.getTenant(this.tenantId).subscribe((t) => this.tenant.set(t));
    this.identityApi.listRoles().subscribe((r) => this.roles.set(r));
    this.identityApi.listTenantWorkspaces(this.tenantId).subscribe((ws) => this.workspaces.set(ws));
    this.loadUsers();
    this.loadQuotas();
    this.loadKb();
    this.loadStorage();
    this.loadFolders();
    this.loadIntegrations();
    this.loadFeatures();
  }

  loadUsers(): void {
    this.identityApi.listTenantUsers(this.tenantId).subscribe((rows) => this.users.set(rows));
  }

  loadQuotas(): void {
    this.identityApi.getTenantQuotas(this.tenantId).subscribe((q) => {
      this.quotas.set(q);
      this.maxUsersInput = q.max_users;
    });
  }

  saveUserQuota(): void {
    this.identityApi.updateTenantQuotas(this.tenantId, this.maxUsersInput).subscribe({
      next: (q) => {
        this.quotas.set(q);
        this.notify.success('Tenant user limit updated.');
      },
      error: () => this.notify.error('Failed to update user limit.'),
    });
  }

  loadKb(): void {
    this.ragApi.getTenantKbConfig(this.tenantId).subscribe((cfg) => this.kbRows.set([cfg]));
  }

  loadStorage(): void {
    this.storageApi.listProfiles(this.tenantId).subscribe((rows) => this.storageProfiles.set(rows));
  }

  loadFolders(): void {
    this.wfApi.listFolders(this.tenantId).subscribe((rows) => this.watchedFolders.set(rows));
  }

  loadIntegrations(): void {
    this.identityApi.listSourceAppUsage(this.tenantId).subscribe({
      next: (apps) => this.appUsage.set(apps),
      error: () => {},
    });
  }

  loadFeatures(): void {
    this.identityApi.getTenantFeatures(this.tenantId).subscribe((rows) => this.featureFlags.set(rows));
  }

  toggleFeature(flag: TenantFeatureFlag, enabled: boolean): void {
    this.featureFlags.update((list) =>
      list.map((item) => (item.key === flag.key ? { ...item, enabled } : item)),
    );
  }

  saveFeatures(): void {
    const payload: Record<string, boolean> = {};
    for (const f of this.featureFlags()) {
      payload[f.key] = f.enabled;
    }
    this.identityApi.updateTenantFeatures(this.tenantId, payload).subscribe({
      next: (updated) => {
        this.featureFlags.set(updated);
        this.notify.success('Tenant feature flags saved.');
      },
      error: () => this.notify.error('Failed to save feature flags.'),
    });
  }

  openUserDialog(user?: UserDetailItem, mode: 'create' | 'edit' | 'permissions' = 'create'): void {
    const ref = this.dialog.open(TenantUserDialogComponent, {
      width: '620px',
      data: {
        tenantId: this.tenantId,
        roles: this.roles(),
        workspaces: this.workspaces(),
        user,
        mode,
      },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.loadUsers();
    });
  }

  deactivateUser(u: UserDetailItem): void {
    const ref = this.dialog.open(ConfirmDialogComponent, {
      data: {
        title: 'Deactivate User',
        message: `Deactivate ${u.email} in this tenant?`,
        confirmLabel: 'Deactivate',
      },
    });
    ref.afterClosed().subscribe((ok) => {
      if (!ok) return;
      this.identityApi.setUserStatus(u.id, false).subscribe({
        next: () => {
          this.notify.success('User deactivated.');
          this.loadUsers();
        },
        error: () => this.notify.error('Failed to deactivate user.'),
      });
    });
  }

  openKbDialog(): void {
    const ref = this.dialog.open(TenantKbDialogComponent, {
      width: '480px',
      data: { tenantId: this.tenantId, config: this.kbRows()[0] },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.loadKb();
    });
  }

  openStorageDialog(): void {
    const ref = this.dialog.open(TenantStorageDialogComponent, {
      width: '620px',
      data: { tenantId: this.tenantId },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.loadStorage();
    });
  }

  testStorage(id: string): void {
    this.storageApi.testProfile(id, this.tenantId).subscribe((res) => {
      if (res.ok) this.notify.success(res.message);
      else this.notify.error(res.message);
      this.loadStorage();
    });
  }

  setDefaultStorage(id: string): void {
    this.storageApi.setDefault(id, this.tenantId).subscribe(() => {
      this.notify.success('Default storage updated.');
      this.loadStorage();
    });
  }

  deleteStorage(id: string): void {
    this.storageApi.deleteProfile(id, this.tenantId).subscribe(() => {
      this.notify.success('Storage profile deleted.');
      this.loadStorage();
    });
  }

  openFolderDialog(): void {
    const ref = this.dialog.open(TenantFolderDialogComponent, {
      width: '560px',
      data: { tenantId: this.tenantId },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.loadFolders();
    });
  }

  scanFolder(id: string): void {
    this.wfApi.scanNow(id, this.tenantId).subscribe((res) => {
      this.notify.success(`Scanned: ${res['ingested'] ?? 0} ingested.`);
    });
  }

  deleteFolder(id: string): void {
    this.wfApi.deleteFolder(id, this.tenantId).subscribe(() => {
      this.notify.success('Watched folder deleted.');
      this.loadFolders();
    });
  }

  openIntegrationDialog(): void {
    const ref = this.dialog.open(TenantIntegrationDialogComponent, {
      width: '480px',
      data: { tenantId: this.tenantId },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.loadIntegrations();
    });
  }

  issueSecret(appId: string): void {
    this.identityApi.createCredentials(appId, 'API Key', this.tenantId).subscribe({
      next: (cred) => {
        this.issuedCredential.set({
          client_id: cred.client_id || '',
          client_secret: cred.client_secret,
        });
        this.notify.success(`API Key issued for ${cred.client_id}`);
      },
      error: () => this.notify.error('Failed to issue credential.'),
    });
  }

  exportCsv(name: string, rows: unknown[]): void {
    if (!rows.length) {
      this.notify.info('No rows to export.');
      return;
    }
    const items = rows as Record<string, unknown>[];
    const headers = Object.keys(items[0]);
    const csv = [
      headers.join(','),
      ...items.map((r) => headers.map((h) => JSON.stringify(r[h] ?? '')).join(',')),
    ].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${this.tenant()?.code || 'tenant'}-${name}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }
}
