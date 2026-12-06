import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { NotificationService } from '../../../core/services/notification.service';
import { WatchedFolderApiService } from '../../../core/services/watched-folder-api.service';

@Component({
  selector: 'di-tenant-folder-dialog',
  standalone: true,
  imports: [FormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatButtonModule],
  template: `
    <h2 mat-dialog-title>Add Watched Scanner Folder</h2>
    <mat-dialog-content class="di-dlg-grid">
      <mat-form-field appearance="outline">
        <mat-label>Display Name</mat-label>
        <input matInput [(ngModel)]="displayName" placeholder="e.g. PCBL Invoice Scanner" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Target Platform Code</mat-label>
        <input matInput [(ngModel)]="platformCode" placeholder="mes" />
      </mat-form-field>
      <mat-form-field appearance="outline" class="di-span-2">
        <mat-label>Folder Path</mat-label>
        <input matInput [(ngModel)]="folderPath" placeholder="C:\\scans\\pcbl\\invoices" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Document Type Hint</mat-label>
        <input matInput [(ngModel)]="docTypeHint" placeholder="purchase_invoice" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Poll Interval (sec)</mat-label>
        <input matInput type="number" [(ngModel)]="pollInterval" min="5" />
      </mat-form-field>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close>Cancel</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="saving()">
        {{ saving() ? 'Saving...' : 'Save Folder' }}
      </button>
    </mat-dialog-actions>
  `,
  styles: `
    .di-dlg-grid { display: grid; grid-template-columns: repeat(2, minmax(220px, 1fr)); gap: 12px; padding-top: 8px; }
    .di-span-2 { grid-column: 1 / -1; }
  `,
})
export class TenantFolderDialogComponent {
  readonly data = inject<{ tenantId: string }>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<TenantFolderDialogComponent>);
  private readonly api = inject(WatchedFolderApiService);
  private readonly notify = inject(NotificationService);

  readonly saving = signal(false);
  displayName = '';
  folderPath = '';
  docTypeHint = '';
  platformCode = 'mes';
  pollInterval = 15;

  save(): void {
    if (!this.displayName.trim() || !this.folderPath.trim()) {
      this.notify.error('Display name and folder path are required.');
      return;
    }
    this.saving.set(true);
    this.api
      .createFolder(
        {
          display_name: this.displayName.trim(),
          folder_path: this.folderPath.trim(),
          document_type_hint: this.docTypeHint.trim() || null,
          platform_code: this.platformCode.trim() || null,
          poll_interval_seconds: this.pollInterval,
        },
        this.data.tenantId,
      )
      .subscribe({
        next: (res) => {
          this.saving.set(false);
          this.notify.success('Watched folder added.');
          this.dialogRef.close(res);
        },
        error: () => {
          this.saving.set(false);
          this.notify.error('Failed to add watched folder.');
        },
      });
  }
}
