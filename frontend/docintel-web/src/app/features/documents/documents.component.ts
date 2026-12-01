import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { Router } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import Swal from 'sweetalert2';
import { AuthService } from '../../core/auth/auth.service';
import { DocumentPreviewExtract, DocumentRecord } from '../../core/models/api.models';
import { DocumentsApiService } from '../../core/services/documents-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-documents',
  standalone: true,
  imports: [
    DatePipe,
    DecimalPipe,
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatIconModule,
    MatSelectModule,
    MatTableModule,
    MatPaginatorModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header
      title="Documents & Upload Wizard"
      subtitle="Upload a PDF or image, preview extracted text & tables side-by-side, and confirm to persist"
    />

    @if (auth.hasPermission('document.upload')) {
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
              <mat-option value="mr,en">Marathi + English (mr, en)</mat-option>
              <mat-option value="ta,en">Tamil + English (ta, en)</mat-option>
              <mat-option value="ar,en">Arabic + English (ar, en)</mat-option>
            </mat-select>
          </mat-form-field>
          <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
            <mat-label>Document Type Hint (optional)</mat-label>
            <input matInput [(ngModel)]="documentTypeHint" placeholder="e.g. invoice, report" />
          </mat-form-field>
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
            </div>
          </div>
        }
      </div>
    }

    <div class="di-card di-table-card">
      <div class="di-table-header">
        <h3>Confirmed Documents</h3>
        <div class="di-search-bar">
          <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-search-field">
            <mat-label>Query over documents &amp; extracted text</mat-label>
            <input
              matInput
              [(ngModel)]="searchQuery"
              (keyup.enter)="runSearch()"
              placeholder="Search file name, type, or extracted text..."
            />
          </mat-form-field>
          <button mat-stroked-button color="primary" (click)="runSearch()">
            <mat-icon>search</mat-icon> Query
          </button>
          @if (searchQuery.trim()) {
            <button mat-button (click)="clearSearch()">Clear</button>
          }
        </div>
      </div>
      @if (loadingList()) {
        <di-loading-state message="Loading documents..." />
      } @else if (documents().length === 0) {
        <di-empty-state
          title="No confirmed documents yet"
          message="Upload a document above, review extracted text, and click Confirm & Save."
        />
      } @else {
        <table mat-table [dataSource]="documents()" class="di-table">
          <ng-container matColumnDef="name">
            <th mat-header-cell *matHeaderCellDef>File Name</th>
            <td mat-cell *matCellDef="let d">{{ d.original_file_name }}</td>
          </ng-container>
          <ng-container matColumnDef="type">
            <th mat-header-cell *matHeaderCellDef>Type</th>
            <td mat-cell *matCellDef="let d">{{ d.content_type }}</td>
          </ng-container>
          <ng-container matColumnDef="size">
            <th mat-header-cell *matHeaderCellDef>Size</th>
            <td mat-cell *matCellDef="let d">{{ d.file_size / 1024 | number: '1.1-1' }} KB</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>Status</th>
            <td mat-cell *matCellDef="let d"><di-status-badge [status]="d.status" /></td>
          </ng-container>
          <ng-container matColumnDef="created">
            <th mat-header-cell *matHeaderCellDef>Created</th>
            <td mat-cell *matCellDef="let d">{{ d.created_at | date: 'short' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef>Actions</th>
            <td mat-cell *matCellDef="let d">
              <div class="di-row-actions">
                <button mat-stroked-button (click)="viewApiExport(d, 'raw')">
                  <mat-icon>code</mat-icon>
                  Raw JSON
                </button>
                <button mat-stroked-button color="accent" (click)="viewApiExport(d, 'mapped')">
                  <mat-icon>data_object</mat-icon>
                  Mapped JSON
                </button>
                <button mat-stroked-button color="primary" (click)="openMapping(d.id)">
                  <mat-icon>schema</mat-icon>
                  Map to JSON
                </button>
                @if (auth.hasPermission('document.upload')) {
                  <button mat-stroked-button (click)="startEdit(d)">
                    <mat-icon>edit</mat-icon>
                    Edit / Re-OCR
                  </button>
                  <button mat-icon-button color="warn" (click)="confirmDelete(d)" aria-label="Delete document">
                    <mat-icon>delete</mat-icon>
                  </button>
                }
              </div>
            </td>
          </ng-container>
          <tr mat-header-row *matHeaderRowDef="displayedColumns"></tr>
          <tr mat-row *matRowDef="let row; columns: displayedColumns"></tr>
        </table>
        @if (editingDoc(); as editDoc) {
          <div class="di-edit-banner">
            <strong>Edit &amp; Re-extract: {{ editDoc.original_file_name }}</strong>
            <div class="di-upload-bar">
              <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
                <mat-label>OCR Languages</mat-label>
                <mat-select [(ngModel)]="editOcrLanguages">
                  <mat-option value="en">English Only (en)</mat-option>
                  <mat-option value="hi,en">Hindi + English (hi, en)</mat-option>
                  <mat-option value="mr,en">Marathi + English (mr, en)</mat-option>
                  <mat-option value="ta,en">Tamil + English (ta, en)</mat-option>
                  <mat-option value="ar,en">Arabic + English (ar, en)</mat-option>
                </mat-select>
              </mat-form-field>
              <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
                <mat-label>Document Type Hint</mat-label>
                <input matInput [(ngModel)]="editTypeHint" placeholder="e.g. sale_bill" />
              </mat-form-field>
              <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
                <mat-label>File Name</mat-label>
                <input matInput [(ngModel)]="editFileName" />
              </mat-form-field>
              <button
                mat-flat-button
                color="primary"
                [disabled]="reExtracting()"
                (click)="saveAndReExtract()"
              >
                <mat-icon>refresh</mat-icon>
                {{ reExtracting() ? 'Re-extracting...' : 'Save & Re-extract' }}
              </button>
              <button mat-button (click)="editingDoc.set(null)">Cancel</button>
            </div>
          </div>
        }
        <mat-paginator
          [length]="total()"
          [pageSize]="pageSize()"
          [pageIndex]="page() - 1"
          [pageSizeOptions]="[10, 25]"
          (page)="onPage($event)"
        />
      }

      @if (apiPreview(); as ap) {
        <div class="di-edit-banner">
          <div class="di-pane-header">
            <div>
              <strong>{{ ap.mode === 'raw' ? 'Raw Extracted JSON (No Mapping)' : 'Attribute-Mapped JSON' }}: {{ ap.doc.original_file_name }}</strong>
              <div class="di-muted">API Endpoint: <code>GET {{ ap.url }}</code></div>
            </div>
            <div class="di-confirm-actions">
              <button mat-stroked-button (click)="copyText(ap.url, 'API endpoint URL')">
                <mat-icon>link</mat-icon> Copy API URL
              </button>
              <button mat-stroked-button color="primary" (click)="copyText(ap.jsonText, 'JSON payload')">
                <mat-icon>content_copy</mat-icon> Copy JSON
              </button>
              <button mat-button (click)="apiPreview.set(null)">Close</button>
            </div>
          </div>
          <pre class="di-json-pre">{{ ap.jsonText }}</pre>
        </div>
      }
    </div>
  `,
  styles: `
    .di-wizard-card { padding: 20px; margin-bottom: 16px; }
    .di-upload-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
    .di-hint-field { width: 260px; }
    .di-split-wizard {
      display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px;
      border-top: 1px solid var(--di-border); padding-top: 16px;
    }
    .di-pane { border: 1px solid var(--di-border); border-radius: 8px; padding: 12px; background: var(--di-surface-subtle); }
    .di-pane-header { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
    .di-confirm-actions { display: flex; gap: 8px; }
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
    .di-table-card { padding: 16px; }
    .di-table-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
    .di-table-header h3 { margin: 0; }
    .di-search-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .di-search-field { width: 320px; }
    .di-json-pre {
      margin: 10px 0 0; max-height: 360px; overflow: auto; background: #fff;
      border: 1px solid var(--di-border); border-radius: 6px; padding: 12px;
      font-family: monospace; font-size: 0.82rem; white-space: pre-wrap;
    }
    .di-table { width: 100%; }
    .di-row-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .di-edit-banner {
      margin-top: 16px; padding: 14px; border: 1px solid var(--di-border);
      border-radius: 8px; background: var(--di-surface-subtle); display: flex; flex-direction: column; gap: 10px;
    }
    @media (max-width: 1000px) { .di-split-wizard { grid-template-columns: 1fr; } }
  `,
})
export class DocumentsComponent implements OnInit, OnDestroy {
  readonly auth = inject(AuthService);
  private readonly api = inject(DocumentsApiService);
  private readonly sanitizer = inject(DomSanitizer);
  private readonly notifications = inject(NotificationService);
  private readonly router = inject(Router);

  readonly displayedColumns = ['name', 'type', 'size', 'status', 'created', 'actions'];
  readonly selectedFile = signal<File | null>(null);
  readonly preview = signal<DocumentPreviewExtract | null>(null);
  readonly previewSafeUrl = signal<SafeResourceUrl | null>(null);
  private rawObjectUrl: string | null = null;
  documentTypeHint = '';
  ocrLanguages = 'hi,en';

  readonly extracting = signal(false);
  readonly confirming = signal(false);
  readonly loadingList = signal(false);
  readonly documents = signal<DocumentRecord[]>([]);
  readonly total = signal(0);
  readonly page = signal(1);
  readonly pageSize = signal(10);

  readonly editingDoc = signal<DocumentRecord | null>(null);
  readonly reExtracting = signal(false);
  editOcrLanguages = 'en';
  editTypeHint = '';
  editFileName = '';
  searchQuery = '';
  readonly apiPreview = signal<{
    mode: 'raw' | 'mapped';
    doc: DocumentRecord;
    url: string;
    jsonText: string;
  } | null>(null);

  ngOnInit(): void {
    this.loadDocuments();
  }

  runSearch(): void {
    this.page.set(1);
    this.loadDocuments();
  }

  clearSearch(): void {
    this.searchQuery = '';
    this.page.set(1);
    this.loadDocuments();
  }

  viewApiExport(doc: DocumentRecord, mode: 'raw' | 'mapped'): void {
    const req$ =
      mode === 'raw' ? this.api.getRawExport(doc.id) : this.api.getMappedExport(doc.id);
    const url =
      mode === 'raw' ? this.api.rawExportUrl(doc.id) : this.api.mappedExportUrl(doc.id);
    req$.subscribe({
      next: (payload) => {
        this.apiPreview.set({
          mode,
          doc,
          url,
          jsonText: JSON.stringify(payload, null, 2),
        });
      },
      error: (err) => {
        if (mode === 'mapped' && err?.status === 404) {
          this.notifications.error(
            'No attribute mapping saved for this document yet. Click "Map to JSON" to create one.',
          );
        } else {
          this.notifications.error(err?.error?.error?.message || 'Failed to load API JSON.');
        }
      },
    });
  }

  copyText(text: string, label: string): void {
    void navigator.clipboard.writeText(text).then(() => {
      this.notifications.success(`${label} copied to clipboard.`);
    });
  }

  openMapping(documentId: string): void {
    this.router.navigate(['/extraction-schemas'], { queryParams: { documentId } });
  }

  startEdit(doc: DocumentRecord): void {
    this.editingDoc.set(doc);
    this.editOcrLanguages = 'en';
    this.editTypeHint = doc.document_type_hint ?? '';
    this.editFileName = doc.original_file_name;
  }

  saveAndReExtract(): void {
    const doc = this.editingDoc();
    if (!doc) return;
    this.reExtracting.set(true);
    this.api
      .reExtractDocument(doc.id, {
        language_hint: this.editOcrLanguages,
        document_type_hint: this.editTypeHint.trim() || null,
        original_file_name: this.editFileName.trim() || doc.original_file_name,
      })
      .subscribe({
        next: () => {
          this.reExtracting.set(false);
          this.editingDoc.set(null);
          this.notifications.success('Document re-extracted with updated OCR language.');
          this.loadDocuments();
        },
        error: () => {
          this.reExtracting.set(false);
          this.notifications.error('Failed to re-extract document.');
        },
      });
  }

  async confirmDelete(doc: DocumentRecord): Promise<void> {
    const res = await Swal.fire({
      title: 'Delete document?',
      text: `This will permanently delete "${doc.original_file_name}" and its extracted data.`,
      icon: 'warning',
      showCancelButton: true,
      confirmButtonText: 'Delete',
      confirmButtonColor: '#dc2626',
    });
    if (!res.isConfirmed) return;

    this.api.deleteDocument(doc.id).subscribe({
      next: () => {
        if (this.editingDoc()?.id === doc.id) {
          this.editingDoc.set(null);
        }
        this.notifications.success('Document deleted.');
        this.loadDocuments();
      },
      error: () => this.notifications.error('Failed to delete document.'),
    });
  }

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
      didOpen: () => {
        Swal.showLoading();
      },
    });
    this.api.previewExtract(file, this.ocrLanguages).subscribe({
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
        const msg = err?.error?.error?.message || 'Failed to extract document preview.';
        void Swal.fire({
          icon: 'error',
          title: 'Extraction Failed',
          text: msg,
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
      didOpen: () => {
        Swal.showLoading();
      },
    });
    this.api.confirmUpload(file, pv.pages, this.documentTypeHint).subscribe({
      next: (saved) => {
        this.confirming.set(false);
        void Swal.fire({
          icon: 'success',
          title: 'Document Saved',
          text: `'${saved.original_file_name}' has been saved to the database.`,
          timer: 2200,
          showConfirmButton: false,
        });
        this.discardPreview();
        this.loadDocuments();
      },
      error: (err) => {
        this.confirming.set(false);
        const msg = err?.error?.error?.message || 'Failed to confirm and save document.';
        void Swal.fire({
          icon: 'error',
          title: 'Save Failed',
          text: msg,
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

  loadDocuments(): void {
    if (!this.auth.hasPermission('document.read')) return;
    this.loadingList.set(true);
    this.api.listDocuments(this.page(), this.pageSize(), this.searchQuery).subscribe({
      next: (res) => {
        this.documents.set(res.items);
        this.total.set(res.total);
        this.loadingList.set(false);
      },
      error: () => this.loadingList.set(false),
    });
  }

  onPage(event: PageEvent): void {
    this.page.set(event.pageIndex + 1);
    this.pageSize.set(event.pageSize);
    this.loadDocuments();
  }
}
