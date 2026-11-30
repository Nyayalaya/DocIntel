import { Component, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'di-empty-state',
  standalone: true,
  imports: [MatIconModule],
  template: `
    <div class="di-card di-empty">
      <mat-icon class="di-empty-icon">{{ icon() }}</mat-icon>
      <h3>{{ title() }}</h3>
      <p class="di-muted">{{ description() }}</p>
      <ng-content />
    </div>
  `,
  styles: `
    .di-empty {
      text-align: center;
      padding: 40px 24px;
    }
    .di-empty-icon {
      font-size: 40px;
      width: 40px;
      height: 40px;
      color: var(--di-primary);
      margin-bottom: 8px;
    }
    h3 { margin: 0 0 6px; font-size: 1.05rem; }
    p { margin: 0 0 16px; font-size: 0.9rem; }
  `,
})
export class EmptyStateComponent {
  readonly icon = input<string>('inbox');
  readonly title = input.required<string>();
  readonly description = input<string>('');
}
