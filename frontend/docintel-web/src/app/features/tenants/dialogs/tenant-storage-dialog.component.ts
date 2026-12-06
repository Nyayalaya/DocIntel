import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { StorageProviderType } from '../../../core/models/api.models';
import { NotificationService } from '../../../core/services/notification.service';
import { StorageApiService } from '../../../core/services/storage-api.service';

@Component({
  selector: 'di-tenant-storage-dialog',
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
    <h2 mat-dialog-title>Configure Document Storage</h2>
    <mat-dialog-content class="di-dlg-grid">
      <mat-form-field appearance="outline" class="di-span-2">
        <mat-label>Storage Provider</mat-label>
        <mat-select [(ngModel)]="providerType">
          <mat-option value="google_drive">Google Drive / Google Docs</mat-option>
          <mat-option value="s3">AWS S3 / Cloudflare R2 / MinIO (S3-Compatible)</mat-option>
          <mat-option value="azure_blob">Azure Blob Storage</mat-option>
          <mat-option value="platform_managed">Platform-Managed Storage (Opt-In)</mat-option>
        </mat-select>
      </mat-form-field>

      <mat-form-field appearance="outline" class="di-span-2">
        <mat-label>Profile Display Name</mat-label>
        <input matInput [(ngModel)]="displayName" placeholder="e.g. Primary Tenant Storage" />
      </mat-form-field>

      @if (providerType === 's3') {
        <mat-form-field appearance="outline"><mat-label>Bucket Name</mat-label><input matInput [(ngModel)]="s3Bucket" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Region</mat-label><input matInput [(ngModel)]="s3Region" /></mat-form-field>
        <mat-form-field appearance="outline" class="di-span-2"><mat-label>Custom Endpoint URL (R2 / MinIO)</mat-label><input matInput [(ngModel)]="s3Endpoint" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Access Key ID</mat-label><input matInput [(ngModel)]="s3AccessKey" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Secret Access Key</mat-label><input matInput type="password" [(ngModel)]="s3SecretKey" /></mat-form-field>
      }

      @if (providerType === 'google_drive') {
        <mat-form-field appearance="outline"><mat-label>Drive Folder ID</mat-label><input matInput [(ngModel)]="driveFolderId" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>OAuth Client ID</mat-label><input matInput [(ngModel)]="driveClientId" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>OAuth Client Secret</mat-label><input matInput type="password" [(ngModel)]="driveClientSecret" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>OAuth Refresh Token</mat-label><input matInput type="password" [(ngModel)]="driveRefreshToken" /></mat-form-field>
      }

      @if (providerType === 'azure_blob') {
        <mat-form-field appearance="outline"><mat-label>Account Name</mat-label><input matInput [(ngModel)]="azureAccount" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Container Name</mat-label><input matInput [(ngModel)]="azureContainer" /></mat-form-field>
        <mat-form-field appearance="outline" class="di-span-2"><mat-label>Account Key or SAS Token</mat-label><input matInput type="password" [(ngModel)]="azureKey" /></mat-form-field>
      }

      <mat-checkbox [(ngModel)]="isDefault" class="di-span-2">Set as active default for uploads</mat-checkbox>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close>Cancel</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="saving()">
        {{ saving() ? 'Saving...' : 'Save Storage Profile' }}
      </button>
    </mat-dialog-actions>
  `,
  styles: `
    .di-dlg-grid { display: grid; grid-template-columns: repeat(2, minmax(220px, 1fr)); gap: 12px; padding-top: 8px; }
    .di-span-2 { grid-column: 1 / -1; }
  `,
})
export class TenantStorageDialogComponent {
  readonly data = inject<{ tenantId: string }>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<TenantStorageDialogComponent>);
  private readonly api = inject(StorageApiService);
  private readonly notify = inject(NotificationService);

  readonly saving = signal(false);
  providerType: StorageProviderType = 's3';
  displayName = '';
  isDefault = true;

  s3Bucket = '';
  s3Region = 'us-east-1';
  s3Endpoint = '';
  s3AccessKey = '';
  s3SecretKey = '';
  driveFolderId = '';
  driveClientId = '';
  driveClientSecret = '';
  driveRefreshToken = '';
  azureAccount = '';
  azureContainer = '';
  azureKey = '';

  save(): void {
    if (!this.displayName.trim()) {
      this.notify.error('Profile display name is required.');
      return;
    }
    let configJson: Record<string, unknown> = {};
    let credentials: Record<string, unknown> | undefined;
    if (this.providerType === 's3') {
      configJson = { bucket: this.s3Bucket.trim(), region: this.s3Region.trim(), endpoint_url: this.s3Endpoint.trim() || null };
      credentials = { access_key_id: this.s3AccessKey.trim(), secret_access_key: this.s3SecretKey.trim() };
    } else if (this.providerType === 'google_drive') {
      configJson = { folder_id: this.driveFolderId.trim() };
      credentials = {
        client_id: this.driveClientId.trim(),
        client_secret: this.driveClientSecret.trim(),
        refresh_token: this.driveRefreshToken.trim(),
      };
    } else if (this.providerType === 'azure_blob') {
      configJson = { account_name: this.azureAccount.trim(), container_name: this.azureContainer.trim() };
      credentials = { account_key: this.azureKey.trim() };
    }

    this.saving.set(true);
    this.api
      .createProfile(
        {
          provider_type: this.providerType,
          display_name: this.displayName.trim(),
          manage_by_platform: this.providerType === 'platform_managed',
          is_default: this.isDefault,
          config_json: configJson,
          credentials,
        },
        this.data.tenantId,
      )
      .subscribe({
        next: (res) => {
          this.saving.set(false);
          this.notify.success('Storage profile saved.');
          this.dialogRef.close(res);
        },
        error: () => {
          this.saving.set(false);
          this.notify.error('Failed to save storage profile.');
        },
      });
  }
}
