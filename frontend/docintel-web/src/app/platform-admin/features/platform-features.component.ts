import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NotificationService } from '../../core/services/notification.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { PlatformFeatureRow, PlatformOverviewService } from '../core/platform-overview.service';

@Component({
  selector: 'di-platform-features',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatTooltipModule, PageHeaderComponent, StatusBadgeComponent],
  template: `
    <di-page-header
      title="Platform Feature Catalog"
      subtitle="Global Parent -> Child feature hierarchy and default entitlement controls"
    />

    <div class="di-card di-pad">
      <table mat-table [dataSource]="features()" class="di-table">
        <ng-container matColumnDef="category">
          <th mat-header-cell *matHeaderCellDef>Category</th>
          <td mat-cell *matCellDef="let f">{{ f.category }}</td>
        </ng-container>
        <ng-container matColumnDef="name">
          <th mat-header-cell *matHeaderCellDef>Feature</th>
          <td mat-cell *matCellDef="let f">
            <span [class.di-child]="f.parent_id">{{ f.parent_id ? '↳ ' : '' }}{{ f.name }}</span>
          </td>
        </ng-container>
        <ng-container matColumnDef="code">
          <th mat-header-cell *matHeaderCellDef>Code</th>
          <td mat-cell *matCellDef="let f"><code>{{ f.code }}</code></td>
        </ng-container>
        <ng-container matColumnDef="default">
          <th mat-header-cell *matHeaderCellDef>Default</th>
          <td mat-cell *matCellDef="let f">{{ f.default_enabled ? 'Enabled' : 'Disabled' }}</td>
        </ng-container>
        <ng-container matColumnDef="status">
          <th mat-header-cell *matHeaderCellDef>Global Status</th>
          <td mat-cell *matCellDef="let f">
            <di-status-badge [status]="f.status === 'active' ? 'Active' : 'Disabled'" />
          </td>
        </ng-container>
        <ng-container matColumnDef="actions">
          <th mat-header-cell *matHeaderCellDef>Action</th>
          <td mat-cell *matCellDef="let f">
            <button
              mat-icon-button
              [matTooltip]="f.status === 'active' ? 'Disable Globally' : 'Enable Globally'"
              (click)="toggle(f)"
            >
              <mat-icon>{{ f.status === 'active' ? 'toggle_on' : 'toggle_off' }}</mat-icon>
            </button>
          </td>
        </ng-container>
        <tr mat-header-row *matHeaderRowDef="['category', 'name', 'code', 'default', 'status', 'actions']"></tr>
        <tr mat-row *matRowDef="let row; columns: ['category', 'name', 'code', 'default', 'status', 'actions']"></tr>
      </table>
    </div>
  `,
  styles: `
    .di-pad { padding: 16px; }
    .di-table { width: 100%; }
    .di-child { padding-left: 16px; color: var(--di-text-muted); }
  `,
})
export class PlatformFeaturesComponent implements OnInit {
  private readonly service = inject(PlatformOverviewService);
  private readonly notify = inject(NotificationService);
  readonly features = signal<PlatformFeatureRow[]>([]);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.service.listFeatures().subscribe((rows) => this.features.set(rows));
  }

  toggle(f: PlatformFeatureRow): void {
    const next = f.status === 'active' ? 'disabled' : 'active';
    this.service.setFeatureStatus(f.id, next).subscribe(() => {
      this.notify.success(`Feature ${f.code} set to ${next}.`);
      this.load();
    });
  }
}
