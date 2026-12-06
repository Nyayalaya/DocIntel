import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Router } from '@angular/router';
import Swal from 'sweetalert2';
import { AuthService } from '../../../core/auth/auth.service';
import { DocumentRecord } from '../../../core/models/api.models';
import { DocumentsApiService } from '../../../core/services/documents-api.service';
import { NotificationService } from '../../../core/services/notification.service';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../../shared/components/loading-state/loading-state.component';
import { StatusBadgeComponent } from '../../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-confirmed-documents-table',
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
    MatTooltipModule,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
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
        <table mat-table [dataSource]="documents()" class="di-table di-attractive-table">
          <ng-container matColumnDef="name">
            <th mat-header-cell *matHeaderCellDef>Document</th>
            <td mat-cell *matCellDef="let d">
              <div class="di-doc-cell">
                <mat-icon class="di-doc-icon">
                  {{ d.content_type === 'application/pdf' ? 'picture_as_pdf' : 'image' }}
                </mat-icon>
                <span class="di-doc-name">{{ d.original_file_name }}</span>
              </div>
            </td>
          </ng-container>
          <ng-container matColumnDef="type">
            <th mat-header-cell *matHeaderCellDef>Type</th>
            <td mat-cell *matCellDef="let d">
              <span class="di-type-pill">{{ d.content_type === 'application/pdf' ? 'PDF' : 'Image' }}</span>
            </td>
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
            <td mat-cell *matCellDef="let d" class="di-muted">{{ d.created_at | date: 'short' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="di-actions-col">Actions</th>
            <td mat-cell *matCellDef="let d" class="di-actions-col">
              <div class="di-icon-actions">
                <button
                  mat-icon-button
                  color="primary"
                  matTooltip="View Saved Enterprise IDP JSON"
                  aria-label="View Saved Enterprise IDP JSON"
                  (click)="viewApiExport(d, 'idp')"
                >
                  <mat-icon>auto_awesome</mat-icon>
                </button>
                <button
                  mat-icon-button
                  matTooltip="View Raw Extracted JSON"
                  aria-label="View Raw Extracted JSON"
                  (click)="viewApiExport(d, 'raw')"
                >
                  <mat-icon>code</mat-icon>
                </button>
                <button
                  mat-icon-button
                  color="accent"
                  matTooltip="View Mapped Schema JSON"
                  aria-label="View Mapped Schema JSON"
                  (click)="viewApiExport(d, 'mapped')"
                >
                  <mat-icon>data_object</mat-icon>
                </button>
                <button
                  mat-icon-button
                  matTooltip="Map to Custom Schema"
                  aria-label="Map to Custom Schema"
                  (click)="openMapping(d.id)"
                >
                  <mat-icon>schema</mat-icon>
                </button>
                @if (auth.hasPermission('document.upload')) {
                  <button
                    mat-icon-button
                    matTooltip="Edit / Re-OCR"
                    aria-label="Edit or Re-OCR"
                    (click)="startEdit(d)"
                  >
                    <mat-icon>edit</mat-icon>
                  </button>
                  <button
                    mat-icon-button
                    color="warn"
                    matTooltip="Delete Document"
                    aria-label="Delete document"
                    (click)="confirmDelete(d)"
                  >
                    <mat-icon>delete</mat-icon>
                  </button>
                }
              </div>
            </td>
          </ng-container>
          <tr mat-header-row *matHeaderRowDef="displayedColumns"></tr>
          <tr mat-row *matRowDef="let row; columns: displayedColumns" class="di-table-row"></tr>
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
                  <mat-option value="ar,en">Arabic + English (ar, en)</mat-option>
                  <mat-option value="zh,en">CJK / Chinese + English (zh, en)</mat-option>
                  <mat-option value="ru,en">Cyrillic / Russian + English (ru, en)</mat-option>
                </mat-select>
              </mat-form-field>
              <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-hint-field">
                <mat-label>Document Type Hint</mat-label>
                <input matInput [(ngModel)]="editTypeHint" placeholder="e.g. invoice, petition" />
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
              <strong>
                {{
                  ap.mode === 'idp'
                    ? 'Saved Enterprise IDP JSON'
                    : ap.mode === 'raw'
                      ? 'Raw Extracted JSON (No Mapping)'
                      : 'Attribute-Mapped JSON'
                }}: {{ ap.doc.original_file_name }}
              </strong>
              <div class="di-muted">API Endpoint: <code>GET {{ ap.url }}</code></div>
            </div>
            <div class="di-confirm-actions">
              <button mat-stroked-button (click)="copyText(ap.url, 'API endpoint URL')">
                <mat-icon>link</mat-icon> Copy API URL
              </button>
              <button mat-stroked-button color="primary" (click)="copyText(ap.jsonText, 'JSON payload')">
                <mat-icon>content_copy</mat-icon> Copy JSON
              </button>
              <button mat-stroked-button (click)="downloadJson(ap.doc.original_file_name, ap.jsonText)">
                <mat-icon>download</mat-icon> Download JSON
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
    .di-table-card { padding: 16px; }
    .di-table-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
    .di-table-header h3 { margin: 0; }
    .di-search-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .di-search-field { width: 320px; }
    .di-table { width: 100%; }
    .di-attractive-table th { font-weight: 600; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; color: #475569; background: #f8fafc; }
    .di-table-row { transition: background-color 0.15s ease; }
    .di-table-row:hover { background-color: #f1f5f9; }
    .di-doc-cell { display: flex; align-items: center; gap: 8px; }
    .di-doc-icon { font-size: 18px; width: 18px; height: 18px; color: #6366f1; }
    .di-doc-name { font-weight: 500; }
    .di-type-pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.75rem; font-weight: 600; background: #eef2ff; color: #4338ca; }
    .di-actions-col { text-align: right; white-space: nowrap; }
    .di-icon-actions { display: inline-flex; align-items: center; gap: 2px; }
    .di-edit-banner {
      margin-top: 16px; padding: 14px; border: 1px solid var(--di-border);
      border-radius: 8px; background: var(--di-surface-subtle); display: flex; flex-direction: column; gap: 10px;
    }
    .di-upload-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
    .di-hint-field { width: 220px; }
    .di-pane-header { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
    .di-confirm-actions { display: flex; gap: 8px; }
    .di-json-pre {
      margin: 10px 0 0; max-height: 360px; overflow: auto; background: #fff;
      border: 1px solid var(--di-border); border-radius: 6px; padding: 12px;
      font-family: monospace; font-size: 0.82rem; white-space: pre-wrap;
    }
  `,
})
export class ConfirmedDocumentsTableComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(DocumentsApiService);
  private readonly notifications = inject(NotificationService);
  private readonly router = inject(Router);

  readonly displayedColumns = ['name', 'type', 'size', 'status', 'created', 'actions'];
  readonly loadingList = signal(false);
  readonly documents = signal<DocumentRecord[]>([]);
  readonly total = signal(0);
  readonly page = signal(1);
  readonly pageSize = signal(10);
  readonly editingDoc = signal<DocumentRecord | null>(null);
  readonly reExtracting = signal(false);
  readonly apiPreview = signal<{
    mode: 'idp' | 'raw' | 'mapped';
    doc: DocumentRecord;
    url: string;
    jsonText: string;
  } | null>(null);

  editOcrLanguages = 'en';
  editTypeHint = '';
  editFileName = '';
  searchQuery = '';

  ngOnInit(): void {
    this.loadDocuments();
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
      error: () => {
        this.loadingList.set(false);
        this.notifications.error('Failed to load documents.');
      },
    });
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

  onPage(event: PageEvent): void {
    this.page.set(event.pageIndex + 1);
    this.pageSize.set(event.pageSize);
    this.loadDocuments();
  }

  viewApiExport(doc: DocumentRecord, mode: 'idp' | 'raw' | 'mapped'): void {
    const req$ =
      mode === 'idp'
        ? this.api.getIdpJson(doc.id)
        : mode === 'raw'
          ? this.api.getRawExport(doc.id)
          : this.api.getMappedExport(doc.id);
    const url =
      mode === 'idp'
        ? this.api.idpJsonUrl(doc.id)
        : mode === 'raw'
          ? this.api.rawExportUrl(doc.id)
          : this.api.mappedExportUrl(doc.id);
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
        if (mode === 'idp' && err?.status === 404) {
          void Swal.fire({
            title: 'No Saved IDP JSON Yet',
            text: 'Run AI IDP extraction (Gemini / Ollama) now and save it to the database?',
            icon: 'question',
            showCancelButton: true,
            confirmButtonText: 'Extract & Save Now',
          }).then((res) => {
            if (res.isConfirmed) {
              this.api.generateIdpJson(doc.id).subscribe({
                next: (payload) => {
                  this.apiPreview.set({
                    mode: 'idp',
                    doc,
                    url,
                    jsonText: JSON.stringify(payload, null, 2),
                  });
                  this.notifications.success('Enterprise IDP JSON extracted and saved.');
                },
                error: (gErr) =>
                  this.notifications.error(gErr?.error?.error?.message || 'Failed to extract IDP JSON.'),
              });
            }
          });
        } else if (mode === 'mapped' && err?.status === 404) {
          this.notifications.error(
            'No attribute mapping saved for this document yet. Click "Map to Schema" to create one.',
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

  downloadJson(fileName: string, jsonText: string): void {
    const blob = new Blob([jsonText], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${fileName.replace(/\.[^.]+$/, '')}-idp.json`;
    a.click();
    URL.revokeObjectURL(url);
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
}
