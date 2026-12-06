import { JsonPipe } from '@angular/common';
import { Component, OnDestroy, inject, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import Swal from 'sweetalert2';
import { DocumentPreviewExtract } from '../../../core/models/api.models';
import { DocumentsApiService } from '../../../core/services/documents-api.service';
import { StatusBadgeComponent } from '../../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-document-upload-wizard',
  standalone: true,
  imports: [
    JsonPipe,
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatIconModule,
    MatSelectModule,
    StatusBadgeComponent,
  ],
  template: `
    <div class="di-card di-wizard-card">
      <div class="di-upload-bar">
        <input
          type="file"
          accept=".pdf,.png,.jpg,.jpeg"
          (change)="onFileSelected($event)"
          aria-label="Select document file"
        />
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
          <mat-label>OCR Languages</mat-label>
          <mat-select [(ngModel)]="ocrLanguages">
            <mat-option value="hi,en">Hindi + English (hi, en)</mat-option>
            <mat-option value="en">English Only (en)</mat-option>
            <mat-option value="ar,en">Arabic + English (ar, en)</mat-option>
            <mat-option value="zh,en">CJK / Chinese + English (zh, en)</mat-option>
            <mat-option value="ru,en">Cyrillic / Russian + English (ru, en)</mat-option>
            <mat-option value="mr,en">Marathi + English (mr, en)</mat-option>
            <mat-option value="ta,en">Tamil + English (ta, en)</mat-option>
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
          <mat-label>Document Type Hint (optional)</mat-label>
          <input matInput [(ngModel)]="documentTypeHint" placeholder="e.g. invoice, petition, report" />
        </mat-form-field>
        <label class="di-idp-toggle">
          <input type="checkbox" [(ngModel)]="runIdpExtraction" />
          <span>AI IDP JSON (Gemini / Ollama)</span>
        </label>
        <button
          mat-flat-button
          color="primary"
          [disabled]="!selectedFile() || extracting()"
          (click)="extractPreview()"
        >
          <mat-icon>auto_awesome</mat-icon>
          {{ extracting() ? 'Extracting...' : 'Extract Preview' }}
        </button>
      </div>

      @if (preview(); as pv) {
        <div class="di-split-wizard">
          <div class="di-pane di-left-pane">
            <div class="di-pane-header">
              <strong>Original Document</strong>
              <span class="di-muted">{{ pv.original_file_name }} ({{ pv.page_count }} page(s))</span>
            </div>
            @if (previewSafeUrl(); as url) {
              @if (pv.content_type === 'application/pdf') {
                <iframe [src]="url" class="di-pdf-frame" title="Original PDF Preview"></iframe>
              } @else {
                <img [src]="url" class="di-img-preview" alt="Original Image Preview" />
              }
            }
          </div>

          <div class="di-pane di-right-pane">
            <div class="di-pane-header">
              <strong>Extracted Content (Preview — Not Saved Yet)</strong>
              <div class="di-confirm-actions">
                <button mat-button (click)="discardPreview()">Discard</button>
                <button
                  mat-flat-button
                  color="primary"
                  [disabled]="confirming()"
                  (click)="confirmSave()"
                >
                  <mat-icon>check_circle</mat-icon>
                  {{ confirming() ? 'Saving...' : 'Confirm & Save to Database' }}
                </button>
              </div>
            </div>

            <div class="di-preview-tabs">
              <button
                mat-stroked-button
                [color]="previewTab() === 'pages' ? 'primary' : undefined"
                (click)="previewTab.set('pages')"
              >
                Pages &amp; Tables ({{ pv.page_count }})
              </button>
              <button
                mat-stroked-button
                [color]="previewTab() === 'markdown' ? 'primary' : undefined"
                (click)="previewTab.set('markdown')"
              >
                Structured Markdown
              </button>
              <button
                mat-stroked-button
                [color]="previewTab() === 'idp' ? 'primary' : undefined"
                (click)="previewTab.set('idp')"
              >
                Enterprise IDP JSON
              </button>
            </div>

            @if ((pv.ocr_warnings?.length ?? 0) > 0) {
              <div class="di-warning-banner">
                <mat-icon>warning_amber</mat-icon>
                <span>{{ pv.ocr_warnings?.length }} low-confidence OCR span(s) flagged for review.</span>
              </div>
            }

            @if (previewTab() === 'markdown') {
              <pre class="di-json-pre">{{ pv.structured_markdown || '(No structured Markdown generated)' }}</pre>
            } @else if (previewTab() === 'idp') {
              <pre class="di-json-pre">{{ pv.idp_data ? (pv.idp_data | json) : '(Run with AI IDP JSON enabled to view standardized output)' }}</pre>
            } @else {
              <div class="di-pages-scroll">
                @for (p of pv.pages; track p.page_number) {
                  <div class="di-page-box">
                    <div class="di-page-meta">
                      <strong>Page {{ p.page_number }}</strong>
                      <di-status-badge [status]="p.selected_engine" />
                      <span class="di-muted">{{ p.detected_content_type }}</span>
                    </div>
                    <textarea
                      class="di-extracted-textarea"
                      [(ngModel)]="p.text"
                      rows="10"
                      aria-label="Extracted text for page"
                    ></textarea>
                    @if (p.tables.length > 0) {
                      <div class="di-tables-section">
                        <strong>Detected Tables ({{ p.tables.length }})</strong>
                        @for (tbl of p.tables; track tbl.table_index) {
                          <table class="di-mini-table">
                            @for (row of tbl.rows; track $index) {
                              <tr>
                                @for (cell of row; track $index) {
                                  <td>{{ cell }}</td>
                                }
                              </tr>
                            }
                          </table>
                        }
                      </div>
                    }
                  </div>
                }
              </div>
            }
          </div>
        </div>
      }
    </div>
  `,
  styles: `
    .di-wizard-card { padding: 20px; margin-bottom: 16px; }
    .di-upload-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
    .di-hint-field { width: 260px; }
    .di-idp-toggle { display: inline-flex; align-items: center; gap: 6px; font-size: 0.88rem; cursor: pointer; }
    .di-split-wizard {
      display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px;
      border-top: 1px solid var(--di-border); padding-top: 16px;
    }
    .di-pane { border: 1px solid var(--di-border); border-radius: 8px; padding: 12px; background: var(--di-surface-subtle); }
    .di-pane-header { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
    .di-confirm-actions { display: flex; gap: 8px; }
    .di-preview-tabs { display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
    .di-warning-banner {
      display: flex; align-items: center; gap: 8px; padding: 8px 12px; margin-bottom: 10px;
      border-radius: 6px; border: 1px solid #f59e0b; background: #fffbeb; color: #92400e; font-size: 0.85rem;
    }
    .di-pdf-frame { width: 100%; height: 540px; border: 1px solid var(--di-border); border-radius: 6px; background: #fff; }
    .di-img-preview { max-width: 100%; max-height: 540px; object-fit: contain; display: block; margin: 0 auto; }
    .di-pages-scroll { max-height: 540px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
    .di-page-box { background: #fff; border: 1px solid var(--di-border); border-radius: 6px; padding: 10px; }
    .di-page-meta { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
    .di-extracted-textarea {
      width: 100%; box-sizing: border-box; font-family: monospace; font-size: 0.84rem;
      padding: 8px; border: 1px solid var(--di-border); border-radius: 6px; resize: vertical;
    }
    .di-tables-section { margin-top: 8px; overflow-x: auto; }
    .di-mini-table { width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 0.8rem; }
    .di-mini-table td { border: 1px solid var(--di-border); padding: 4px 6px; }
    .di-json-pre {
      margin: 10px 0 0; max-height: 460px; overflow: auto; background: #fff;
      border: 1px solid var(--di-border); border-radius: 6px; padding: 12px;
      font-family: monospace; font-size: 0.82rem; white-space: pre-wrap;
    }
    @media (max-width: 1000px) { .di-split-wizard { grid-template-columns: 1fr; } }
  `,
})
export class DocumentUploadWizardComponent implements OnDestroy {
  private readonly api = inject(DocumentsApiService);
  private readonly sanitizer = inject(DomSanitizer);

