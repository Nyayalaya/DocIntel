import { Component, input } from '@angular/core';

@Component({
  selector: 'di-page-header',
  standalone: true,
  template: `
    <div class="di-page-header">
      <div>
        <h1 class="di-page-title">{{ title() }}</h1>
        @if (subtitle()) {
          <p class="di-page-subtitle">{{ subtitle() }}</p>
        }
      </div>
      <div class="di-page-actions">
        <ng-content />
      </div>
    </div>
  `,
  styles: `
    .di-page-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      margin-bottom: 20px;
      flex-wrap: wrap;
    }
    .di-page-title {
      margin: 0;
      font-size: 1.5rem;
      font-weight: 600;
      color: var(--di-text);
    }
    .di-page-subtitle {
      margin: 4px 0 0;
      font-size: 0.9rem;
      color: var(--di-text-muted);
    }
    .di-page-actions {
      display: flex;
      gap: 8px;
      align-items: center;
    }
  `,
})
export class PageHeaderComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string>('');
}
