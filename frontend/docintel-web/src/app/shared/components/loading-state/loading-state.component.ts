import { Component, input } from '@angular/core';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

@Component({
  selector: 'di-loading-state',
  standalone: true,
  imports: [MatProgressSpinnerModule],
  template: `
    <div class="di-loading">
      <mat-spinner diameter="32" />
      <span>{{ message() }}</span>
    </div>
  `,
  styles: `
    .di-loading {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 24px;
      color: var(--di-text-muted);
    }
  `,
})
export class LoadingStateComponent {
  readonly message = input<string>('Loading...');
}
