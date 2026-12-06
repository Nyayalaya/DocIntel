import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { AuthService } from '../../core/auth/auth.service';
import { RoleItem, TenantQuotas, UserDetailItem, WorkspaceItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-users',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatPaginatorModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header title="Team & Users" subtitle="Manage tenant users, invitations, roles, and workspace access">
      @if (quotas(); as q) {
        <di-status-badge
          [status]="'Users: ' + q.active_users + ' / ' + (q.max_users ?? 'Unlimited')"
        />
      }
      @if (auth.hasPermission('user.manage')) {
        <button
          mat-stroked-button
          (click)="openInvite()"
          [disabled]="quotas()?.remaining_users === 0"
        >
          <mat-icon>mail</mat-icon> Invite User
        </button>
        <button
          mat-flat-button
          color="primary"
          (click)="openCreate()"
          [disabled]="quotas()?.remaining_users === 0"
        >
          <mat-icon>person_add</mat-icon> Create User
        </button>
      }
    </di-page-header>

    @if (mode()) {
      <div class="di-card di-panel">
        <h3>
          @if (mode() === 'create') { Create User }
          @else if (mode() === 'invite') { Invite User }
          @else { Edit User }
        </h3>
        <form [formGroup]="form" (ngSubmit)="save()" class="di-grid-form">
          <mat-form-field appearance="outline">
            <mat-label>First Name</mat-label>
            <input matInput formControlName="firstName" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Last Name</mat-label>
            <input matInput formControlName="lastName" />
          </mat-form-field>
          @if (mode() !== 'edit') {
            <mat-form-field appearance="outline">
              <mat-label>Email</mat-label>
              <input matInput type="email" formControlName="email" />
            </mat-form-field>
          }
          @if (mode() === 'create') {
            <mat-form-field appearance="outline">
              <mat-label>Initial Password</mat-label>
              <input matInput type="password" formControlName="password" />
            </mat-form-field>
          }
          <mat-form-field appearance="outline">
            <mat-label>Roles</mat-label>
            <mat-select formControlName="roleIds" multiple>
              @for (r of roles(); track r.id) {
                <mat-option [value]="r.id">{{ r.name }}</mat-option>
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
            <button mat-button type="button" (click)="mode.set(null)">Cancel</button>
            <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || saving()">
              {{ saving() ? 'Saving...' : 'Save' }}
            </button>
          </div>
        </form>
      </div>
    }

    <div class="di-card di-table-card">
      <div class="di-toolbar">
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-search">
          <mat-label>Search users</mat-label>
          <input matInput [value]="search()" (input)="onSearch($any($event.target).value)" />
        </mat-form-field>
      </div>

      @if (loading()) {
        <di-loading-state message="Loading users..." />
      } @else if (users().length === 0) {
        <di-empty-state title="No users found" message="Create or invite users to this tenant." />
      } @else {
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
            <td mat-cell *matCellDef="let u">{{ u.roles.join(', ') || '—' }}</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>Status</th>
            <td mat-cell *matCellDef="let u">
              <di-status-badge [status]="u.is_active ? 'Active' : 'Inactive'" />
            </td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef>Actions</th>
            <td mat-cell *matCellDef="let u">
              @if (auth.hasPermission('user.manage')) {
                <button mat-button (click)="openEdit(u)">Edit</button>
                <button mat-button (click)="toggleStatus(u)">
                  {{ u.is_active ? 'Deactivate' : 'Activate' }}
                </button>
              }
            </td>
          </ng-container>
          <tr mat-header-row *matHeaderRowDef="displayedColumns"></tr>
          <tr mat-row *matRowDef="let row; columns: displayedColumns"></tr>
        </table>
        <mat-paginator
          [length]="total()"
          [pageSize]="pageSize()"
          [pageIndex]="page() - 1"
          [pageSizeOptions]="[10, 25]"
          (page)="onPage($event)"
        />
      }
    </div>
  `,
  styles: `
    .di-panel { padding: 20px; margin-bottom: 16px; }
    .di-table-card { padding: 16px; }
    .di-toolbar { display: flex; gap: 12px; margin-bottom: 12px; }
    .di-search { width: 300px; }
    .di-table { width: 100%; }
    .di-grid-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
    .di-form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; }
  `,
})
export class UsersComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notifications = inject(NotificationService);

  readonly displayedColumns = ['name', 'email', 'roles', 'status', 'actions'];
  readonly users = signal<UserDetailItem[]>([]);
  readonly roles = signal<RoleItem[]>([]);
  readonly workspaces = signal<WorkspaceItem[]>([]);
  readonly total = signal(0);
  readonly page = signal(1);
  readonly pageSize = signal(10);
  readonly search = signal('');
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly mode = signal<'create' | 'invite' | 'edit' | null>(null);
  readonly editingId = signal<string | null>(null);
  readonly quotas = signal<TenantQuotas | null>(null);

  readonly form = this.fb.nonNullable.group({
    firstName: ['', [Validators.required]],
    lastName: ['', [Validators.required]],
    email: ['', [Validators.required, Validators.email]],
    password: [''],
    roleIds: [[] as string[]],
    workspaceIds: [[] as string[]],
  });

  ngOnInit(): void {
    this.load();
    this.api.listRoles().subscribe({ next: (r) => this.roles.set(r), error: () => {} });
    this.api.listWorkspaces('', 1, 100).subscribe({
      next: (res) => this.workspaces.set(res.items),
      error: () => {},
    });
  }

  load(): void {
    this.loading.set(true);
    this.api.getTenantQuotas().subscribe({ next: (q) => this.quotas.set(q), error: () => {} });
    this.api.listUsers(this.search(), this.page(), this.pageSize()).subscribe({
      next: (res) => {
        this.users.set(res.items);
        this.total.set(res.total);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  onSearch(val: string): void {
    this.search.set(val);
    this.page.set(1);
    this.load();
  }

  onPage(event: PageEvent): void {
    this.page.set(event.pageIndex + 1);
    this.pageSize.set(event.pageSize);
    this.load();
  }

  openCreate(): void {
    this.editingId.set(null);
    this.form.reset({ firstName: '', lastName: '', email: '', password: '', roleIds: [], workspaceIds: [] });
    this.form.controls.email.enable();
    this.form.controls.password.setValidators([Validators.required, Validators.minLength(8)]);
    this.form.controls.password.updateValueAndValidity();
    this.mode.set('create');
  }

  openInvite(): void {
    this.editingId.set(null);
    this.form.reset({ firstName: '', lastName: '', email: '', password: '', roleIds: [], workspaceIds: [] });
    this.form.controls.email.enable();
    this.form.controls.password.clearValidators();
    this.form.controls.password.updateValueAndValidity();
    this.mode.set('invite');
  }

  openEdit(u: UserDetailItem): void {
    this.editingId.set(u.id);
    this.form.patchValue({
      firstName: u.first_name,
      lastName: u.last_name,
      email: u.email,
      password: '',
      roleIds: u.role_ids,
      workspaceIds: u.workspace_ids,
    });
    this.form.controls.email.disable();
    this.form.controls.password.clearValidators();
    this.form.controls.password.updateValueAndValidity();
    this.mode.set('edit');
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const v = this.form.getRawValue();
    const m = this.mode();

    if (m === 'create') {
      this.api
        .createUser({
          first_name: v.firstName,
          last_name: v.lastName,
          email: v.email,
          password: v.password,
          role_ids: v.roleIds,
          workspace_ids: v.workspaceIds,
        })
        .subscribe({
          next: () => {
            this.saving.set(false);
            this.mode.set(null);
            this.notifications.success('User created.');
            this.load();
          },
          error: (err) => {
            this.saving.set(false);
            this.notifications.error(err?.error?.error?.message || 'Failed to create user.');
          },
        });
    } else if (m === 'invite') {
      this.api
        .inviteUser({
          first_name: v.firstName,
          last_name: v.lastName,
          email: v.email,
          role_ids: v.roleIds,
          workspace_ids: v.workspaceIds,
        })
        .subscribe({
          next: () => {
            this.saving.set(false);
            this.mode.set(null);
            this.notifications.success('User invited.');
            this.load();
          },
          error: (err) => {
            this.saving.set(false);
            this.notifications.error(err?.error?.error?.message || 'Failed to invite user.');
          },
        });
    } else if (m === 'edit' && this.editingId()) {
      const id = this.editingId()!;
      this.api.updateUser(id, { first_name: v.firstName, last_name: v.lastName }).subscribe({
        next: () => {
          this.api.assignUserRoles(id, v.roleIds).subscribe();
          this.api.assignUserWorkspaces(id, v.workspaceIds).subscribe(() => {
            this.saving.set(false);
            this.mode.set(null);
            this.notifications.success('User updated.');
            this.load();
          });
        },
        error: () => this.saving.set(false),
      });
    }
  }

  toggleStatus(u: UserDetailItem): void {
    this.api.setUserStatus(u.id, !u.is_active).subscribe({
      next: () => {
        this.notifications.success(`User ${!u.is_active ? 'activated' : 'deactivated'}.`);
        this.load();
      },
    });
  }
}
