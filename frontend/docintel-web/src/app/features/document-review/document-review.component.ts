import { Component, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-document-review',
  standalone: true,
  imports: [PageHeaderComponent, StatusBadgeComponent, MatButtonModule, MatFormFieldModule, MatInputModule, FormsModule],
  template: `
    <di-page-header
      title="Document Review"
      subtitle="Compare original document evidence against extracted structured fields"
    >
      <button mat-stroked-button color="warn">Reject</button>
      <button mat-flat-button color="primary">Approve</button>
    </di-page-header>

    <div class="di-review-split">
      <div class="di-card di-preview-pane">
        <h3>Original Document Preview</h3>
        <div class="di-preview-placeholder">
          PDF / Image viewer canvas binds to signed document URL in Phase 2+.
        </div>
      </div>

      <div class="di-card">
        <h3>Extracted Fields (Sample Contract)</h3>
        @for (field of fields(); track field.path) {
          <div class="di-field-row">
            <div class="di-field-head">
              <strong>{{ field.path }}</strong>
              <di-status-badge [status]="field.validation" />
            </div>
            <div class="di-field-val">{{ field.value }}</div>
            <div class="di-muted di-field-meta">
              Source: Page {{ field.page }} · Confidence: {{ field.confidence ?? 'Not supplied' }}
            </div>
          </div>
        }

        <mat-form-field appearance="outline" class="di-comment-box">
          <mat-label>Reviewer Comments</mat-label>
          <textarea matInput rows="3" [(ngModel)]="comment" placeholder="Add verification note..."></textarea>
        </mat-form-field>
      </div>
    </div>
  `,
  styles: `
    .di-review-split { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .di-preview-placeholder {
      height: 360px; border: 2px dashed var(--di-border); border-radius: 8px;
      display: grid; place-items: center; color: var(--di-text-muted); padding: 24px; text-align: center;
    }
    .di-field-row { padding: 12px 0; border-bottom: 1px solid var(--di-border); }
    .di-field-head { display: flex; justify-content: space-between; align-items: center; }
    .di-field-val { margin: 4px 0; font-size: 0.95rem; }
    .di-field-meta { font-size: 0.78rem; }
    .di-comment-box { width: 100%; margin-top: 16px; }
    @media (max-width: 960px) { .di-review-split { grid-template-columns: 1fr; } }
  `,
})
export class DocumentReviewComponent {
  comment = '';
  readonly fields = signal([
    { path: 'document_number', value: 'DOC-2026-0091', validation: 'Valid', page: 1, confidence: null },
    { path: 'issue_date', value: '2026-11-28', validation: 'Warning', page: 1, confidence: 0.84 },
  ]);
}