  readonly saved = output<void>();
  readonly selectedFile = signal<File | null>(null);
  readonly preview = signal<DocumentPreviewExtract | null>(null);
  readonly previewSafeUrl = signal<SafeResourceUrl | null>(null);
  readonly extracting = signal(false);
  readonly confirming = signal(false);
  readonly previewTab = signal<'pages' | 'markdown' | 'idp'>('pages');

  private rawObjectUrl: string | null = null;
  documentTypeHint = '';
  ocrLanguages = 'hi,en';
  runIdpExtraction = false;

  ngOnDestroy(): void {
    this.revokePreviewUrl();
  }

  private revokePreviewUrl(): void {
    if (this.rawObjectUrl) {
      URL.revokeObjectURL(this.rawObjectUrl);
      this.rawObjectUrl = null;
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0] ?? null;
    this.selectedFile.set(file);
    this.preview.set(null);
    this.revokePreviewUrl();
    if (file) {
      this.rawObjectUrl = URL.createObjectURL(file);
      this.previewSafeUrl.set(this.sanitizer.bypassSecurityTrustResourceUrl(this.rawObjectUrl));
    } else {
      this.previewSafeUrl.set(null);
    }
  }

  extractPreview(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.extracting.set(true);
    void Swal.fire({
      title: 'Processing Document...',
      text: `Extracting text, tables & OCR from ${file.name}`,
      allowOutsideClick: false,
      allowEscapeKey: false,
      didOpen: () => Swal.showLoading(),
    });
    this.api
      .previewExtract(file, this.ocrLanguages, this.documentTypeHint, this.runIdpExtraction)
      .subscribe({
        next: (res) => {
          this.preview.set(res);
          this.extracting.set(false);
          const hasContent =
            res.combined_text.trim().length > 0 || res.pages.some((p) => p.tables.length > 0);
          void Swal.fire({
            icon: hasContent ? 'success' : 'warning',
            title: hasContent ? 'Extraction Complete' : 'No Readable Text Found',
            text: hasContent
              ? `Processed ${res.page_count} page(s). Review and click Confirm & Save.`
              : 'The document was processed, but no readable text or tables were detected.',
            timer: 2500,
            showConfirmButton: !hasContent,
          });
        },
        error: (err) => {
          this.extracting.set(false);
          void Swal.fire({
            icon: 'error',
            title: 'Extraction Failed',
            text: err?.error?.error?.message || 'Failed to extract document preview.',
          });
        },
      });
  }

  confirmSave(): void {
    const file = this.selectedFile();
    const pv = this.preview();
    if (!file || !pv) return;
    this.confirming.set(true);
    void Swal.fire({
      title: 'Saving Document...',
      text: 'Storing file and creating database records...',
      allowOutsideClick: false,
      allowEscapeKey: false,
      didOpen: () => Swal.showLoading(),
    });
    this.api.confirmUpload(file, pv.pages, this.documentTypeHint, pv.idp_data).subscribe({
      next: (savedDoc) => {
        this.confirming.set(false);
        void Swal.fire({
          icon: 'success',
          title: 'Document Saved',
          text: `'${savedDoc.original_file_name}' has been saved to the database.`,
          timer: 2200,
          showConfirmButton: false,
        });
        this.discardPreview();
        this.saved.emit();
      },
      error: (err) => {
        this.confirming.set(false);
        void Swal.fire({
          icon: 'error',
          title: 'Save Failed',
          text: err?.error?.error?.message || 'Failed to confirm and save document.',
        });
      },
    });
  }

  discardPreview(): void {
    this.preview.set(null);
    this.selectedFile.set(null);
    this.previewSafeUrl.set(null);
    this.revokePreviewUrl();
  }
}
