import { Component, computed, input } from '@angular/core';

@Component({
  selector: 'di-status-badge',
  standalone: true,
  template: `<span class="di-badge" [class]="toneClass()">{{ status() }}</span>`,
  styles: `
    .di-badge {
      display: inline-flex;
      align-items: center;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
      line-height: 1.4;
    }
    .tone-success { background: var(--di-success-soft); color: var(--di-success); }
    .tone-warning { background: var(--di-warning-soft); color: var(--di-warning); }
    .tone-danger  { background: var(--di-danger-soft); color: var(--di-danger); }
    .tone-info    { background: var(--di-primary-soft); color: var(--di-primary); }
    .tone-neutral { background: var(--di-surface-subtle); color: var(--di-text-muted); border: 1px solid var(--di-border); }
  `,
})
export class StatusBadgeComponent {
  readonly status = input.required<string>();

  readonly toneClass = computed(() => {
    const s = this.status().toLowerCase();
    if (['processed', 'ready', 'alive', 'active', 'approved', 'ok', 'valid'].includes(s)) {
      return 'tone-success';
    }
    if (['review required', 'warning', 'pending', 'degraded'].includes(s)) {
      return 'tone-warning';
    }
    if (['failed', 'error', 'rejected', 'unavailable'].includes(s)) {
      return 'tone-danger';
    }
    if (['processing', 'queued', 'uploaded'].includes(s)) {
      return 'tone-info';
    }
    return 'tone-neutral';
  });
}
