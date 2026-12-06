import { Component, OnInit, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { AuthService } from '../../core/auth/auth.service';
import { TenantItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { TenantFormDialogComponent } from './tenant-form-dialog.component';

@Component({
  selector: 'di-tenants',
  standalone: true,
  imports: [
    MatTableModule,
    MatPaginatorModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatDialogModule,
    MatIconModule,
    MatTooltipModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header title="Tenants" subtitle="Create and configure subscribing organizations">
      @if (auth.hasPermission('tenant.manage')) {
        <button mat-flat-button color="primary" (click)="openCreate()">
          <mat-icon>add</mat-icon> New Tenant
        </button>
      }
    </di-page-header>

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
          <ng-container matColumnDef="contact">
            <th mat-header-cell *matHeaderCellDef>Contact</th>
            <td mat-cell *matCellDef="let t">{{ t.contact_number || '—' }}</td>
          </ng-container>
          <ng-container matColumnDef="owner">
            <th mat-header-cell *matHeaderCellDef>Tenant Owner</th>
            <td mat-cell *matCellDef="let t">{{ t.settings_json?.['owner_name'] || '—' }}</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>Status</th>
            <td mat-cell *matCellDef="let t">
              <di-status-badge [status]="t.is_active ? 'Active' : 'Inactive'" />
            </td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef>Action</th>
            <td mat-cell *matCellDef="let t">
              @if (auth.hasPermission('tenant.manage')) {
                <button mat-icon-button matTooltip="Edit Tenant" (click)="openEdit(t)">
                  <mat-icon>edit</mat-icon>
                </button>
                <button
                  mat-icon-button
                  [matTooltip]="t.is_active ? 'Deactivate Tenant' : 'Activate Tenant'"
                  (click)="toggleStatus(t)"
                >
                  <mat-icon>{{ t.is_active ? 'toggle_on' : 'toggle_off' }}</mat-icon>
                </button>
                <button mat-icon-button color="warn" matTooltip="Delete Tenant" (click)="deleteTenant(t)">
                  <mat-icon>delete</mat-icon>
                </button>
              }
              <button
                mat-icon-button
                color="primary"
                matTooltip="Configuration Settings"
                (click)="openConfigure(t)"
              >
                <mat-icon>settings</mat-icon>
              </button>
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
  `,
  styles: `
    .di-table-card { padding: 16px; }
    .di-toolbar { display: flex; gap: 12px; margin-bottom: 12px; }
    .di-search { width: 300px; }
    .di-table { width: 100%; }
  `,
})
export class TenantsComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(IdentityApiService);
  private readonly notifications = inject(NotificationService);
  private readonly dialog = inject(MatDialog);
  private readonly router = inject(Router);

  readonly displayedColumns = ['code', 'name', 'email', 'contact', 'owner', 'status', 'actions'];
  readonly tenants = signal<TenantItem[]>([]);
  readonly total = signal(0);
  readonly page = signal(1);
  readonly pageSize = signal(10);
  readonly search = signal('');
  readonly loading = signal(false);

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
    const ref = this.dialog.open(TenantFormDialogComponent, { width: '560px' });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.load();
    });
  }

  openEdit(t: TenantItem): void {
    const ref = this.dialog.open(TenantFormDialogComponent, {
      width: '560px',
      data: { tenant: t },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.load();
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

  deleteTenant(t: TenantItem): void {
    const ref = this.dialog.open(ConfirmDialogComponent, {
      data: {
        title: 'Delete Tenant',
        message: `Are you sure you want to permanently delete "${t.name}" (${t.code})?`,
        confirmLabel: 'Delete',
      },
    });
    ref.afterClosed().subscribe((ok) => {
      if (!ok) return;
      this.api.deleteTenant(t.id).subscribe({
        next: () => {
          this.notifications.success('Tenant deleted.');
          this.load();
        },
        error: (err) => {
          this.notifications.error(err?.error?.error?.message || 'Failed to delete tenant.');
        },
      });
    });
  }

  openConfigure(t: TenantItem): void {
    this.router.navigate(['/tenants', t.id, 'configure']);
  }
}
