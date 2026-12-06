import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { PlatformOverview } from '../../core/models/api.models';
import { NotificationService } from '../../core/services/notification.service';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { PlatformOverviewService } from '../core/platform-overview.service';

@Component({
  selector: 'di-platform-security',
  standalone: true,
  imports: [
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    KpiCardComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      title="Security & Operations Center"
      subtitle="Platform security posture, outbox worker queues, and dead-letter recovery"
    >
      <button mat-flat-button color="primary" (click)="replayDlq()">
        <mat-icon>replay</mat-icon> Replay Dead-Letter Queue
      </button>
    </di-page-header>

    @if (overview(); as ov) {
      <div class="di-kpi-grid">
        <di-kpi-card label="Running Jobs" [value]="ov.kpis.running_jobs" icon="settings_suggest" />
        <di-kpi-card label="Outbox Pending" [value]="ov.kpis.pending_outbox" icon="schedule" />
        <di-kpi-card label="Dead-Letter Events" [value]="ov.kpis.dead_letter_outbox" icon="warning" />
      </div>

      <mat-card>
        <mat-card-header>
          <mat-card-title>Security & Isolation Guardrails</mat-card-title>
        </mat-card-header>
        <mat-card-content>
          <div class="di-row">
            <span>JWT + HttpOnly Refresh + CSRF Double-Submit</span>
            <di-status-badge status="Enforced" />
          </div>
          <div class="di-row">
            <span>3-Tier Feature + RBAC Inheritance (require_access)</span>
            <di-status-badge status="Enforced" />
          </div>
          <div class="di-row">
            <span>AES-256-GCM BYOS Credential Envelope Encryption</span>
            <di-status-badge status="Enforced" />
          </div>
          <div class="di-row">
            <span>M2M Key Rotation, Blacklist & IP CIDR Allowlist</span>
            <di-status-badge status="Enforced" />
          </div>
          <div class="di-row">
            <span>RAG Untrusted-Data Delimiters & Tenant Pre-Filtering</span>
            <di-status-badge status="Enforced" />
          </div>
        </mat-card-content>
      </mat-card>
    }
  `,
  styles: `
    .di-kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 16px; }
    .di-row { display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--di-border); }
  `,
})
export class PlatformSecurityComponent implements OnInit {
  private readonly service = inject(PlatformOverviewService);
  private readonly notify = inject(NotificationService);
  readonly overview = signal<PlatformOverview | null>(null);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.service.getOverview().subscribe((res) => this.overview.set(res));
  }

  replayDlq(): void {
    this.service.replayDlq().subscribe((res) => {
      this.notify.success(`Re-queued ${res.replayed} dead-letter event(s).`);
      this.load();
    });
  }
}
