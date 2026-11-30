import { Component, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'di-kpi-card',
  standalone: true,
  imports: [MatIconModule],
  template: `
    <div class="di-card di-kpi">
      <div class="di-kpi-top">
        <span class="di-kpi-label">{{ label() }}</span>
        @if (icon()) {
          <mat-icon class="di-kpi-icon">{{ icon() }}</mat-icon>
        }
      </div>
      <div class="di-kpi-value">{{ value() }}</div>
      <div class="di-kpi-footer">
        @if (subtitle()) {
          <span class="di-muted">{{ subtitle() }}</span>
        }
        @if (isMock()) {
          <span class="di-mock-tag">Sample</span>
        }
      </div>
    </div>
  `,
  styles: `
    .di-kpi {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .di-kpi-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .di-kpi-label {
      font-size: 0.85rem;
      font-weight: 500;
      color: var(--di-text-muted);
    }
    .di-kpi-icon {
      color: var(--di-primary);
      font-size: 20px;
      width: 20px;
      height: 20px;
    }
    .di-kpi-value {
      font-size: 1.75rem;
      font-weight: 700;
      color: var(--di-text);
    }
    .di-kpi-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.78rem;
    }
    .di-mock-tag {
      background: var(--di-warning-soft);
      color: var(--di-warning);
      padding: 2px 6px;
      border-radius: 4px;
      font-weight: 600;
      font-size: 0.7rem;
    }
  `,
})
export class KpiCardComponent {
  readonly label = input.required<string>();
  readonly value = input.required<string | number>();
  readonly subtitle = input<string>('');
  readonly icon = input<string>('');
  readonly isMock = input<boolean>(false);
}
