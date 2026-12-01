import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DocumentTypeItem } from '../../core/models/api.models';
import { ExtractionApiService } from '../../core/services/extraction-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-industry-packs',
  standalone: true,
  imports: [
    RouterLink,
    PageHeaderComponent,
    StatusBadgeComponent,
    LoadingStateComponent,
    EmptyStateComponent,
  ],
  template: `
    <di-page-header
      title="Industry Packs & Document Types"
      subtitle="Configured domain document types isolated from the generic DocIntel™ core"
    />

    @if (loading()) {
      <di-loading-state message="Loading configured document types..." />
    } @else if (documentTypes().length === 0) {
      <di-empty-state
        icon="extension"
        title="No document types configured"
        description="Create tenant document types and extraction schemas in Extraction Schemas to configure domain processing."
      />
    } @else {
      <div class="di-pack-grid">
        @for (docType of documentTypes(); track docType.id) {
          <div class="di-card">
            <div class="di-pack-top">
              <div>
                <h3>{{ docType.name }}</h3>
                <span class="di-muted"><code>{{ docType.code }}</code></span>
              </div>
              <di-status-badge [status]="docType.is_active ? 'Active' : 'Disabled'" />
            </div>
            <p class="di-muted">{{ docType.description || 'No description provided.' }}</p>
            <a routerLink="/extraction-schemas">Configure Schemas →</a>
          </div>
        }
      </div>
    }
  `,
  styles: `
    .di-pack-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; }
    .di-pack-top { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px; }
    h3 { margin: 0 0 4px; font-size: 1.05rem; }
    a { color: var(--di-primary); text-decoration: none; font-size: 0.88rem; }
    a:hover { text-decoration: underline; }
  `,
})
export class IndustryPacksComponent implements OnInit {
  private readonly extractionApi = inject(ExtractionApiService);
  private readonly notifications = inject(NotificationService);

  readonly loading = signal(true);
  readonly documentTypes = signal<DocumentTypeItem[]>([]);

  ngOnInit(): void {
    this.extractionApi.listDocumentTypes().subscribe({
      next: (types) => {
        this.documentTypes.set(types);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to load document types.');
      },
    });
  }
}
