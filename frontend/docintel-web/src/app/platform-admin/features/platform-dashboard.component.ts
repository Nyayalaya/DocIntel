import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { PlatformOverview } from '../../core/models/api.models';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { PlatformOverviewService } from '../core/platform-overview.service';

@Component({
  selector: 'di-platform-dashboard',
  standalone: true,
  imports: [
    RouterLink,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    KpiCardComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      title="Platform Administration Overview"
      subtitle="Global multi-tenant governance, AI/OCR/Vector infrastructure, and outbox queue health"
    >
      <a mat-flat-button color="primary" routerLink="/tenants">
        <mat-icon>domain</mat-icon> Manage Tenants
      </a>
    </di-page-header>

    @if (overview(); as ov) {
      <div class="di-kpi-grid">
        <di-kpi-card label="Total Tenants" [value]="ov.kpis.total_tenants" icon="domain" />
        <di-kpi-card label="Active Tenants" [value]="ov.kpis.active_tenants" icon="verified" />
        <di-kpi-card label="Total Documents" [value]="ov.kpis.total_documents" icon="description" />
        <di-kpi-card label="Running Jobs" [value]="ov.kpis.running_jobs" icon="settings_suggest" />
        <di-kpi-card label="Outbox Pending" [value]="ov.kpis.pending_outbox" icon="schedule" />
        <di-kpi-card label="Outbox Dead-Letter" [value]="ov.kpis.dead_letter_outbox" icon="error_outline" />
      </div>

      <div class="di-split">
        <mat-card>
          <mat-card-header>
            <mat-card-title>AI, OCR & Vector Provider Hub</mat-card-title>
            <mat-card-subtitle>Active Open/Closed provider bindings across the platform</mat-card-subtitle>
          </mat-card-header>
          <mat-card-content>
            <div class="di-row">
              <span>OCR Primary / Fallback</span>
              <code>{{ ov.providers.ocr_primary }} → {{ ov.providers.ocr_fallback }}</code>
            </div>
            <div class="di-row">
              <span>LLM Primary / Fallback</span>
              <code>{{ ov.providers.llm_primary }} → {{ ov.providers.llm_fallback }}</code>
            </div>
            <div class="di-row">
              <span>Registered LLM Adapters</span>
              <code>{{ ov.providers.registered_llms.join(', ') }}</code>
            </div>
            <div class="di-row">
              <span>Embedding Model</span>
              <code>{{ ov.providers.embedding_provider }} ({{ ov.providers.embedding_model }})</code>
            </div>
            <div class="di-row">
              <span>Portable Vector Store</span>
              <code>{{ ov.providers.vector_store }}</code>
            </div>
          </mat-card-content>
        </mat-card>

        <mat-card>
          <mat-card-header>
            <mat-card-title>Platform Governance & Operations</mat-card-title>
            <mat-card-subtitle>Quick jump to administrative controls</mat-card-subtitle>
          </mat-card-header>
          <mat-card-content class="di-ops">
            <div class="di-row">
              <span>Tenant Lifecycle & Feature Matrix</span>
              <a mat-stroked-button routerLink="/tenants">Open Tenants</a>
            </div>
            <div class="di-row">
              <span>Immutable Audit Ledger</span>
              <a mat-stroked-button routerLink="/audit-logs">Open Audit Center</a>
            </div>
            <div class="di-row">
              <span>Queue & Outbox Health</span>
              <di-status-badge [status]="ov.kpis.dead_letter_outbox === 0 ? 'Healthy' : 'Attention'" />
            </div>
          </mat-card-content>
        </mat-card>
      </div>
    }
  `,
  styles: `
    .di-kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin-bottom: 20px; }
    .di-split { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 16px; }
    .di-row { display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--di-border); gap: 12px; }
    .di-ops { display: flex; flex-direction: column; }
  `,
})
export class PlatformDashboardComponent implements OnInit {
  private readonly service = inject(PlatformOverviewService);
  readonly overview = signal<PlatformOverview | null>(null);

  ngOnInit(): void {
    this.service.getOverview().subscribe((res) => this.overview.set(res));
  }
}
