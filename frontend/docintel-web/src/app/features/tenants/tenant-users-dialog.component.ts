import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import {
  RoleItem,
  TenantItem,
  UserDetailItem,
  WorkspaceItem,
} from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-tenant-users-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    StatusBadgeComponent,
  ],
  template: `
    <h2 mat-dialog-title>Users — {{ data.tenant.display_name || data.tenant.name }} (<code>{{ data.tenant.code }}</code>)</h2>
    <mat-dialog-content class="di-dlg-body">
      <form [formGroup]="form" (ngSubmit)="createUser()" class="di-form-grid">
        <mat-form-field appearance="outline">
          <mat-label>First Name</mat-label>
          <input matInput formControlName="firstName" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Last Name</mat-label>
          <input matInput formControlName="lastName" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Email</mat-label>
          <input matInput type="email" formControlName="email" placeholder="user@company.com" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Password</mat-label>
          <input matInput type="password" formControlName="password" placeholder="Min 8 characters" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Roles</mat-label>
          <mat-select formControlName="roleIds" multiple>
            @for (r of roles(); track r.id) {
              <mat-option [value]="r.id">{{ r.name }} ({{ r.code }})</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Workspaces</mat-label>
          <mat-select formControlName="workspaceIds" multiple>
            @for (w of workspaces(); track w.id) {
              <mat-option [value]="w.id">{{ w.name }}</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <div class="di-form-actions">
          <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || saving()">
            <mat-icon>person_add</mat-icon>
            {{ saving() ? 'Creating...' : 'Create User' }}
          </button>
        </div>
      </form>

      <div class="di-existing">
        <h4>Existing Tenant Users ({{ users().length }})</h4>
        @if (loading()) {
          <p class="di-muted">Loading users...</p>
        } @else if (users().length === 0) {
          <p class="di-muted">No users assigned to this tenant yet.</p>
        } @else {
          @for (u of users(); track u.id) {
            <div class="di-user-row">
              <div>
                <strong>{{ u.first_name }} {{ u.last_name }}</strong>
                <div class="di-muted">{{ u.email }}</div>
              </div>
              <di-status-badge [status]="u.is_active ? 'Active' : 'Inactive'" />
            </div>
          }
        }
      </div>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close>Close</button>
    </mat-dialog-actions>
  `,
  styles: `
    .di-dlg-body { display: flex; flex-direction: column; gap: 16px; min-width: 560px; max-height: 75vh; }
    .di-form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; padding-top: 8px; }
    .di-form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; }
    .di-existing { border-top: 1px solid var(--di-border); padding-top: 12px; }
    .di-user-row { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--di-border); }
    .di-muted { color: var(--di-text-muted); font-size: 0.85rem; }
  `,
})
export class TenantUsersDialogComponent implements OnInit {
  readonly data = inject<{ tenant: TenantItem }>(MAT_DIALOG_DATA);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notify = inject(NotificationService);

  readonly users = signal<UserDetailItem[]>([]);
  readonly roles = signal<RoleItem[]>([]);
  readonly workspaces = signal<WorkspaceItem[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);

  readonly form = this.fb.nonNullable.group({
    firstName: ['', [Validators.required]],
    lastName: ['', [Validators.required]],
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    roleIds: [[] as string[]],
    workspaceIds: [[] as string[]],
  });

  ngOnInit(): void {
    this.loadUsers();
    this.api.listRoles().subscribe((rows) => this.roles.set(rows));
    this.api.listTenantWorkspaces(this.data.tenant.id).subscribe((rows) => {
      this.workspaces.set(rows);
      const def = rows.find((w) => w.is_default) || rows[0];
      if (def) {
        this.form.patchValue({ workspaceIds: [def.id] });
      }
    });
  }

  loadUsers(): void {
    this.loading.set(true);
    this.api.listTenantUsers(this.data.tenant.id).subscribe({
      next: (rows) => {
        this.users.set(rows);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  createUser(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const v = this.form.getRawValue();
    this.api
      .createTenantUser(this.data.tenant.id, {
        first_name: v.firstName.trim(),
        last_name: v.lastName.trim(),
        email: v.email.trim(),
        password: v.password,
        role_ids: v.roleIds,
        workspace_ids: v.workspaceIds,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.notify.success('User created for tenant.');
          this.form.patchValue({ firstName: '', lastName: '', email: '', password: '' });
          this.loadUsers();
        },
        error: (err) => {
          this.saving.set(false);
          this.notify.error(err?.error?.error?.message || 'Failed to create user.');
        },
      });
  }
}
