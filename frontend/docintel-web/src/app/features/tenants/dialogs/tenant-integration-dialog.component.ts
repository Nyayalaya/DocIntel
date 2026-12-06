import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { IdentityApiService } from '../../../core/services/identity-api.service';
import { NotificationService } from '../../../core/services/notification.service';

@Component({
  selector: 'di-tenant-integration-dialog',
  standalone: true,
  imports: [
    FormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
  ],
  template: `
    <h2 mat-dialog-title>Register 3rd-Party API Application</h2>
    <mat-dialog-content class="di-dlg-col">
      <mat-form-field appearance="outline">
        <mat-label>Application Code</mat-label>
        <input matInput [(ngModel)]="code" placeholder="pharma_app or mes" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Application Name</mat-label>
        <input matInput [(ngModel)]="name" placeholder="Pharma ERP / PCBL MES" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Permitted API Operations</mat-label>
        <mat-select [(ngModel)]="allowedOperations" multiple>
          <mat-option value="document.upload">Upload / Ingest Document (POST /integrations/ingest)</mat-option>
          <mat-option value="document.read">Read Extraction JSON & Usage (GET /integrations/documents)</mat-option>
          <mat-option value="document.process">Trigger Re-extraction / Re-index</mat-option>
        </mat-select>
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Description</mat-label>
        <input matInput [(ngModel)]="description" placeholder="External system integration" />
      </mat-form-field>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close>Cancel</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="saving()">
        {{ saving() ? 'Saving...' : 'Register' }}
      </button>
    </mat-dialog-actions>
  `,
  styles: `
    .di-dlg-col { display: flex; flex-direction: column; gap: 12px; min-width: 420px; padding-top: 8px; }
  `,
})
export class TenantIntegrationDialogComponent {
  readonly data = inject<{ tenantId: string }>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<TenantIntegrationDialogComponent>);
  private readonly api = inject(IdentityApiService);
  private readonly notify = inject(NotificationService);

  readonly saving = signal(false);
  code = '';
  name = '';
  description = '';
  allowedOperations: string[] = ['document.upload', 'document.read'];

  save(): void {
    if (!this.code.trim() || !this.name.trim()) {
      this.notify.error('Code and Name are required.');
      return;
    }
    this.saving.set(true);
    this.api
      .createSourceApplication(
        {
          code: this.code.trim(),
          name: this.name.trim(),
          description: this.description.trim() || undefined,
          authentication_type: 'client_credentials',
          allowed_operations: this.allowedOperations,
        },
        this.data.tenantId,
      )
      .subscribe({
        next: (res) => {
          this.saving.set(false);
          this.notify.success('Source application registered.');
          this.dialogRef.close(res);
        },
        error: (err) => {
          this.saving.set(false);
          this.notify.error(err?.error?.error?.message || 'Failed to register application.');
        },
      });
  }
}
