import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { PermissionItem, RoleItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-roles-permissions',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatCheckboxModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header title="Roles & Permissions" subtitle="Dynamic database-backed RBAC roles and permission grants">
      @if (auth.hasPermission('role.manage')) {
        <button mat-flat-button color="primary" (click)="showCreate.set(!showCreate())">
          <mat-icon>add</mat-icon> New Custom Role
        </button>
      }
    </di-page-header>

    @if (showCreate()) {
      <div class="di-card di-panel">
        <h3>Create Custom Role</h3>
        <form [formGroup]="createForm" (ngSubmit)="createRole()" class="di-grid-form">
          <mat-form-field appearance="outline">
            <mat-label>Role Code</mat-label>
            <input matInput formControlName="code" placeholder="qa_auditor" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Role Name</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Description</mat-label>
            <input matInput formControlName="description" />
          </mat-form-field>
          <div class="di-form-actions">
            <button mat-button type="button" (click)="showCreate.set(false)">Cancel</button>
            <button mat-flat-button color="primary" type="submit" [disabled]="createForm.invalid">
              Create Role
            </button>
          </div>
        </form>
      </div>
    }

    @if (loading()) {
      <di-loading-state message="Loading roles and permissions..." />
    } @else {
      <div class="di-split">
        <div class="di-card di-role-list">
          <h3>Roles</h3>
          @for (r of roles(); track r.id) {
            <button
              type="button"
              class="di-role-item"
              [class.active]="selectedRole()?.id === r.id"
              (click)="selectRole(r)"
            >
              <div>
                <strong>{{ r.name }}</strong>
                <div class="di-muted">{{ r.code }}</div>
              </div>
              <di-status-badge [status]="r.is_system ? 'System' : 'Custom'" />
            </button>
          }
        </div>

        <div class="di-card di-perm-panel">
          @if (selectedRole(); as role) {
            <div class="di-panel-head">
              <div>
                <h3>{{ role.name }}</h3>
                <p class="di-muted">{{ role.description || 'No description' }}</p>
              </div>
              @if (auth.hasPermission('role.manage')) {
                <button mat-flat-button color="primary" (click)="savePermissions()" [disabled]="saving()">
                  {{ saving() ? 'Saving...' : 'Save Permissions' }}
                </button>
              }
            </div>

            <div class="di-perm-grid">
              @for (p of permissions(); track p.id) {
                <label class="di-perm-check">
                  <mat-checkbox
                    [checked]="selectedPermIds().has(p.id)"
                    [disabled]="!auth.hasPermission('role.manage')"
                    (change)="togglePerm(p.id, $event.checked)"
                  >
                    <strong>{{ p.code }}</strong>
                    <div class="di-muted">{{ p.name }}</div>
                  </mat-checkbox>
                </label>
              }
            </div>
          } @else {
            <p class="di-muted">Select a role to view or edit its permissions.</p>
          }
        </div>
      </div>
    }
  `,
  styles: `
    .di-panel { padding: 20px; margin-bottom: 16px; }
    .di-grid-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
    .di-form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; }
    .di-split { display: grid; grid-template-columns: 320px 1fr; gap: 16px; }
    .di-role-list, .di-perm-panel { padding: 16px; }
    .di-role-item {
      width: 100%; text-align: left; background: transparent; border: 1px solid var(--di-border);
      border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer;
      display: flex; justify-content: space-between; align-items: center;
    }
    .di-role-item.active { border-color: var(--di-primary); background: #eff6ff; }
    .di-panel-head { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px; }
    .di-perm-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
    @media (max-width: 900px) { .di-split { grid-template-columns: 1fr; } }
  `,
})
export class RolesPermissionsComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notifications = inject(NotificationService);

  readonly roles = signal<RoleItem[]>([]);
  readonly permissions = signal<PermissionItem[]>([]);
  readonly selectedRole = signal<RoleItem | null>(null);
  readonly selectedPermIds = signal<Set<string>>(new Set());
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly showCreate = signal(false);

  readonly createForm = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.pattern(/^[a-zA-Z0-9_-]+$/)]],
    name: ['', [Validators.required]],
    description: [''],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.listPermissions().subscribe((p) => this.permissions.set(p));
    this.api.listRoles().subscribe({
      next: (r) => {
        this.roles.set(r);
        if (r.length > 0 && !this.selectedRole()) {
          this.selectRole(r[0]);
        }
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  selectRole(role: RoleItem): void {
    this.selectedRole.set(role);
    this.selectedPermIds.set(new Set(role.permissions.map((p) => p.id)));
  }

  togglePerm(permId: string, checked: boolean): void {
    const next = new Set(this.selectedPermIds());
    if (checked) next.add(permId);
    else next.delete(permId);
    this.selectedPermIds.set(next);
  }

  createRole(): void {
    if (this.createForm.invalid) return;
    const v = this.createForm.getRawValue();
    this.api
      .createRole({ code: v.code, name: v.name, description: v.description || undefined, permission_ids: [] })
      .subscribe({
        next: (created) => {
          this.showCreate.set(false);
          this.createForm.reset();
          this.notifications.success('Custom role created.');
          this.load();
          this.selectRole(created);
        },
        error: (err) => this.notifications.error(err?.error?.error?.message || 'Failed to create role.'),
      });
  }

  savePermissions(): void {
    const role = this.selectedRole();
    if (!role) return;
    this.saving.set(true);
    this.api.assignRolePermissions(role.id, Array.from(this.selectedPermIds())).subscribe({
      next: (updated) => {
        this.saving.set(false);
        this.notifications.success('Role permissions updated.');
        this.selectedRole.set(updated);
        this.load();
      },
      error: (err) => {
        this.saving.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to update permissions.');
      },
    });
  }
}
