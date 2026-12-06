import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { StorageApiService } from '../../core/services/storage-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { StorageProfileItem, StorageProviderType } from '../../core/models/api.models';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-storage-settings',
  standalone: true,
  imports: [
    FormsModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatCheckboxModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      title="Document Storage Configuration"
      subtitle="Configure per-tenant BYOS storage (Google Drive, S3/R2/MinIO, Azure Blob) or opt into Platform-Managed storage"
    />

    <div class="di-grid">
      <mat-card class="di-card">
        <mat-card-header>
          <mat-card-title>Add Tenant Storage Profile</mat-card-title>
          <mat-card-subtitle>
            Documents upload directly to your tenant storage unless Platform-Managed is selected.
          </mat-card-subtitle>
        </mat-card-header>
        <mat-card-content class="di-form">
          <mat-form-field appearance="outline">
            <mat-label>Storage Provider</mat-label>
            <mat-select [(ngModel)]="providerType">
              <mat-option value="google_drive">Google Drive / Google Docs</mat-option>
              <mat-option value="s3">AWS S3 / Cloudflare R2 / MinIO (S3-Compatible)</mat-option>
              <mat-option value="azure_blob">Azure Blob Storage</mat-option>
              <mat-option value="platform_managed">Platform-Managed Storage (Opt-In)</mat-option>
            </mat-select>
          </mat-form-field>

          <mat-form-field appearance="outline">
            <mat-label>Profile Display Name</mat-label>
            <input matInput [(ngModel)]="displayName" placeholder="e.g. Primary Tenant S3 / Drive" />
          </mat-form-field>

          @if (providerType === 'google_drive') {
            <mat-form-field appearance="outline">
              <mat-label>Google Drive Folder ID (optional)</mat-label>
              <input matInput [(ngModel)]="driveFolderId" placeholder="1AbCDefGhI..." />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>OAuth Client ID</mat-label>
              <input matInput [(ngModel)]="driveClientId" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>OAuth Client Secret</mat-label>
              <input matInput type="password" [(ngModel)]="driveClientSecret" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>OAuth Refresh Token</mat-label>
              <input matInput type="password" [(ngModel)]="driveRefreshToken" />
            </mat-form-field>
          }

          @if (providerType === 's3') {
            <mat-form-field appearance="outline">
              <mat-label>Bucket Name</mat-label>
              <input matInput [(ngModel)]="s3Bucket" placeholder="my-tenant-documents" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Region</mat-label>
              <input matInput [(ngModel)]="s3Region" placeholder="us-east-1 or auto" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Custom Endpoint URL (for R2 / MinIO / B2)</mat-label>
              <input matInput [(ngModel)]="s3EndpointUrl" placeholder="https://<account>.r2.cloudflarestorage.com" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Storage Class (Cost Tier)</mat-label>
              <mat-select [(ngModel)]="s3StorageClass">
                <mat-option value="STANDARD">STANDARD</mat-option>
                <mat-option value="STANDARD_IA">STANDARD_IA (Infrequent Access)</mat-option>
                <mat-option value="INTELLIGENT_TIERING">INTELLIGENT_TIERING</mat-option>
              </mat-select>
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Access Key ID</mat-label>
              <input matInput [(ngModel)]="s3AccessKeyId" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Secret Access Key</mat-label>
              <input matInput type="password" [(ngModel)]="s3SecretAccessKey" />
            </mat-form-field>
          }

          @if (providerType === 'azure_blob') {
            <mat-form-field appearance="outline">
              <mat-label>Storage Account Name</mat-label>
              <input matInput [(ngModel)]="azureAccountName" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Container Name</mat-label>
              <input matInput [(ngModel)]="azureContainerName" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Access Tier (Cost Optimization)</mat-label>
              <mat-select [(ngModel)]="azureAccessTier">
                <mat-option value="Cool">Cool (Lower Storage Cost)</mat-option>
                <mat-option value="Hot">Hot</mat-option>
              </mat-select>
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Account Key (or leave blank if using SAS)</mat-label>
              <input matInput type="password" [(ngModel)]="azureAccountKey" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>SAS Token (optional)</mat-label>
              <input matInput type="password" [(ngModel)]="azureSasToken" />
            </mat-form-field>
          }

          <mat-checkbox [(ngModel)]="isDefault">Set as active default for document uploads</mat-checkbox>

          <button mat-flat-button color="primary" (click)="saveProfile()" [disabled]="saving()">
            <mat-icon>save</mat-icon>
            {{ saving() ? 'Saving...' : 'Save Storage Profile' }}
          </button>
        </mat-card-content>
      </mat-card>

      <mat-card class="di-card">
        <mat-card-header>
          <mat-card-title>Configured Storage Profiles</mat-card-title>
          <mat-card-subtitle>Credentials are encrypted at rest and never exposed in the UI.</mat-card-subtitle>
        </mat-card-header>
        <mat-card-content>
          @if (profiles().length === 0) {
            <p class="di-muted">No custom storage profile configured. Using default platform-managed storage.</p>
          }
          @for (p of profiles(); track p.id) {
            <div class="di-profile-row">
              <div>
                <div class="di-profile-title">
                  <strong>{{ p.display_name }}</strong>
                  @if (p.is_default) {
                    <di-status-badge status="Default" />
                  }
                  @if (p.last_test_status) {
                    <di-status-badge [status]="p.last_test_status === 'healthy' ? 'Healthy' : 'Failed'" />
                  }
                </div>
                <div class="di-muted">
                  Provider: <code>{{ p.provider_type }}</code> · Credentials stored: {{ p.has_credentials ? 'Yes' : 'No' }}
                </div>
              </div>
              <div class="di-actions">
                <button mat-stroked-button (click)="testConnection(p.id)">Test</button>
                @if (!p.is_default) {
                  <button mat-stroked-button color="primary" (click)="makeDefault(p.id)">Set Default</button>
                }
                <button mat-icon-button color="warn" (click)="removeProfile(p.id)" aria-label="Delete profile">
                  <mat-icon>delete</mat-icon>
                </button>
              </div>
            </div>
          }
        </mat-card-content>
      </mat-card>
    </div>
  `,
  styles: `
    .di-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 20px; }
    .di-form { display: flex; flex-direction: column; gap: 12px; padding-top: 12px; }
    .di-profile-row { display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--di-border); gap: 12px; }
    .di-profile-title { display: flex; align-items: center; gap: 8px; }
    .di-actions { display: flex; align-items: center; gap: 8px; }
    .di-muted { color: var(--di-text-muted); font-size: 0.85rem; }
  `,
})
export class StorageSettingsComponent implements OnInit {
  private readonly storageApi = inject(StorageApiService);
  private readonly notify = inject(NotificationService);

  readonly profiles = signal<StorageProfileItem[]>([]);
  readonly saving = signal(false);

  providerType: StorageProviderType = 's3';
  displayName = '';
  isDefault = true;

  driveFolderId = '';
  driveClientId = '';
  driveClientSecret = '';
  driveRefreshToken = '';

  s3Bucket = '';
  s3Region = 'us-east-1';
  s3EndpointUrl = '';
  s3StorageClass = 'STANDARD_IA';
  s3AccessKeyId = '';
  s3SecretAccessKey = '';

  azureAccountName = '';
  azureContainerName = '';
  azureAccessTier = 'Cool';
  azureAccountKey = '';
  azureSasToken = '';

  ngOnInit(): void {
    this.loadProfiles();
  }

  loadProfiles(): void {
    this.storageApi.listProfiles().subscribe({
      next: (rows) => this.profiles.set(rows),
      error: () => this.notify.error('Failed to load storage profiles.'),
    });
  }

  saveProfile(): void {
    if (!this.displayName.trim()) {
      this.notify.error('Please provide a profile display name.');
      return;
    }

    let configJson: Record<string, unknown> = {};
    let credentials: Record<string, unknown> | undefined;

    if (this.providerType === 'google_drive') {
      configJson = { folder_id: this.driveFolderId.trim() };
      credentials = {
        client_id: this.driveClientId.trim(),
        client_secret: this.driveClientSecret.trim(),
        refresh_token: this.driveRefreshToken.trim(),
      };
    } else if (this.providerType === 's3') {
      configJson = {
        bucket: this.s3Bucket.trim(),
        region: this.s3Region.trim() || 'us-east-1',
        endpoint_url: this.s3EndpointUrl.trim() || null,
        storage_class: this.s3StorageClass,
      };
      credentials = {
        access_key_id: this.s3AccessKeyId.trim(),
        secret_access_key: this.s3SecretAccessKey.trim(),
      };
    } else if (this.providerType === 'azure_blob') {
      configJson = {
        account_name: this.azureAccountName.trim(),
        container_name: this.azureContainerName.trim(),
        access_tier: this.azureAccessTier,
      };
      credentials = {
        account_key: this.azureAccountKey.trim(),
        sas_token: this.azureSasToken.trim(),
      };
    }

    this.saving.set(true);
    this.storageApi
      .createProfile({
        provider_type: this.providerType,
        display_name: this.displayName.trim(),
        manage_by_platform: this.providerType === 'platform_managed',
        is_default: this.isDefault,
        config_json: configJson,
        credentials,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.notify.success('Storage profile saved.');
          this.loadProfiles();
        },
        error: () => {
          this.saving.set(false);
          this.notify.error('Failed to save storage profile.');
        },
      });
  }

  testConnection(id: string): void {
    this.storageApi.testProfile(id).subscribe({
      next: (res) => {
        if (res.ok) this.notify.success(res.message);
        else this.notify.error(res.message);
        this.loadProfiles();
      },
      error: () => this.notify.error('Storage connection test failed.'),
    });
  }

  makeDefault(id: string): void {
    this.storageApi.setDefault(id).subscribe({
      next: () => {
        this.notify.success('Default storage profile updated.');
        this.loadProfiles();
      },
      error: () => this.notify.error('Failed to update default storage profile.'),
    });
  }

  removeProfile(id: string): void {
    this.storageApi.deleteProfile(id).subscribe({
      next: () => {
        this.notify.success('Storage profile deleted.');
        this.loadProfiles();
      },
      error: () => this.notify.error('Failed to delete storage profile.'),
    });
  }
}
