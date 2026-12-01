import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { AuthService } from '../../core/auth/auth.service';
import {
  DocumentDetail,
  DocumentRecord,
  DocumentTypeItem,
  ExtractionSchemaItem,
  FieldDataType,
  SchemaDefinition,
  SchemaHeaderFieldRule,
  SchemaLineItemColumnRule,
} from '../../core/models/api.models';
import { DocumentsApiService } from '../../core/services/documents-api.service';
import { ExtractionApiService } from '../../core/services/extraction-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-extraction-mapping',
  standalone: true,
  imports: [
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatSelectModule,
    PageHeaderComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      title="Extraction Schemas & JSON Mapping"
      subtitle="Map uploaded document text & tables into custom JSON attributes for external apps (.NET Core, ERP, webhooks)"
    >
      @if (selectedDocumentId()) {
        <button mat-stroked-button (click)="copyExportUrl()">
          <mat-icon>link</mat-icon>
          Copy .NET Export URL
        </button>
      }
      <button
        mat-flat-button
        color="primary"
        [disabled]="!selectedDocumentId() || !selectedSchemaId() || mapping()"
        (click)="runMapping(true)"
      >
        <mat-icon>play_arrow</mat-icon>
        {{ mapping() ? 'Mapping...' : 'Map & Save to DB' }}
      </button>
    </di-page-header>

    <div class="di-card di-selector-bar">
      <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-field-md">
        <mat-label>1. Uploaded Document</mat-label>
        <mat-select [ngModel]="selectedDocumentId()" (ngModelChange)="onDocumentChange($event)">
          @for (doc of documents(); track doc.id) {
            <mat-option [value]="doc.id">
              {{ doc.original_file_name }} ({{ doc.status }})
            </mat-option>
          }
        </mat-select>
      </mat-form-field>

      <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-field-sm">
        <mat-label>2. Document Type</mat-label>
        <mat-select [ngModel]="selectedTypeId()" (ngModelChange)="onTypeChange($event)">
          @for (dt of documentTypes(); track dt.id) {
            <mat-option [value]="dt.id">{{ dt.name }} ({{ dt.code }})</mat-option>
          }
        </mat-select>
      </mat-form-field>

      <button mat-stroked-button (click)="toggleNewTypeForm()">
        <mat-icon>add</mat-icon>
        New Type
      </button>

      <mat-form-field appearance="outline" subscriptSizing="dynamic" class="di-field-sm">
        <mat-label>3. Mapping Schema</mat-label>
        <mat-select [ngModel]="selectedSchemaId()" (ngModelChange)="onSchemaChange($event)">
          @for (sc of schemas(); track sc.id) {
            <mat-option [value]="sc.id">{{ sc.schema_code }} v{{ sc.version }}</mat-option>
          }
        </mat-select>
      </mat-form-field>

      <button mat-stroked-button [disabled]="!selectedTypeId()" (click)="toggleNewSchemaForm()">
        <mat-icon>add</mat-icon>
        New Schema
      </button>
    </div>

    @if (showNewTypeForm()) {
      <div class="di-card di-inline-form">
        <strong>Create Document Type</strong>
        <div class="di-form-row">
          <mat-form-field appearance="outline" subscriptSizing="dynamic">
            <mat-label>Code (e.g. sale_bill)</mat-label>
            <input matInput [(ngModel)]="newTypeCode" />
          </mat-form-field>
          <mat-form-field appearance="outline" subscriptSizing="dynamic">
            <mat-label>Name (e.g. Sale Bill)</mat-label>
            <input matInput [(ngModel)]="newTypeName" />
          </mat-form-field>
          <button mat-flat-button color="primary" (click)="createType()">Save Type</button>
          <button mat-button (click)="showNewTypeForm.set(false)">Cancel</button>
        </div>
      </div>
    }

    @if (showNewSchemaForm()) {
      <div class="di-card di-inline-form">
        <strong>Create Mapping Schema</strong>
        <div class="di-form-row">
          <mat-form-field appearance="outline" subscriptSizing="dynamic">
            <mat-label>Schema Code (e.g. stock_bill_v1)</mat-label>
            <input matInput [(ngModel)]="newSchemaCode" />
          </mat-form-field>
          <mat-form-field appearance="outline" subscriptSizing="dynamic">
            <mat-label>Version</mat-label>
            <input matInput [(ngModel)]="newSchemaVersion" />
          </mat-form-field>
          <button mat-flat-button color="primary" (click)="createSchema()">Create Schema</button>
          <button mat-button (click)="showNewSchemaForm.set(false)">Cancel</button>
        </div>
      </div>
    }

    <div class="di-split-grid">
      <!-- Left: Extracted Document Text & Tables -->
      <div class="di-card di-pane">
        <div class="di-pane-head">
          <h3>Extracted Source Text & Tables</h3>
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
                <pre class="di-source-pre">{{ page.extraction_result?.text || '(no text)' }}</pre>
                @if (page.extraction_result?.tables?.length) {
                  <div class="di-muted">Tables detected: {{ page.extraction_result.tables?.length }}</div>
                }
              </div>
            }
          </div>
        } @else {
          <p class="di-muted">Select an uploaded document above to inspect its extracted text.</p>
        }
      </div>

      <!-- Right: Custom JSON Attribute Rules & Beautified JSON Output -->
      <div class="di-card di-pane">
        <div class="di-pane-head">
          <h3>Custom JSON Attribute Mapping</h3>
          <div class="di-actions">
            <button
              mat-stroked-button
              [disabled]="!selectedSchemaId() || savingSchema()"
              (click)="saveSchemaDefinition()"
            >
              <mat-icon>save</mat-icon>
              {{ savingSchema() ? 'Saving...' : 'Save Schema' }}
            </button>
          </div>
        </div>

        <div class="di-rule-section">
          <div class="di-rule-head">
            <strong>Header / Top-Level Attributes</strong>
            <button mat-button color="primary" (click)="addHeaderRule()">
              <mat-icon>add</mat-icon> Add Attribute
            </button>
          </div>
          @for (rule of headerRules(); track $index) {
            <div class="di-rule-row">
              <input
                class="di-input"
                [(ngModel)]="rule.attributeName"
                placeholder="JSON attribute (e.g. invoiceNumber)"
              />
              <select class="di-input di-select" [(ngModel)]="rule.dataType">
                <option value="string">string</option>
                <option value="number">number</option>
                <option value="integer">integer</option>
                <option value="boolean">boolean</option>
              </select>
              <input
                class="di-input"
                [(ngModel)]="rule.sourceLabel"
                placeholder="Source label (e.g. Invoice No.)"
              />
              <input
                class="di-input"
                [(ngModel)]="rule.regex"
                placeholder="Optional regex"
              />
              <button mat-icon-button color="warn" (click)="removeHeaderRule($index)" aria-label="Remove">
                <mat-icon>delete</mat-icon>
              </button>
            </div>
          }
        </div>

        <div class="di-rule-section">
          <div class="di-rule-head">
            <strong>Line-Item Table Columns (Array: {{ arrayAttributeName }})</strong>
            <button mat-button color="primary" (click)="addLineItemColumn()">
              <mat-icon>add</mat-icon> Add Column
            </button>
          </div>
          <div class="di-array-cfg">
            <input
              class="di-input"
              [(ngModel)]="arrayAttributeName"
              placeholder="Array attribute (e.g. items)"
            />
            <input
              class="di-input"
              [(ngModel)]="rowRegex"
              placeholder="Optional line-item regex (for OCR text)"
            />
          </div>
          @for (col of lineItemColumns(); track $index) {
            <div class="di-rule-row">
              <input
                class="di-input"
                [(ngModel)]="col.attributeName"
                placeholder="JSON key (e.g. itemName)"
              />
              <select class="di-input di-select" [(ngModel)]="col.dataType">
                <option value="string">string</option>
                <option value="number">number</option>
                <option value="integer">integer</option>
                <option value="boolean">boolean</option>
              </select>
              <input
                class="di-input"
                [(ngModel)]="col.sourceHeader"
                placeholder="Table header (e.g. Item Description)"
              />
              <button mat-icon-button color="warn" (click)="removeLineItemColumn($index)" aria-label="Remove">
                <mat-icon>delete</mat-icon>
              </button>
            </div>
          }
        </div>

        <div class="di-json-section">
          <div class="di-rule-head">
            <strong>Beautified JSON Output (Ready for .NET Core)</strong>
            <div class="di-actions">
              <button mat-button (click)="copyJson()" [disabled]="!jsonOutputText">
                <mat-icon>content_copy</mat-icon> Copy JSON
              </button>
              <button
                mat-flat-button
                color="accent"
                [disabled]="!selectedDocumentId() || !selectedSchemaId() || !jsonOutputText || savingJson()"
                (click)="saveEditedJson()"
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
              <code>GET /api/v1/documents/{{ selectedDocumentId() }}/export</code>
            </div>
          }
        </div>
      </div>
    </div>
  `,
  styles: `
    .di-selector-bar {
      padding: 16px; margin-bottom: 16px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center;
    }
    .di-field-md { min-width: 260px; flex: 1; }
    .di-field-sm { min-width: 200px; }
    .di-inline-form { padding: 16px; margin-bottom: 16px; }
    .di-form-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-top: 10px; }
    .di-split-grid { display: grid; grid-template-columns: 1fr 1.25fr; gap: 16px; }
    .di-pane { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
    .di-pane-head { display: flex; justify-content: space-between; align-items: center; }
    .di-scroll-pane { max-height: 620px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
    .di-source-block { background: var(--di-surface-subtle); border: 1px solid var(--di-border); border-radius: 6px; padding: 10px; }
    .di-source-pre { white-space: pre-wrap; font-family: monospace; font-size: 0.82rem; margin: 6px 0 0; }
    .di-rule-section { border: 1px solid var(--di-border); border-radius: 8px; padding: 10px; }
    .di-rule-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; flex-wrap: wrap; gap: 8px; }
    .di-rule-row, .di-array-cfg { display: flex; gap: 8px; align-items: center; margin-bottom: 6px; flex-wrap: wrap; }
    .di-input {
      flex: 1; min-width: 120px; padding: 6px 8px; border: 1px solid var(--di-border);
      border-radius: 6px; font-size: 0.85rem; background: #fff;
    }
    .di-select { max-width: 100px; flex: 0 0 auto; }
    .di-json-section { display: flex; flex-direction: column; gap: 6px; }
    .di-json-editor {
      width: 100%; box-sizing: border-box; font-family: monospace; font-size: 0.85rem;
      padding: 10px; border: 1px solid var(--di-border); border-radius: 6px; background: #0f172a; color: #e2e8f0;
    }
    .di-actions { display: flex; gap: 8px; align-items: center; }
    .di-saved-meta { font-size: 0.8rem; }
    @media (max-width: 1024px) { .di-split-grid { grid-template-columns: 1fr; } }
  `,
})
export class ExtractionMappingComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly docsApi = inject(DocumentsApiService);
  private readonly extractionApi = inject(ExtractionApiService);
  private readonly notifications = inject(NotificationService);

  readonly documents = signal<DocumentRecord[]>([]);
  readonly documentTypes = signal<DocumentTypeItem[]>([]);
  readonly schemas = signal<ExtractionSchemaItem[]>([]);
  readonly documentDetail = signal<DocumentDetail | null>(null);

  readonly selectedDocumentId = signal<string>('');
  readonly selectedTypeId = signal<string>('');
  readonly selectedSchemaId = signal<string>('');

  readonly showNewTypeForm = signal(false);
  readonly showNewSchemaForm = signal(false);
  newTypeCode = '';
  newTypeName = '';
  newSchemaCode = '';
  newSchemaVersion = '1.0.0';

  readonly headerRules = signal<SchemaHeaderFieldRule[]>([
    { attributeName: 'invoiceNumber', dataType: 'string', sourceLabel: 'Invoice No.' },
    { attributeName: 'invoiceDate', dataType: 'string', sourceLabel: 'Date' },
    { attributeName: 'supplier.dlNumber', dataType: 'string', sourceLabel: 'DL No.' },
    { attributeName: 'supplier.fssaiNumber', dataType: 'string', sourceLabel: 'FSSAI No.' },
    { attributeName: 'customer.patientName', dataType: 'string', sourceLabel: 'Patient Name' },
    { attributeName: 'customer.prescribedBy', dataType: 'string', sourceLabel: 'Prescribed by Dr.' },
    { attributeName: 'totals.subTotal', dataType: 'number', sourceLabel: 'Sub Total' },
    { attributeName: 'totals.roundOff', dataType: 'number', sourceLabel: 'Round Off' },
    { attributeName: 'totals.grandTotal', dataType: 'number', sourceLabel: 'GRAND TOTAL' },
  ]);
  arrayAttributeName = 'items';
  rowRegex = '';
  readonly lineItemColumns = signal<SchemaLineItemColumnRule[]>([
    { attributeName: 'lineNo', sourceHeader: 'S.No', dataType: 'integer' },
    { attributeName: 'itemName', sourceHeader: 'Item Description', dataType: 'string' },
    { attributeName: 'packing', sourceHeader: 'Packing', dataType: 'string' },
    { attributeName: 'batchNumber', sourceHeader: 'Batch No.', dataType: 'string' },
    { attributeName: 'expiryDate', sourceHeader: 'EXP.', dataType: 'string' },
    { attributeName: 'quantity', sourceHeader: 'Qty', dataType: 'integer' },
    { attributeName: 'rate', sourceHeader: 'RATE', dataType: 'number' },
    { attributeName: 'mrp', sourceHeader: 'MRP', dataType: 'number' },
    { attributeName: 'discountPercent', sourceHeader: 'DIS%', dataType: 'number' },
    { attributeName: 'amount', sourceHeader: 'Amount', dataType: 'number' },
  ]);

  jsonOutputText = '';
  readonly savedVersion = signal<number | null>(null);
  readonly mapping = signal(false);
  readonly savingSchema = signal(false);
  readonly savingJson = signal(false);

  ngOnInit(): void {
    const queryDocId = this.route.snapshot.queryParamMap.get('documentId');
    this.docsApi.listDocuments(1, 50).subscribe({
      next: (res) => {
        this.documents.set(res.items);
        if (queryDocId) {
          this.onDocumentChange(queryDocId);
        } else if (res.items.length > 0) {
          this.onDocumentChange(res.items[0].id);
        }
      },
      error: () => this.notifications.error('Failed to load documents.'),
    });

    this.loadDocumentTypes();
  }

  loadDocumentTypes(): void {
    this.extractionApi.listDocumentTypes().subscribe({
      next: (types) => {
        this.documentTypes.set(types);
        if (types.length > 0 && !this.selectedTypeId()) {
          this.onTypeChange(types[0].id);
        }
      },
      error: () => this.notifications.error('Failed to load document types.'),
    });
  }

  onDocumentChange(docId: string): void {
    this.selectedDocumentId.set(docId);
    this.savedVersion.set(null);
    this.jsonOutputText = '';
    if (!docId) return;

    this.extractionApi.getDocumentDetail(docId).subscribe({
      next: (detail) => this.documentDetail.set(detail),
      error: () => this.notifications.error('Failed to load document details.'),
    });

    this.extractionApi.getExtraction(docId).subscribe({
      next: (existing) => {
        this.jsonOutputText = JSON.stringify(existing.result_json, null, 2);
        this.savedVersion.set(existing.version);
      },
      error: () => {
        // No saved extraction yet — normal for newly uploaded documents
      },
    });
  }

  onTypeChange(typeId: string): void {
    this.selectedTypeId.set(typeId);
    this.selectedSchemaId.set('');
    this.schemas.set([]);
    if (!typeId) return;

    this.extractionApi.listSchemas(typeId).subscribe({
      next: (list) => {
        this.schemas.set(list);
        if (list.length > 0) {
          this.onSchemaChange(list[0].id);
        }
      },
      error: () => this.notifications.error('Failed to load schemas.'),
    });
  }

  onSchemaChange(schemaId: string): void {
    this.selectedSchemaId.set(schemaId);
    const found = this.schemas().find((s) => s.id === schemaId);
    if (!found) return;
    const def = found.schema_definition;
    this.headerRules.set((def.headerFields ?? []).map((f) => ({ ...f })));
    if (def.lineItems) {
      this.arrayAttributeName = def.lineItems.arrayAttributeName || 'items';
      this.rowRegex = def.lineItems.rowRegex || '';
      this.lineItemColumns.set((def.lineItems.columns ?? []).map((c) => ({ ...c })));
    }
  }

  toggleNewTypeForm(): void {
    this.showNewTypeForm.update((v) => !v);
  }

  toggleNewSchemaForm(): void {
    this.showNewSchemaForm.update((v) => !v);
  }

  createType(): void {
    if (!this.newTypeCode.trim() || !this.newTypeName.trim()) {
      this.notifications.error('Code and Name are required.');
      return;
    }
    this.extractionApi
      .createDocumentType({ code: this.newTypeCode.trim(), name: this.newTypeName.trim() })
      .subscribe({
        next: (created) => {
          this.notifications.success(`Created document type "${created.name}".`);
          this.showNewTypeForm.set(false);
          this.newTypeCode = '';
          this.newTypeName = '';
          this.documentTypes.update((list) => [...list, created]);
          this.onTypeChange(created.id);
        },
        error: () => this.notifications.error('Could not create document type.'),
      });
  }

  createSchema(): void {
    if (!this.selectedTypeId() || !this.newSchemaCode.trim()) {
      this.notifications.error('Select a document type and enter a schema code.');
      return;
    }
    this.extractionApi
      .createSchema(this.selectedTypeId(), {
        schema_code: this.newSchemaCode.trim(),
        version: this.newSchemaVersion.trim() || '1.0.0',
        schema_definition: this.buildSchemaDefinition(),
      })
      .subscribe({
        next: (created) => {
          this.notifications.success(`Created schema "${created.schema_code}".`);
          this.showNewSchemaForm.set(false);
          this.newSchemaCode = '';
          this.schemas.update((list) => [created, ...list]);
          this.onSchemaChange(created.id);
        },
        error: () => this.notifications.error('Could not create schema.'),
      });
  }

  saveSchemaDefinition(): void {
    if (!this.selectedSchemaId()) return;
    const def = this.buildSchemaDefinition();
    this.headerRules.set((def.headerFields ?? []).map((f) => ({ ...f })));
    this.lineItemColumns.set((def.lineItems?.columns ?? []).map((c) => ({ ...c })));
    this.savingSchema.set(true);
    this.extractionApi
      .updateSchema(this.selectedSchemaId(), {
        schema_definition: def,
      })
      .subscribe({
        next: (updated) => {
          this.savingSchema.set(false);
          this.schemas.update((list) => list.map((s) => (s.id === updated.id ? updated : s)));
          this.notifications.success('Schema attribute mapping saved.');
        },
        error: () => {
          this.savingSchema.set(false);
          this.notifications.error('Failed to save schema.');
        },
      });
  }

  runMapping(save: boolean): void {
    if (!this.selectedDocumentId() || !this.selectedSchemaId()) return;
    const def = this.buildSchemaDefinition();
    this.mapping.set(true);
    this.extractionApi
      .updateSchema(this.selectedSchemaId(), { schema_definition: def })
      .subscribe({
        next: (updated) => {
          this.schemas.update((list) => list.map((s) => (s.id === updated.id ? updated : s)));
          this.extractionApi
            .mapDocument(this.selectedDocumentId(), this.selectedSchemaId(), save)
            .subscribe({
              next: (res) => {
                this.mapping.set(false);
                this.jsonOutputText = JSON.stringify(res.result_json, null, 2);
                if (res.version) {
                  this.savedVersion.set(res.version);
                }
                this.notifications.success('Document mapped and saved to database.');
              },
              error: () => {
                this.mapping.set(false);
                this.notifications.error('Mapping failed.');
              },
            });
        },
        error: () => {
          this.mapping.set(false);
          this.notifications.error('Failed to sync schema before mapping.');
        },
      });
  }

  saveEditedJson(): void {
    if (!this.selectedDocumentId() || !this.selectedSchemaId()) return;
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(this.jsonOutputText);
    } catch {
      this.notifications.error('JSON is invalid. Please fix syntax before saving.');
      return;
    }
    this.savingJson.set(true);
    this.extractionApi
      .saveExtraction(this.selectedDocumentId(), this.selectedSchemaId(), parsed, 'approved')
      .subscribe({
        next: (saved) => {
          this.savingJson.set(false);
          this.savedVersion.set(saved.version);
          this.jsonOutputText = JSON.stringify(saved.result_json, null, 2);
          this.notifications.success(`Saved reviewed JSON (v${saved.version}) to database.`);
        },
        error: () => {
          this.savingJson.set(false);
          this.notifications.error('Failed to save reviewed JSON.');
        },
      });
  }

  addHeaderRule(): void {
    this.headerRules.update((rules) => [
      ...rules,
      { attributeName: '', dataType: 'string', sourceLabel: '' },
    ]);
  }

  removeHeaderRule(index: number): void {
    this.headerRules.update((rules) => rules.filter((_, i) => i !== index));
  }

  addLineItemColumn(): void {
    this.lineItemColumns.update((cols) => [
      ...cols,
      { attributeName: '', sourceHeader: '', dataType: 'string' },
    ]);
  }

  removeLineItemColumn(index: number): void {
    this.lineItemColumns.update((cols) => cols.filter((_, i) => i !== index));
  }

  copyJson(): void {
    if (!this.jsonOutputText) return;
    navigator.clipboard.writeText(this.jsonOutputText);
    this.notifications.success('Beautified JSON copied to clipboard.');
  }

  copyExportUrl(): void {
    if (!this.selectedDocumentId()) return;
    const url = this.extractionApi.exportUrl(this.selectedDocumentId());
    navigator.clipboard.writeText(url);
    this.notifications.success('Export endpoint URL copied to clipboard.');
  }

  private buildSchemaDefinition(): SchemaDefinition {
    return {
      headerFields: this.headerRules().filter((r) => r.attributeName.trim()),
      lineItems: this.lineItemColumns().some((c) => c.attributeName.trim())
        ? {
            arrayAttributeName: this.arrayAttributeName.trim() || 'items',
            rowRegex: this.rowRegex.trim() || undefined,
            columns: this.lineItemColumns().filter((c) => c.attributeName.trim()),
          }
        : null,
    };
  }
}
