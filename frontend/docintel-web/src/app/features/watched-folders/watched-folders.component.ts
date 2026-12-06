import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import {
  IntegrationDocumentTelemetry,
  WatchedFolderItem,
} from '../../core/models/api.models';
import { NotificationService } from '../../core/services/notification.service';
import { WatchedFolderApiService } from '../../core/services/watched-folder-api.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-watched-folders',
  standalone: true,
  imports: [
    FormsModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    StatusBadgeComponent,
  ],
  template: `
    <di-page-header
      title="Watched Folders & Integration Telemetry"
      subtitle="Auto-ingest scanned invoices from tenant folders and track MES/ERP exposure status (zero AI on repeated reads)"
    />

    <div class="di-grid">
      <mat-card>
        <mat-card-header>
          <mat-card-title>Add Watched Scanner Folder</mat-card-title>
        </mat-card-header>
        <mat-card-content class="di-form">
          <mat-form-field appearance="outline">
            <mat-label>Display Name</mat-label>
            <input matInput [(ngModel)]="displayName" placeholder="e.g. PCBL Invoice Scanner" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Folder Path (Server / Mounted Share)</mat-label>
            <input matInput [(ngModel)]="folderPath" placeholder="C:\\scans\\pcbl\\invoices" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Document Type Hint</mat-label>
            <input matInput [(ngModel)]="docTypeHint" placeholder="purchase_invoice" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Target Platform Code</mat-label>
            <input matInput [(ngModel)]="platformCode" placeholder="mes" />
          </mat-form-field>
          <button mat-flat-button color="primary" (click)="addFolder()">
            <mat-icon>create_new_folder</mat-icon>
            Save Watched Folder
          </button>
        </mat-card-content>
      </mat-card>

      <mat-card>
        <mat-card-header>
          <mat-card-title>Configured Watched Folders</mat-card-title>
        </mat-card-header>
        <mat-card-content>
          @for (f of folders(); track f.id) {
            <div class="di-row">
              <div>
                <strong>{{ f.display_name }}</strong>
                <div class="di-muted"><code>{{ f.folder_path }}</code> · Poll {{ f.poll_interval_seconds }}s</div>
              </div>
              <div class="di-actions">
                <button mat-stroked-button color="primary" (click)="scanNow(f.id)">Scan Now</button>
                <button mat-icon-button color="warn" (click)="removeFolder(f.id)">
                  <mat-icon>delete</mat-icon>
                </button>
              </div>
            </div>
          }
        </mat-card-content>
      </mat-card>
    </div>

    <mat-card class="di-mt">
      <mat-card-header>
        <mat-card-title>MES / Integration Document Telemetry & Exposure Status</mat-card-title>
      </mat-card-header>
      <mat-card-content>
        @for (d of telemetry(); track d.document_id) {
          <div class="di-row">
            <div>
              <strong>{{ d.original_file_name }}</strong>
              <span class="di-muted"> ({{ d.document_type || 'unclassified' }})</span>
              <div class="di-muted">
                Start: {{ d.started_at_utc || '-' }} · End: {{ d.completed_at_utc || '-' }} · Duration: {{ d.duration_ms ?? '-' }} ms
              </div>
            </div>
            <div class="di-actions">
              <di-status-badge [status]="d.processing_status" />
              <di-status-badge [status]="d.data_exposed_status" />
            </div>
          </div>
        }
      </mat-card-content>
    </mat-card>
  `,
  styles: `
    .di-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 20px; }
    .di-form { display: flex; flex-direction: column; gap: 12px; padding-top: 12px; }
    .di-row { display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--di-border); gap: 12px; }
    .di-actions { display: flex; gap: 8px; align-items: center; }
    .di-muted { font-size: 0.85rem; color: var(--di-text-muted); }
    .di-mt { margin-top: 20px; }
  `,
})
export class WatchedFoldersComponent implements OnInit {
  private readonly api = inject(WatchedFolderApiService);
  private readonly notify = inject(NotificationService);

  readonly folders = signal<WatchedFolderItem[]>([]);
  readonly telemetry = signal<IntegrationDocumentTelemetry[]>([]);

  displayName = '';
  folderPath = '';
  docTypeHint = '';
  platformCode = 'mes';

  ngOnInit(): void {
    this.loadAll();
  }

  loadAll(): void {
    this.api.listFolders().subscribe({
      next: (rows) => this.folders.set(rows),
      error: () => this.notify.error('Failed to load watched folders.'),
    });
    this.api.listIntegrationDocuments().subscribe({
      next: (rows) => this.telemetry.set(rows),
      error: () => {},
    });
  }

  addFolder(): void {
    if (!this.displayName.trim() || !this.folderPath.trim()) {
      this.notify.error('Display name and folder path are required.');
      return;
    }
    this.api
      .createFolder({
        display_name: this.displayName.trim(),
        folder_path: this.folderPath.trim(),
        document_type_hint: this.docTypeHint.trim() || null,
        platform_code: this.platformCode.trim() || null,
      })
      .subscribe({
        next: () => {
          this.notify.success('Watched folder saved.');
          this.loadAll();
        },
        error: () => this.notify.error('Failed to create watched folder.'),
      });
  }

  scanNow(id: string): void {
    this.api.scanNow(id).subscribe({
      next: (res) => {
        this.notify.success(`Scanned folder: ${res['ingested'] ?? 0} ingested (${res['deduplicated'] ?? 0} deduplicated).`);
        this.loadAll();
      },
      error: () => this.notify.error('Folder scan failed.'),
    });
  }

  removeFolder(id: string): void {
    this.api.deleteFolder(id).subscribe({
      next: () => {
        this.notify.success('Watched folder removed.');
        this.loadAll();
      },
      error: () => this.notify.error('Failed to remove watched folder.'),
    });
  }
}
