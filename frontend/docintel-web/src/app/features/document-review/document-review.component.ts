import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { DocumentDetail, DocumentRecord, ExtractionResultItem } from '../../core/models/api.models';
import { DocumentsApiService } from '../../core/services/documents-api.service';
import { ExtractionApiService } from '../../core/services/extraction-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

interface ReviewField {
  path: string;
  value: string;
}

@Component({
  selector: 'di-document-review',
  standalone: true,
  imports: [
    RouterLink,
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    LoadingStateComponent,
    EmptyStateComponent,
  ],
  template: `
    <di-page-header
      title="Document Review"
      subtitle="Compare original document evidence against extracted structured fields"
    >
      <button
        mat-stroked-button
        color="warn"
        [disabled]="!extraction() || saving()"
        (click)="submitReview('rejected')"
      >
        Reject
      </button>
      <button
        mat-flat-button
        color="primary"
        [disabled]="!extraction() || saving()"
        (click)="submitReview('approved')"
      >
        Approve
      </button>
    </di-page-header>

    @if (loadingList()) {
      <di-loading-state message="Loading documents..." />
    } @else if (documents().length === 0) {
      <di-empty-state
        icon="rate_review"
        title="No documents available for review"
        description="Upload a document in the Documents module first, then review its extracted data here."
      />
    } @else {
      <div class="di-card di-selector-bar">
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-doc-select">
          <mat-label>Select Document</mat-label>
          <mat-select [value]="selectedDocumentId()" (selectionChange)="selectDocument($event.value)">
            @for (doc of documents(); track doc.id) {
              <mat-option [value]="doc.id">
                {{ doc.original_file_name }} ({{ doc.status }})
              </mat-option>
            }
          </mat-select>
        </mat-form-field>
        @if (selectedDoc(); as doc) {
          <di-status-badge [status]="doc.status" />
          @if (extraction(); as ext) {
            <span class="di-muted">
              Review: <strong>{{ ext.review_status }}</strong> · Version {{ ext.version }}
            </span>
          }
        }
      </div>

      @if (loadingDoc()) {
        <di-loading-state message="Loading document preview and extracted fields..." />
      } @else {
        <div class="di-review-split">
          <div class="di-card di-preview-pane">
            <h3>Original Document Preview</h3>
            @if (previewSafeUrl(); as url) {
              @if (selectedDoc()?.content_type === 'application/pdf') {
                <iframe [src]="url" class="di-pdf-frame" title="Original PDF Preview"></iframe>
              } @else {
                <img [src]="url" class="di-img-preview" alt="Original Document Preview" />
              }
            } @else {
              <div class="di-empty-preview">Original file preview could not be loaded.</div>
            }
          </div>

          <div class="di-card">
            <div class="di-pane-head">
              <h3>Extracted Fields</h3>
              @if (extraction(); as ext) {
                <di-status-badge [status]="ext.validation_status" />
              }
            </div>

            @if (extraction()) {
              @if (extractedFields().length === 0) {
                <p class="di-muted">Structured extraction JSON is empty.</p>
              } @else {
                @for (field of extractedFields(); track field.path) {
                  <div class="di-field-row">
                    <div class="di-field-head">
                      <strong>{{ field.path }}</strong>
                    </div>
                    <pre class="di-field-val">{{ field.value }}</pre>
                  </div>
                }
              }
            } @else if (detail(); as docDetail) {
              <p class="di-muted">
                No schema-mapped extraction saved yet for this document.
                <a routerLink="/extraction-schemas">Map it in Extraction Schemas</a>.
              </p>
              @for (page of docDetail.pages; track page.page_number) {
                <div class="di-field-row">
                  <div class="di-field-head">
                    <strong>Page {{ page.page_number }} ({{ page.selected_engine }})</strong>
                  </div>
                  <pre class="di-field-val">{{ page.extraction_result.text || '(No text extracted)' }}</pre>
                </div>
              }
            }
          </div>
        </div>
      }
    }
  `,
  styles: `
    .di-selector-bar {
      padding: 12px 16px;
      margin-bottom: 16px;
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
    }
    .di-doc-select { min-width: 300px; flex: 1; }
    .di-review-split { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .di-pane-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .di-pdf-frame { width: 100%; height: 520px; border: 1px solid var(--di-border); border-radius: 8px; }
    .di-img-preview { max-width: 100%; max-height: 520px; object-fit: contain; border: 1px solid var(--di-border); border-radius: 8px; }
    .di-empty-preview {
      height: 360px; border: 1px dashed var(--di-border); border-radius: 8px;
      display: grid; place-items: center; color: var(--di-text-muted); padding: 24px; text-align: center;
    }
    .di-field-row { padding: 10px 0; border-bottom: 1px solid var(--di-border); }
    .di-field-head { display: flex; justify-content: space-between; align-items: center; }
    .di-field-val { margin: 6px 0 0; font-size: 0.88rem; white-space: pre-wrap; font-family: inherit; }
    a { color: var(--di-primary); text-decoration: none; }
    a:hover { text-decoration: underline; }
    @media (max-width: 960px) { .di-review-split { grid-template-columns: 1fr; } }
  `,
})
export class DocumentReviewComponent implements OnInit, OnDestroy {
  private readonly route = inject(ActivatedRoute);
  private readonly documentsApi = inject(DocumentsApiService);
  private readonly extractionApi = inject(ExtractionApiService);
  private readonly notifications = inject(NotificationService);
  private readonly sanitizer = inject(DomSanitizer);

