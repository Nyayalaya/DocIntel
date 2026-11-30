import { Component, OnInit, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { HealthService } from '../../core/services/health.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-system-settings',
  standalone: true,
  imports: [PageHeaderComponent, StatusBadgeComponent, MatButtonModule],
  template: `
    <di-page-header title="System Settings & Diagnostics" subtitle="Live connectivity to DocIntel™ FastAPI backend">
      <button mat-flat-button color="primary" (click)="refresh()">Refresh Health</button>
    </di-page-header>

    <div class="di-diag-grid">
      <div class="di-card">
        <h3>Backend Liveness (<code>/health/live</code>)</h3>
        <di-status-badge [status]="health.liveHealth()?.status || 'Unavailable'" />
        <p class="di-muted">Service: {{ health.liveHealth()?.service || 'Not connected' }}</p>
        <p class="di-muted">Version: {{ health.liveHealth()?.version || '-' }}</p>
      </div>

      <div class="di-card">
        <h3>Backend Readiness (<code>/health/ready</code>)</h3>
        <di-status-badge [status]="health.readyHealth()?.status || 'Unavailable'" />
        <p class="di-muted">Database: {{ health.readyHealth()?.checks?.['database'] || 'Unknown' }}</p>
      </div>

      <div class="di-card">
        <h3>Platform Info (<code>/api/v1/system/info</code>)</h3>
        <p><strong>{{ health.systemInfo()?.product || 'DocIntel™' }}</strong></p>
        <p class="di-muted">RAG Enabled: {{ health.systemInfo()?.rag_enabled ?? false }}</p>
        <p class="di-muted">OCR Provider: {{ health.systemInfo()?.ocr_provider || 'none' }}</p>
      </div>
    </div>
  `,
  styles: `
    .di-diag-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
    h3 { margin: 0 0 12px; font-size: 1rem; }
  `,
})
export class SystemSettingsComponent implements OnInit {
  readonly health = inject(HealthService);

  ngOnInit(): void {
    this.refresh();
  }

  refresh(): void {
    this.health.checkLive().subscribe();
    this.health.checkReady().subscribe();
    this.health.loadSystemInfo().subscribe();
  }
}
