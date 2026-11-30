import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatTableModule } from '@angular/material/table';
import { AuthService } from '../../core/auth/auth.service';
import { WorkspaceItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-workspaces',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatPaginatorModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatCheckboxModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header title="Workspaces" subtitle="Logical working areas within the active tenant">
      @if (auth.hasPermission('workspace.manage')) {
        <button mat-flat-button color="primary" (click)="openCreate()">
          <mat-icon>add</mat-icon> New Workspace
        </button>
      }
    </di-page-header>

    @if (showForm()) {
      <div class="di-card di-panel">
        <h3>{{ editingId() ? 'Edit Workspace' : 'Create Workspace' }}</h3>
        <form [formGroup]="form" (ngSubmit)="save()" class="di-grid-form">
          @if (!editingId()) {
            <mat-form-field appearance="outline">
              <mat-label>Workspace Code</mat-label>
              <input matInput formControlName="code" placeholder="finance_ops" />
            </mat-form-field>
          }
          <mat-form-field appearance="outline">
            <mat-label>Name</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Description</mat-label>
            <input matInput formControlName="description" />
          </mat-form-field>
          <div class="di-check-row">
            <mat-checkbox formControlName="isDefault">Default workspace for tenant</mat-checkbox>
          </div>
          <div class="di-form-actions">
            <button mat-button type="button" (click)="showForm.set(false)">Cancel</button>
            <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || saving()">
              {{ saving() ? 'Saving...' : 'Save Workspace' }}
            </button>
          </div>
        </form>
      </div>
    }

    <div class="di-card di-table-card">
      <div class="di-toolbar">
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-search">
          <mat-label>Search workspaces</mat-label>
          <input matInput [value]="search()" (input)="onSearch($any($event.target).value)" />
        </mat-form-field>
      </div>

      @if (loading()) {
        <di-loading-state message="Loading workspaces..." />
      } @else if (workspaces().length === 0) {
        <di-empty-state title="No workspaces found" message="Create a workspace to organize documents." />
      } @else {
        <table mat-table [dataSource]="workspaces()" class="di-table">
          <ng-container matColumnDef="code">
            <th mat-header-cell *matHeaderCellDef>Code</th>
            <td mat-cell *matCellDef="let w"><code>{{ w.code }}</code></td>
          </ng-container>
          <ng-container matColumnDef="name">
            <th mat-header-cell *matHeaderCellDef>Name</th>
            <td mat-cell *matCellDef="let w">
              {{ w.name }}
              @if (w.is_default) { <span class="di-default-tag">Default</span> }
            </td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>Status</th>
            <td mat-cell *matCellDef="let w">
              <di-status-badge [status]="w.is_active ? 'Active' : 'Inactive'" />
            </td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef>Actions</th>
            <td mat-cell *matCellDef="let w">
              @if (auth.hasPermission('workspace.manage')) {
                <button mat-button (click)="openEdit(w)">Edit</button>
                <button mat-button (click)="toggleStatus(w)">
                  {{ w.is_active ? 'Deactivate' : 'Activate' }}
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
    .di-grid-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; align-items: center; }
    .di-form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; }
    .di-default-tag { margin-left: 8px; font-size: 0.72rem; padding: 2px 6px; border-radius: 4px; background: #dbeafe; color: #1d4ed8; }
  `,
})
export class WorkspacesComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notifications = inject(NotificationService);

  readonly displayedColumns = ['code', 'name', 'status', 'actions'];
  readonly workspaces = signal<WorkspaceItem[]>([]);
  readonly total = signal(0);
  readonly page = signal(1);
  readonly pageSize = signal(10);
  readonly search = signal('');
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly showForm = signal(false);
  readonly editingId = signal<string | null>(null);

  readonly form = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.pattern(/^[a-zA-Z0-9_-]+$/)]],
    name: ['', [Validators.required]],
    description: [''],
    isDefault: [false],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.listWorkspaces(this.search(), this.page(), this.pageSize()).subscribe({
      next: (res) => {
        this.workspaces.set(res.items);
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
    this.form.reset({ code: '', name: '', description: '', isDefault: false });
    this.form.controls.code.enable();
    this.showForm.set(true);
  }

  openEdit(w: WorkspaceItem): void {
    this.editingId.set(w.id);
    this.form.patchValue({
      code: w.code,
      name: w.name,
      description: w.description ?? '',
      isDefault: w.is_default,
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
      ? this.api.updateWorkspace(id, {
          name: v.name,
          description: v.description || undefined,
          is_default: v.isDefault,
        })
      : this.api.createWorkspace({
          code: v.code,
          name: v.name,
          description: v.description || undefined,
          is_default: v.isDefault,
        });

    req$.subscribe({
      next: () => {
        this.saving.set(false);
        this.showForm.set(false);
        this.notifications.success(id ? 'Workspace updated.' : 'Workspace created.');
        this.load();
      },
      error: (err) => {
        this.saving.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to save workspace.');
      },
    });
  }

  toggleStatus(w: WorkspaceItem): void {
    this.api.setWorkspaceStatus(w.id, !w.is_active).subscribe({
      next: () => {
        this.notifications.success(`Workspace ${!w.is_active ? 'activated' : 'deactivated'}.`);
        this.load();
      },
    });
  }
}
