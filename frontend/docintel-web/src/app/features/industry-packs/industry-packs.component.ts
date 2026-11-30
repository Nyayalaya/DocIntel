import { Component, signal } from '@angular/core';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-industry-packs',
  standalone: true,
  imports: [PageHeaderComponent, StatusBadgeComponent, MatSlideToggleModule],
  template: `
    <di-page-header
      title="Industry Packs"
      subtitle="Versioned domain extensions isolated from the generic DocIntel™ core"
    />
    <div class="di-pack-grid">
      @for (pack of packs(); track pack.code) {
        <div class="di-card">
          <div class="di-pack-top">
            <div>
              <h3>{{ pack.name }}</h3>
              <span class="di-muted">{{ pack.code }} · v{{ pack.version }}</span>
            </div>
            <mat-slide-toggle [checked]="pack.enabled" (change)="togglePack(pack.code)" />
          </div>
          <p class="di-muted">{{ pack.description }}</p>
          <di-status-badge [status]="pack.enabled ? 'Active' : 'Disabled'" />
        </div>
      }
    </div>
  `,
  styles: `
    .di-pack-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; }
    .di-pack-top { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px; }
    h3 { margin: 0 0 4px; font-size: 1.05rem; }
  `,
})
export class IndustryPacksComponent {
  readonly packs = signal([
    { code: 'healthcare_pharma', name: 'Healthcare & Pharma', version: '1.0.0', enabled: true, description: 'Invoices, batch/expiry certificates, lab reports.' },
    { code: 'water_utility', name: 'Water & Utilities', version: '1.0.0', enabled: false, description: 'Water-quality reports, sampling sheets, compliance.' },
    { code: 'judiciary_legal', name: 'Judiciary & Legal', version: '1.0.0', enabled: false, description: 'Petitions, affidavits, court orders, judgments.' },
    { code: 'smart_factory', name: 'Smart Manufacturing', version: '1.0.0', enabled: false, description: 'Production logbooks, shift & inspection sheets.' },
  ]);

  togglePack(code: string): void {
    this.packs.update((list) => list.map((p) => (p.code === code ? { ...p, enabled: !p.enabled } : p)));
  }
}
