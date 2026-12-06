import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NotificationService } from '../../core/services/notification.service';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import {
  PlatformApiUsage,
  PlatformCredentialRow,
  PlatformOverviewService,
} from '../core/platform-overview.service';

@Component({
  selector: 'di-platform-api-management',
  standalone: true,
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    PageHeaderComponent,
    KpiCardComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      title="API & Usage Governance"
      subtitle="Zero-downtime key rotation, credential blacklisting, IP allowlists, and consumption telemetry"
    />

    @if (usage(); as u) {
      <div class="di-kpi-grid">
        <di-kpi-card label="Total API Requests" [value]="u.total_requests" icon="api" />
        <di-kpi-card label="Success Rate" [value]="u.success_rate + '%'" icon="check_circle" />
        <di-kpi-card label="Avg Latency" [value]="u.avg_latency_ms + ' ms'" icon="speed" />
        <di-kpi-card label="Data Transferred" [value]="(u.total_bytes / 1024).toFixed(1) + ' KB'" icon="storage" />
      </div>
    }

    @if (rotatedSecret(); as sec) {
      <div class="di-secret-banner">
        <strong>Rotated Key Issued (copy now):</strong>
        <code>client_id={{ sec.client_id }}</code> ·
        <code>client_secret={{ sec.client_secret }}</code> (v{{ sec.key_version }})
        <button mat-button (click)="rotatedSecret.set(null)">Dismiss</button>
      </div>
    }

    <div class="di-card di-pad">
      <table mat-table [dataSource]="credentials()" class="di-table">
        <ng-container matColumnDef="clientId">
          <th mat-header-cell *matHeaderCellDef>Client ID</th>
          <td mat-cell *matCellDef="let c"><code>{{ c.client_id }}</code></td>
        </ng-container>
        <ng-container matColumnDef="label">
          <th mat-header-cell *matHeaderCellDef>Label</th>
          <td mat-cell *matCellDef="let c">{{ c.label || '—' }}</td>
        </ng-container>
        <ng-container matColumnDef="version">
          <th mat-header-cell *matHeaderCellDef>Version</th>
          <td mat-cell *matCellDef="let c">v{{ c.key_version }}</td>
        </ng-container>
        <ng-container matColumnDef="status">
          <th mat-header-cell *matHeaderCellDef>Status</th>
          <td mat-cell *matCellDef="let c">
            <di-status-badge [status]="c.status" />
          </td>
        </ng-container>
        <ng-container matColumnDef="actions">
          <th mat-header-cell *matHeaderCellDef>Action</th>
          <td mat-cell *matCellDef="let c">
            <button mat-icon-button color="primary" matTooltip="Rotate Key (24h Grace)" (click)="rotate(c)">
              <mat-icon>autorenew</mat-icon>
            </button>
            <button
              mat-icon-button
              color="warn"
              [matTooltip]="c.status === 'blacklisted' ? 'Unblacklist' : 'Blacklist Key'"
              (click)="toggleBlacklist(c)"
            >
              <mat-icon>{{ c.status === 'blacklisted' ? 'lock_open' : 'block' }}</mat-icon>
            </button>
          </td>
        </ng-container>
        <tr mat-header-row *matHeaderRowDef="['clientId', 'label', 'version', 'status', 'actions']"></tr>
        <tr mat-row *matRowDef="let row; columns: ['clientId', 'label', 'version', 'status', 'actions']"></tr>
      </table>
    </div>
  `,
  styles: `
    .di-kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin-bottom: 16px; }
    .di-pad { padding: 16px; }
    .di-table { width: 100%; }
    .di-secret-banner { background: #eff6ff; border: 1px solid #93c5fd; border-radius: 8px; padding: 10px 14px; margin-bottom: 12px; display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  `,
})
export class PlatformApiManagementComponent implements OnInit {
  private readonly service = inject(PlatformOverviewService);
  private readonly notify = inject(NotificationService);

  readonly usage = signal<PlatformApiUsage | null>(null);
  readonly credentials = signal<PlatformCredentialRow[]>([]);
  readonly rotatedSecret = signal<{ client_id: string; client_secret: string; key_version: number } | null>(null);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.service.getApiUsage().subscribe((u) => this.usage.set(u));
    this.service.listCredentials().subscribe((rows) => this.credentials.set(rows));
  }

  rotate(c: PlatformCredentialRow): void {
    this.service.rotateCredential(c.id).subscribe((res) => {
      this.rotatedSecret.set(res);
      this.notify.success(`Rotated to v${res.key_version} (old key valid 24h).`);
      this.load();
    });
  }

  toggleBlacklist(c: PlatformCredentialRow): void {
    const next = c.status !== 'blacklisted';
    this.service.blacklistCredential(c.id, next).subscribe(() => {
      this.notify.success(next ? 'API Key blacklisted.' : 'API Key restored.');
      this.load();
    });
  }
}
