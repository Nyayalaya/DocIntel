import { Component, input, model, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { SchemaHeaderFieldRule, SchemaLineItemColumnRule } from '../../../core/models/api.models';

@Component({
  selector: 'di-schema-rules-editor',
  standalone: true,
  imports: [FormsModule, MatButtonModule, MatIconModule],
  template: `
    <div class="di-pane-head">
      <h3>Custom JSON Attribute Mapping</h3>
      <button
        mat-stroked-button
        [disabled]="!hasSchema() || savingSchema()"
        (click)="saveSchema.emit()"
      >
        <mat-icon>save</mat-icon>
        {{ savingSchema() ? 'Saving...' : 'Save Schema' }}
      </button>
    </div>

    <div class="di-rule-section">
      <div class="di-rule-head">
        <strong>Header / Top-Level Attributes</strong>
        <button mat-button color="primary" (click)="addHeaderRule.emit()">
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
          <button mat-icon-button color="warn" (click)="removeHeaderRule.emit($index)" aria-label="Remove">
            <mat-icon>delete</mat-icon>
          </button>
        </div>
      }
    </div>

    <div class="di-rule-section">
      <div class="di-rule-head">
        <strong>Line-Item Table Columns (Array: {{ arrayAttributeName() }})</strong>
        <button mat-button color="primary" (click)="addLineItemColumn.emit()">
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
          <button mat-icon-button color="warn" (click)="removeLineItemColumn.emit($index)" aria-label="Remove">
            <mat-icon>delete</mat-icon>
          </button>
        </div>
      }
    </div>
  `,
  styles: `
    .di-pane-head { display: flex; justify-content: space-between; align-items: center; }
    .di-rule-section { border: 1px solid var(--di-border); border-radius: 8px; padding: 10px; margin-top: 10px; }
    .di-rule-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; flex-wrap: wrap; gap: 8px; }
    .di-rule-row, .di-array-cfg { display: flex; gap: 8px; align-items: center; margin-bottom: 6px; flex-wrap: wrap; }
    .di-input {
      flex: 1; min-width: 120px; padding: 6px 8px; border: 1px solid var(--di-border);
      border-radius: 6px; font-size: 0.85rem; background: #fff;
    }
    .di-select { max-width: 100px; flex: 0 0 auto; }
  `,
})
export class SchemaRulesEditorComponent {
  readonly headerRules = input.required<SchemaHeaderFieldRule[]>();
  readonly lineItemColumns = input.required<SchemaLineItemColumnRule[]>();
  readonly hasSchema = input(false);
  readonly savingSchema = input(false);
  readonly arrayAttributeName = model('items');
  readonly rowRegex = model('');

  readonly saveSchema = output<void>();
  readonly addHeaderRule = output<void>();
  readonly removeHeaderRule = output<number>();
  readonly addLineItemColumn = output<void>();
  readonly removeLineItemColumn = output<number>();
}
