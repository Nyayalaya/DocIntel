import { Component, input } from '@angular/core';
import { DocumentDetail } from '../../../core/models/api.models';
import { StatusBadgeComponent } from '../../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-source-pages-pane',
  standalone: true,
  imports: [StatusBadgeComponent],
  template: `
    <div class="di-card di-pane">
      <div class="di-pane-head">
        <h3>Extracted Source Text &amp; Tables</h3>
        @if (documentDetail(); as detail) {
          <di-status-badge [status]="detail.status" />
        }
      </div>
      @if (documentDetail(); as detail) {
        <div class="di-scroll-pane">
          @for (page of detail.pages; track page.page_number) {
            <div class="di-source-block">
              <div class="di-muted">
                Page {{ page.page_number }} · {{ page.selected_engine }}
              </div>
              <pre class="di-source-pre">{{ page.extraction_result.text || '(no text)' }}</pre>
              @if (page.extraction_result.tables?.length) {
                <div class="di-muted">Tables detected: {{ page.extraction_result.tables?.length }}</div>
              }
            </div>
          }
        </div>
      } @else {
        <p class="di-muted">Select an uploaded document above to inspect its extracted text.</p>
      }
    </div>
  `,
  styles: `
    .di-pane { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
    .di-pane-head { display: flex; justify-content: space-between; align-items: center; }
    .di-scroll-pane { max-height: 620px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
    .di-source-block { background: var(--di-surface-subtle); border: 1px solid var(--di-border); border-radius: 6px; padding: 10px; }
    .di-source-pre { white-space: pre-wrap; font-family: monospace; font-size: 0.82rem; margin: 6px 0 0; }
  `,
})
export class SourcePagesPaneComponent {
  readonly documentDetail = input<DocumentDetail | null>(null);
}
