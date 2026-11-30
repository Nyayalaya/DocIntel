import { Component, computed, inject, signal } from '@angular/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { AuthService } from '../../core/auth/auth.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-dashboard',
  standalone: true,
  imports: [
    PageHeaderComponent,
    KpiCardComponent,
    StatusBadgeComponent,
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
        <mat-select [value]="dateFilter()" (selectionChange)="dateFilter.set($event.value)">
          <mat-option value="7d">Last 7 days</mat-option>
          <mat-option value="30d">Last 30 days</mat-option>
          <mat-option value="90d">Last 90 days</mat-option>
        </mat-select>
      </mat-form-field>
    </di-page-header>

    <div class="di-card di-context-card">
      <div><strong>User:</strong> {{ auth.session()?.subject || '—' }}</div>
      <div><strong>Tenant:</strong> {{ activeTenantName() }}</div>
      <div><strong>Workspace:</strong> {{ activeWorkspaceName() }}</div>
      <div><strong>Roles:</strong> {{ auth.session()?.roles?.join(', ') || '—' }}</div>
    </div>

    <div class="di-mock-banner">
      <strong>Preview Notice:</strong> Metrics below are representative <em>sample/mock data</em> until backend document processing APIs are connected in Phase 2+.
    </div>

    <div class="di-kpi-grid">
      <di-kpi-card label="Total Documents" value="1,284" subtitle="Sample volume" icon="description" [isMock]="true" />
      <di-kpi-card label="Documents Processed" value="1,190" subtitle="92.7% completed" icon="check_circle" [isMock]="true" />
      <di-kpi-card label="Processing in Progress" value="28" subtitle="Active jobs" icon="autorenew" [isMock]="true" />
      <di-kpi-card label="Pending Review" value="49" subtitle="Human-in-the-loop" icon="rate_review" [isMock]="true" />
      <di-kpi-card label="Failed Processing" value="17" subtitle="Requires attention" icon="error_outline" [isMock]="true" />
      <di-kpi-card label="Avg Processing Time" value="4.2s" subtitle="Per document" icon="speed" [isMock]="true" />
    </div>

    <div class="di-two-col">
      <div class="di-card">
        <h3>Documents by Industry (Sample)</h3>
        <div class="di-bar-list">
          @for (row of industryBreakdown; track row.name) {
            <div class="di-bar-row">
              <span>{{ row.name }}</span>
              <div class="di-bar-track"><div class="di-bar-fill" [style.width.%]="row.pct"></div></div>
              <strong>{{ row.count }}</strong>
            </div>
          }
        </div>
      </div>

      <div class="di-card">
        <h3>Recent Documents (Sample)</h3>
        <table class="di-simple-table">
          <thead>
            <tr><th>Document</th><th>Source App</th><th>Status</th></tr>
          </thead>
          <tbody>
            @for (doc of recentDocs; track doc.name) {
              <tr>
                <td>{{ doc.name }}</td>
                <td class="di-muted">{{ doc.source }}</td>
                <td><di-status-badge [status]="doc.status" /></td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    </div>
  `,
  styles: `
    .di-context-card {
      display: flex; flex-wrap: wrap; gap: 20px; padding: 12px 16px; margin-bottom: 14px; font-size: 0.88rem;
    }
    .di-mock-banner {
      background: var(--di-warning-soft);
      border: 1px solid #fde68a;
      color: var(--di-warning);
      padding: 10px 14px;
      border-radius: 8px;
      margin-bottom: 20px;
      font-size: 0.88rem;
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
  `,
})
export class DashboardComponent {
  readonly auth = inject(AuthService);
  readonly dateFilter = signal('30d');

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

  readonly industryBreakdown = [
    { name: 'Healthcare & Pharma', count: 480, pct: 78 },
    { name: 'Smart Manufacturing', count: 360, pct: 58 },
    { name: 'Judiciary & Legal', count: 254, pct: 41 },
    { name: 'Water & Utilities', count: 190, pct: 31 },
  ];

  readonly recentDocs = [
    { name: 'INV-2026-0412.pdf', source: 'NexMed Angular UI', status: 'Processed' },
    { name: 'LINE4-SHIFT-LOG.pdf', source: 'MES Portal', status: 'Review Required' },
    { name: 'WQ-LAB-8891.pdf', source: 'Water LIMS', status: 'Processing' },
    { name: 'CASE-2026-119.pdf', source: 'Judiciary Portal', status: 'Queued' },
  ];
}
