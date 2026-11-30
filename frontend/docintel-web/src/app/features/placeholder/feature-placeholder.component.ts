import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';

@Component({
  selector: 'di-feature-placeholder',
  standalone: true,
  imports: [PageHeaderComponent, EmptyStateComponent],
  template: `
    <di-page-header [title]="title" [subtitle]="subtitle" />
    <di-empty-state
      icon="construction"
      [title]="title + ' Module Ready'"
      description="This lazy-loaded feature route is scaffolded and ready for API binding in its implementation phase."
    />
  `,
})
export class FeaturePlaceholderComponent {
  private readonly route = inject(ActivatedRoute);
  readonly title = (this.route.snapshot.data['title'] as string) || 'Module';
  readonly subtitle = (this.route.snapshot.data['subtitle'] as string) || 'DocIntel™ Portal';
}
