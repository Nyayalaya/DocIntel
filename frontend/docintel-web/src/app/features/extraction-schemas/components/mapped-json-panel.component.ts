import { Component, input, model, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'di-mapped-json-panel',
  standalone: true,
  imports: [FormsModule, MatButtonModule, MatIconModule],
  template: `
    <div class="di-json-section">
      <div class="di-rule-head">
        <strong>Beautified JSON Output (Ready for External Systems)</strong>
        <div class="di-actions">
          <button mat-button (click)="copyJson.emit()" [disabled]="!jsonOutputText()">
            <mat-icon>content_copy</mat-icon> Copy JSON
          </button>
          <button
            mat-flat-button
            color="accent"
            [disabled]="!canSave() || !jsonOutputText() || savingJson()"
            (click)="saveReviewed.emit()"
          >
            <mat-icon>cloud_done</mat-icon>
            {{ savingJson() ? 'Saving...' : 'Save Reviewed JSON' }}
          </button>
        </div>
      </div>
      <textarea
        class="di-json-editor"
        rows="14"
        [(ngModel)]="jsonOutputText"
        placeholder="Click 'Map & Save to DB' to generate beautified JSON..."
      ></textarea>
      @if (savedVersion()) {
        <div class="di-muted di-saved-meta">
          Saved in PostgreSQL (Version {{ savedVersion() }}) · Expose via
          <code>GET /api/v1/documents/{{ documentId() }}/export</code>
        </div>
      }
    </div>
  `,
  styles: `
    .di-json-section { display: flex; flex-direction: column; gap: 6px; margin-top: 12px; }
    .di-rule-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; flex-wrap: wrap; gap: 8px; }
    .di-actions { display: flex; gap: 8px; align-items: center; }
    .di-json-editor {
      width: 100%; box-sizing: border-box; font-family: monospace; font-size: 0.85rem;
      padding: 10px; border: 1px solid var(--di-border); border-radius: 6px; background: #0f172a; color: #e2e8f0;
    }
    .di-saved-meta { font-size: 0.8rem; }
  `,
})
export class MappedJsonPanelComponent {
  readonly jsonOutputText = model('');
  readonly canSave = input(false);
  readonly savingJson = input(false);
  readonly savedVersion = input<number | null>(null);
  readonly documentId = input('');

  readonly copyJson = output<void>();
  readonly saveReviewed = output<void>();
}