  readonly loadingList = signal(true);
  readonly loadingDoc = signal(false);
  readonly saving = signal(false);

  readonly documents = signal<DocumentRecord[]>([]);
  readonly selectedDocumentId = signal('');
  readonly detail = signal<DocumentDetail | null>(null);
  readonly extraction = signal<ExtractionResultItem | null>(null);
  readonly previewSafeUrl = signal<SafeResourceUrl | null>(null);

  private objectUrl: string | null = null;

  readonly selectedDoc = computed(() =>
    this.documents().find((d) => d.id === this.selectedDocumentId()) ?? null,
  );

  readonly extractedFields = computed<ReviewField[]>(() => {
    const json = this.extraction()?.result_json;
    if (!json) return [];
    return Object.entries(json).map(([path, val]) => ({
      path,
      value: typeof val === 'object' && val !== null ? JSON.stringify(val, null, 2) : String(val ?? ''),
    }));
  });

  ngOnInit(): void {
    const requestedId = this.route.snapshot.queryParamMap.get('documentId') ?? '';
    this.documentsApi.listDocuments(1, 50).subscribe({
      next: (res) => {
        this.documents.set(res.items);
        this.loadingList.set(false);
        if (res.items.length > 0) {
          const initial = res.items.some((d) => d.id === requestedId) ? requestedId : res.items[0].id;
          this.selectDocument(initial);
        }
      },
      error: (err) => {
        this.loadingList.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to load documents.');
      },
    });
  }

  ngOnDestroy(): void {
    this.revokeObjectUrl();
  }

  selectDocument(documentId: string): void {
    if (!documentId) return;
    this.selectedDocumentId.set(documentId);
    this.loadingDoc.set(true);
    this.detail.set(null);
    this.extraction.set(null);
    this.revokeObjectUrl();
    this.previewSafeUrl.set(null);

    this.documentsApi.getDocumentContent(documentId).subscribe({
      next: (blob) => {
        this.objectUrl = URL.createObjectURL(blob);
        this.previewSafeUrl.set(this.sanitizer.bypassSecurityTrustResourceUrl(this.objectUrl));
      },
      error: () => {
        this.previewSafeUrl.set(null);
      },
    });

    this.extractionApi.getDocumentDetail(documentId).subscribe({
      next: (docDetail) => {
        this.detail.set(docDetail);
        this.extractionApi.getExtraction(documentId).subscribe({
          next: (ext) => {
            this.extraction.set(ext);
            this.loadingDoc.set(false);
          },
          error: () => {
            this.extraction.set(null);
            this.loadingDoc.set(false);
          },
        });
      },
      error: (err) => {
        this.loadingDoc.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to load document details.');
      },
    });
  }

  submitReview(reviewStatus: 'approved' | 'rejected'): void {
    const ext = this.extraction();
    const docId = this.selectedDocumentId();
    if (!ext || !docId) return;

    this.saving.set(true);
    this.extractionApi
      .saveExtraction(docId, ext.extraction_schema_id, ext.result_json, reviewStatus)
      .subscribe({
        next: (updated) => {
          this.extraction.set(updated);
          this.saving.set(false);
          this.notifications.success(`Document extraction ${reviewStatus}.`);
        },
        error: (err) => {
          this.saving.set(false);
          this.notifications.error(err?.error?.error?.message || 'Failed to save review status.');
        },
      });
  }

  private revokeObjectUrl(): void {
    if (this.objectUrl) {
      URL.revokeObjectURL(this.objectUrl);
      this.objectUrl = null;
    }
  }
}
