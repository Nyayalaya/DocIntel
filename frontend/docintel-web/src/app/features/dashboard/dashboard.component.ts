import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth/auth.service';
import { DocumentSummary } from '../../core/models/api.models';
import { DocumentsApiService } from '../../core/services/documents-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

type DateRangeFilter = '7d' | '30d' | '90d' | 'all';

@Component({
  selector: 'di-dashboard',
  standalone: true,
  imports: [
    RouterLink,
    PageHeaderComponent,
    KpiCardComponent,
    StatusBadgeComponent,
    LoadingStateComponent,
    MatFormFieldModule,
    MatSelectModule,
  ],
  template: `
    <di-page-header
      title="Operations Dashboard"
      subtitle="One Document Intelligence Platform. Any Industry. Any Application."
    >
      <mat-form-field appearance="outline" subscriptSizing="dynamic">
        <mat-label>Date Range</mat-label>
        <mat-select [value]="dateFilter()" (selectionChange)="onDateRangeChange($event.value)">
          <mat-option value="7d">Last 7 days</mat-option>
          <mat-option value="30d">Last 30 days</mat-option>
          <mat-option value="90d">Last 90 days</mat-option>
          <mat-option value="all">All time</mat-option>
        </mat-select>
      </mat-form-field>
    </di-page-header>

    <div class="di-card di-context-card">
      <div><strong>User:</strong> {{ auth.session()?.subject || '—' }}</div>
      <div><strong>Tenant:</strong> {{ activeTenantName() }}</div>
      <div><strong>Workspace:</strong> {{ activeWorkspaceName() }}</div>
      <div><strong>Roles:</strong> {{ auth.session()?.roles?.join(', ') || '—' }}</div>
    </div>

    @if (loading()) {
      <di-loading-state message="Loading live dashboard metrics..." />
    } @else {
      <div class="di-kpi-grid">
        <di-kpi-card
          label="Total Documents"
          [value]="summary()?.total_documents ?? 0"
          subtitle="In selected range"
          icon="description"
        />
        <di-kpi-card
          label="Documents Processed"
          [value]="summary()?.processed_documents ?? 0"
          [subtitle]="processedRateSubtitle()"
          icon="check_circle"
        />
        <di-kpi-card
          label="Processing in Progress"
          [value]="summary()?.processing_in_progress ?? 0"
          subtitle="Queued or active"
          icon="autorenew"
        />
        <di-kpi-card
          label="Pending Review"
          [value]="summary()?.pending_review ?? 0"
          subtitle="Awaiting approval"
          icon="rate_review"
        />
        <di-kpi-card
          label="Failed Processing"
          [value]="summary()?.failed_processing ?? 0"
          subtitle="Requires attention"
          icon="error_outline"
        />
        <di-kpi-card
          label="Avg Processing Time"
          [value]="avgProcessingDisplay()"
          subtitle="Per completed job"
          icon="speed"
        />
      </div>

      <div class="di-two-col">
        <div class="di-card">
          <h3>Documents by Type</h3>
          @if ((summary()?.type_breakdown?.length ?? 0) === 0) {
            <p class="di-muted">No documents found in the selected date range.</p>
          } @else {
            <div class="di-bar-list">
              @for (row of summary()!.type_breakdown; track row.document_type) {
                <div class="di-bar-row">
                  <span>{{ row.document_type }}</span>
                  <div class="di-bar-track"><div class="di-bar-fill" [style.width.%]="row.pct"></div></div>
                  <strong>{{ row.count }}</strong>
                </div>
              }
            </div>
          }
        </div>

        <div class="di-card">
          <h3>Recent Documents</h3>
          @if ((summary()?.recent_documents?.length ?? 0) === 0) {
            <p class="di-muted">
              No documents uploaded yet. <a routerLink="/documents">Upload a document</a> to get started.
            </p>
          } @else {
            <table class="di-simple-table">
              <thead>
                <tr><th>Document</th><th>Submitted By</th><th>Status</th></tr>
              </thead>
              <tbody>
                @for (doc of summary()!.recent_documents; track doc.id) {
                  <tr>
                    <td>
                      <a [routerLink]="['/document-review']" [queryParams]="{ documentId: doc.id }">
                        {{ doc.original_file_name }}
                      </a>
                    </td>
                    <td class="di-muted">{{ doc.submitted_by }}</td>
                    <td><di-status-badge [status]="doc.status" /></td>
                  </tr>
                }
              </tbody>
            </table>
          }
        </div>
      </div>
    }
  `,
  styles: `
    .di-context-card {
      display: flex; flex-wrap: wrap; gap: 20px; padding: 12px 16px; margin-bottom: 20px; font-size: 0.88rem;
    }
    .di-kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }
    .di-two-col {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 16px;
    }
    h3 { margin: 0 0 16px; font-size: 1rem; }
    .di-bar-list { display: flex; flex-direction: column; gap: 12px; }
    .di-bar-row { display: grid; grid-template-columns: 160px 1fr 56px; align-items: center; gap: 12px; font-size: 0.88rem; }
    .di-bar-track { height: 8px; background: var(--di-surface-subtle); border-radius: 999px; overflow: hidden; }
    .di-bar-fill { height: 100%; background: var(--di-primary); border-radius: 999px; }
    .di-simple-table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
    .di-simple-table th, .di-simple-table td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--di-border); }
    a { color: var(--di-primary); text-decoration: none; }
    a:hover { text-decoration: underline; }
  `,
})
export class DashboardComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly documentsApi = inject(DocumentsApiService);
  private readonly notifications = inject(NotificationService);

  readonly dateFilter = signal<DateRangeFilter>('30d');
  readonly loading = signal(true);
  readonly summary = signal<DocumentSummary | null>(null);

  readonly activeTenantName = computed(() => {
    const id = this.auth.activeTenantId();
    const t = this.auth.tenants().find((x) => x.id === id);
    return t ? t.display_name || t.name : id || '—';
  });

  readonly activeWorkspaceName = computed(() => {
    const id = this.auth.activeWorkspaceId();
    const w = this.auth.workspaces().find((x) => x.id === id);
    return w ? w.name : id || '—';
  });

  readonly processedRateSubtitle = computed(() => {
    const s = this.summary();
    if (!s || s.total_documents === 0) return '0% completed';
    const pct = ((s.processed_documents / s.total_documents) * 100).toFixed(1);
    return `${pct}% completed`;
  });

  readonly avgProcessingDisplay = computed(() => {
    const secs = this.summary()?.avg_processing_seconds;
    return secs !== null && secs !== undefined ? `${secs}s` : '—';
  });

  ngOnInit(): void {
    this.loadSummary();
  }

  onDateRangeChange(range: DateRangeFilter): void {
    this.dateFilter.set(range);
    this.loadSummary();
  }

  private loadSummary(): void {
    this.loading.set(true);
    this.documentsApi.getSummary(this.dateFilter()).subscribe({
      next: (data) => {
        this.summary.set(data);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        const msg = err?.error?.error?.message || 'Failed to load dashboard summary.';
        this.notifications.error(msg);
      },
    });
  }
}
