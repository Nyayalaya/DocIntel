import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatTableModule } from '@angular/material/table';
import { AuthService } from '../../core/auth/auth.service';
import { TenantItem, UserDetailItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-tenants',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatPaginatorModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header title="Tenants" subtitle="Manage subscribing organizations and tenant boundaries">
      @if (auth.hasPermission('tenant.manage')) {
        <button mat-flat-button color="primary" (click)="openCreate()">
          <mat-icon>add</mat-icon> New Tenant
        </button>
      }
    </di-page-header>

    @if (showForm()) {
      <div class="di-card di-panel">
        <h3>{{ editingId() ? 'Edit Tenant' : 'Create Tenant' }}</h3>
        <form [formGroup]="form" (ngSubmit)="save()" class="di-grid-form">
          @if (!editingId()) {
            <mat-form-field appearance="outline">
              <mat-label>Tenant Code</mat-label>
              <input matInput formControlName="code" placeholder="acme_corp" />
            </mat-form-field>
          }
          <mat-form-field appearance="outline">
            <mat-label>Name</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Display Name</mat-label>
            <input matInput formControlName="displayName" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Contact Email</mat-label>
            <input matInput type="email" formControlName="email" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Contact Number</mat-label>
            <input matInput formControlName="contactNumber" />
          </mat-form-field>
          <div class="di-form-actions">
            <button mat-button type="button" (click)="showForm.set(false)">Cancel</button>
            <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || saving()">
              {{ saving() ? 'Saving...' : 'Save Tenant' }}
            </button>
          </div>
        </form>
      </div>
    }

    <div class="di-card di-table-card">
      <div class="di-toolbar">
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-search">
          <mat-label>Search tenants</mat-label>
          <input matInput [value]="search()" (input)="onSearch($any($event.target).value)" />
        </mat-form-field>
      </div>

      @if (loading()) {
        <di-loading-state message="Loading tenants..." />
      } @else if (tenants().length === 0) {
        <di-empty-state title="No tenants found" message="Create a tenant or adjust your search filter." />
      } @else {
        <table mat-table [dataSource]="tenants()" class="di-table">
          <ng-container matColumnDef="code">
            <th mat-header-cell *matHeaderCellDef>Code</th>
            <td mat-cell *matCellDef="let t"><code>{{ t.code }}</code></td>
          </ng-container>
          <ng-container matColumnDef="name">
            <th mat-header-cell *matHeaderCellDef>Name</th>
            <td mat-cell *matCellDef="let t">{{ t.display_name || t.name }}</td>
          </ng-container>
          <ng-container matColumnDef="email">
            <th mat-header-cell *matHeaderCellDef>Email</th>
            <td mat-cell *matCellDef="let t">{{ t.email || '—' }}</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>Status</th>
            <td mat-cell *matCellDef="let t">
              <di-status-badge [status]="t.is_active ? 'Active' : 'Inactive'" />
            </td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef>Actions</th>
            <td mat-cell *matCellDef="let t">
              <button mat-button (click)="viewUsers(t)">Users</button>
              @if (auth.hasPermission('tenant.manage')) {
                <button mat-button (click)="openEdit(t)">Edit</button>
                <button mat-button (click)="toggleStatus(t)">
                  {{ t.is_active ? 'Deactivate' : 'Activate' }}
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
          [pageSizeOptions]="[10, 25, 50]"
          (page)="onPage($event)"
        />
      }
    </div>

    @if (selectedTenant()) {
      <div class="di-card di-panel">
        <div class="di-panel-head">
          <h3>Users in {{ selectedTenant()!.name }}</h3>
          <button mat-button (click)="selectedTenant.set(null)">Close</button>
        </div>
        @if (tenantUsers().length === 0) {
          <p class="di-muted">No active users assigned to this tenant.</p>
        } @else {
          <ul class="di-simple-list">
            @for (u of tenantUsers(); track u.id) {
              <li>{{ u.first_name }} {{ u.last_name }} ({{ u.email }})</li>
            }
          </ul>
        }
      </div>
    }
  `,
  styles: `
    .di-panel { padding: 20px; margin-bottom: 16px; }
    .di-table-card { padding: 16px; }
    .di-toolbar { display: flex; gap: 12px; margin-bottom: 12px; }
    .di-search { width: 300px; }
    .di-table { width: 100%; }
    .di-grid-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
    .di-form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; }
    .di-panel-head { display: flex; justify-content: space-between; align-items: center; }
    .di-simple-list { margin: 8px 0 0; padding-left: 20px; }
  `,
})
export class TenantsComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notifications = inject(NotificationService);

  readonly displayedColumns = ['code', 'name', 'email', 'status', 'actions'];
  readonly tenants = signal<TenantItem[]>([]);
  readonly total = signal(0);
  readonly page = signal(1);
  readonly pageSize = signal(10);
  readonly search = signal('');
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly showForm = signal(false);
  readonly editingId = signal<string | null>(null);
  readonly selectedTenant = signal<TenantItem | null>(null);
  readonly tenantUsers = signal<UserDetailItem[]>([]);

  readonly form = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.pattern(/^[a-zA-Z0-9_-]+$/)]],
    name: ['', [Validators.required]],
    displayName: [''],
    email: [''],
    contactNumber: [''],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.listTenants(this.search(), this.page(), this.pageSize()).subscribe({
      next: (res) => {
        this.tenants.set(res.items);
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
    this.form.reset({ code: '', name: '', displayName: '', email: '', contactNumber: '' });
    this.form.controls.code.enable();
    this.showForm.set(true);
  }

  openEdit(t: TenantItem): void {
    this.editingId.set(t.id);
    this.form.patchValue({
      code: t.code,
      name: t.name,
      displayName: t.display_name ?? '',
      email: t.email ?? '',
      contactNumber: t.contact_number ?? '',
    });
    this.form.controls.code.disable();
    this.showForm.set(true);
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const v = this.form.getRawValue();
    const id = this.editingId();
    const req$ = id
      ? this.api.updateTenant(id, {
          name: v.name,
          display_name: v.displayName || undefined,
          email: v.email || undefined,
          contact_number: v.contactNumber || undefined,
        })
      : this.api.createTenant({
          code: v.code,
          name: v.name,
          display_name: v.displayName || undefined,
          email: v.email || undefined,
          contact_number: v.contactNumber || undefined,
        });

    req$.subscribe({
      next: () => {
        this.saving.set(false);
        this.showForm.set(false);
        this.notifications.success(id ? 'Tenant updated.' : 'Tenant created.');
        this.load();
      },
      error: (err) => {
        this.saving.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to save tenant.');
      },
    });
  }

  toggleStatus(t: TenantItem): void {
    this.api.setTenantStatus(t.id, !t.is_active).subscribe({
      next: () => {
        this.notifications.success(`Tenant ${!t.is_active ? 'activated' : 'deactivated'}.`);
        this.load();
      },
    });
  }

  viewUsers(t: TenantItem): void {
    this.selectedTenant.set(t);
    this.api.listTenantUsers(t.id).subscribe((users) => this.tenantUsers.set(users));
  }
}
