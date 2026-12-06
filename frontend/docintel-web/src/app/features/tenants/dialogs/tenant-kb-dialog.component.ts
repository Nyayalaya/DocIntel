import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { TenantKbConfig } from '../../../core/models/api.models';
import { NotificationService } from '../../../core/services/notification.service';
import { RagApiService } from '../../../core/services/rag-api.service';

@Component({
  selector: 'di-tenant-kb-dialog',
  standalone: true,
  imports: [
    FormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatCheckboxModule,
    MatButtonModule,
  ],
  template: `
    <h2 mat-dialog-title>Configure Knowledge Base & RAG</h2>
    <mat-dialog-content class="di-dlg-col">
      <mat-checkbox [(ngModel)]="enabled">Enable Knowledge Base & AI Copilot for this tenant</mat-checkbox>
      <mat-checkbox [(ngModel)]="autoIndex">Auto-index documents into BGE-M3 vectors after OCR</mat-checkbox>
      <mat-form-field appearance="outline">
        <mat-label>Default LLM Provider</mat-label>
        <mat-select [(ngModel)]="llmProvider">
          <mat-option value="gemini">Gemini</mat-option>
          <mat-option value="openai">OpenAI</mat-option>
          <mat-option value="claude">Claude</mat-option>
          <mat-option value="azure_openai">Azure OpenAI</mat-option>
          <mat-option value="ollama">Local Ollama</mat-option>
        </mat-select>
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Default Top-K Chunks</mat-label>
        <input matInput type="number" [(ngModel)]="topK" min="1" max="20" />
      </mat-form-field>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close>Cancel</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="saving()">
        {{ saving() ? 'Saving...' : 'Save Settings' }}
      </button>
    </mat-dialog-actions>
  `,
  styles: `
    .di-dlg-col { display: flex; flex-direction: column; gap: 12px; min-width: 420px; padding-top: 8px; }
  `,
})
export class TenantKbDialogComponent implements OnInit {
  readonly data = inject<{ tenantId: string; config?: TenantKbConfig }>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<TenantKbDialogComponent>);
  private readonly api = inject(RagApiService);
  private readonly notify = inject(NotificationService);

  readonly saving = signal(false);
  enabled = true;
  autoIndex = true;
  llmProvider = 'gemini';
  topK = 6;

  ngOnInit(): void {
    if (this.data.config) {
      this.enabled = this.data.config.enabled;
      this.autoIndex = this.data.config.auto_index_on_ingest;
      this.llmProvider = this.data.config.llm_provider || 'gemini';
      this.topK = this.data.config.top_k_default || 6;
    }
  }

  save(): void {
    this.saving.set(true);
    this.api
      .updateTenantKbConfig(
        {
          enabled: this.enabled,
          auto_index_on_ingest: this.autoIndex,
          llm_provider: this.llmProvider,
          top_k_default: this.topK,
        },
        this.data.tenantId,
      )
      .subscribe({
        next: (cfg) => {
          this.saving.set(false);
          this.notify.success('Knowledge Base settings saved.');
          this.dialogRef.close(cfg);
        },
        error: () => {
          this.saving.set(false);
          this.notify.error('Failed to save Knowledge Base settings.');
        },
      });
  }
}
