import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NotificationService } from '../../core/services/notification.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { PlatformOverviewService, PlatformPlanRow } from '../core/platform-overview.service';

@Component({
  selector: 'di-platform-subscriptions',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatTooltipModule, PageHeaderComponent, StatusBadgeComponent],
  template: `
    <di-page-header
      title="Subscription Plans"
      subtitle="Commercial tiers, feature entitlements, and default tenant quotas"
    />

    <div class="di-card di-pad">
      <table mat-table [dataSource]="plans()" class="di-table">
        <ng-container matColumnDef="code">
          <th mat-header-cell *matHeaderCellDef>Code</th>
          <td mat-cell *matCellDef="let p"><code>{{ p.code }}</code></td>
        </ng-container>
        <ng-container matColumnDef="name">
          <th mat-header-cell *matHeaderCellDef>Plan</th>
          <td mat-cell *matCellDef="let p"><strong>{{ p.name }}</strong></td>
        </ng-container>
        <ng-container matColumnDef="limits">
          <th mat-header-cell *matHeaderCellDef>Limits (Users / API RPM / OCR)</th>
          <td mat-cell *matCellDef="let p">
            Users: {{ p.limits_json?.['max_users'] ?? 'Unlimited' }} ·
            RPM: {{ p.limits_json?.['max_api_rpm'] ?? '-' }} ·
            Pages: {{ p.limits_json?.['max_ocr_pages'] ?? '-' }}
          </td>
        </ng-container>
        <ng-container matColumnDef="features">
          <th mat-header-cell *matHeaderCellDef>Entitled Features</th>
          <td mat-cell *matCellDef="let p">{{ p.enabled_features.length }} features</td>
        </ng-container>
        <ng-container matColumnDef="status">
          <th mat-header-cell *matHeaderCellDef>Status</th>
          <td mat-cell *matCellDef="let p">
            <di-status-badge [status]="p.status === 'active' ? 'Active' : 'Retired'" />
          </td>
        </ng-container>
        <ng-container matColumnDef="actions">
          <th mat-header-cell *matHeaderCellDef>Action</th>
          <td mat-cell *matCellDef="let p">
            @if (p.status === 'active') {
              <button mat-icon-button color="warn" matTooltip="Retire Plan" (click)="retire(p)">
                <mat-icon>archive</mat-icon>
              </button>
            }
          </td>
        </ng-container>
        <tr mat-header-row *matHeaderRowDef="['code', 'name', 'limits', 'features', 'status', 'actions']"></tr>
        <tr mat-row *matRowDef="let row; columns: ['code', 'name', 'limits', 'features', 'status', 'actions']"></tr>
      </table>
    </div>
  `,
  styles: `
    .di-pad { padding: 16px; }
    .di-table { width: 100%; }
  `,
})
export class PlatformSubscriptionsComponent implements OnInit {
  private readonly service = inject(PlatformOverviewService);
  private readonly notify = inject(NotificationService);
  readonly plans = signal<PlatformPlanRow[]>([]);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.service.listPlans().subscribe((rows) => this.plans.set(rows));
  }

  retire(p: PlatformPlanRow): void {
    this.service.retirePlan(p.id).subscribe(() => {
      this.notify.success(`Plan ${p.name} retired.`);
      this.load();
    });
  }
}
