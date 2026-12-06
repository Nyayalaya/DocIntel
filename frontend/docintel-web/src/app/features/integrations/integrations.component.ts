import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { CredentialCreated, SourceApplicationItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { LoadingStateComponent } from '../../shared/components/loading-state/loading-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';

@Component({
  selector: 'di-integrations',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
    StatusBadgeComponent,
    EmptyStateComponent,
    LoadingStateComponent,
  ],
  template: `
    <di-page-header
      title="Source Applications & Integrations"
      subtitle="Register consuming applications and manage machine-to-machine credentials"
    >
      @if (auth.hasPermission('integration.manage')) {
        <button mat-flat-button color="primary" (click)="showForm.set(!showForm())">
          <mat-icon>add</mat-icon> Register Application
        </button>
      }
    </di-page-header>

    @if (showForm()) {
      <div class="di-card di-panel">
        <h3>Register Source Application</h3>
        <form [formGroup]="form" (ngSubmit)="register()" class="di-grid-form">
          <mat-form-field appearance="outline">
            <mat-label>Application Code</mat-label>
            <input matInput formControlName="code" placeholder="erp_client" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Name</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Description</mat-label>
            <input matInput formControlName="description" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Allowed Operations (comma-separated)</mat-label>
            <input matInput formControlName="operations" />
          </mat-form-field>
          <div class="di-form-actions">
            <button mat-button type="button" (click)="showForm.set(false)">Cancel</button>
            <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid">Register</button>
          </div>
        </form>
      </div>
    }

    @if (newlyCreatedSecret(); as cred) {
      <div class="di-card di-secret-banner">
        <div>
          <strong>One-Time Client Secret Generated</strong>
          <p class="di-muted">Copy this secret now. It will never be shown again.</p>
          <div><code>client_id: {{ cred.client_id }}</code></div>
          <div><code>client_secret: {{ cred.client_secret }}</code></div>
        </div>
        <button mat-button (click)="newlyCreatedSecret.set(null)">Dismiss</button>
      </div>
    }

    <div class="di-card di-panel di-integration-guide">
      <h3>External System Upload &amp; Callback Contract</h3>
      <p class="di-muted">
        External systems (ERP, Judiciary, LIMS, Factory) can upload documents to
        <code>POST /api/v1/documents/process</code> with <code>external_document_id</code> and an optional
        <code>callback_url</code>. DocIntel™ returns the standardized Enterprise IDP JSON synchronously
        and optionally pushes a signed webhook (<code>X-DocIntel-Signature: sha256=...</code>) back to your system.
      </p>
      <pre class="di-code-sample">POST /api/v1/documents/process (multipart/form-data)
Fields: file, external_document_id, document_type_hint, language_hint, callback_url, run_idp=true
Re-deliver later: POST /api/v1/documents/&#123;document_id&#125;/deliver  &#123;"callback_url": "https://your-system/webhook"&#125;</pre>
    </div>

    @if (loading()) {
      <di-loading-state message="Loading source applications..." />
    } @else if (apps().length === 0) {
      <di-empty-state
        title="No source applications registered"
        message="Register consuming applications to issue OAuth2 client credentials."
      />
    } @else {
      <div class="di-app-grid">
        @for (app of apps(); track app.id) {
          <div class="di-card di-app-card">
            <div class="di-app-head">
              <div>
                <strong>{{ app.name }}</strong>
                <div class="di-muted"><code>{{ app.code }}</code> · {{ app.authentication_type }}</div>
              </div>
              <di-status-badge [status]="app.is_active ? 'Active' : 'Inactive'" />
            </div>
            <p class="di-muted">{{ app.description || 'No description' }}</p>
            <div class="di-ops">Scopes: {{ app.allowed_operations.join(', ') }}</div>

            <div class="di-cred-list">
              <strong>Credentials ({{ app.credentials.length }})</strong>
              @for (c of app.credentials; track c.id) {
                <div class="di-cred-row">
                  <code>{{ c.client_id }}</code>
                  <di-status-badge [status]="c.is_active && !c.revoked_at_utc ? 'Active' : 'Revoked'" />
                </div>
              }
            </div>

            @if (auth.hasPermission('integration.manage')) {
              <div class="di-app-actions">
                <button mat-stroked-button (click)="generateSecret(app)">Generate Secret</button>
                <button mat-button color="warn" (click)="revokeAll(app)">Revoke Credentials</button>
                <button mat-button (click)="toggleStatus(app)">
                  {{ app.is_active ? 'Deactivate' : 'Activate' }}
                </button>
              </div>
            }
          </div>
        }
      </div>
    }
  `,
  styles: `
    .di-panel { padding: 20px; margin-bottom: 16px; }
    .di-grid-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
    .di-form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; }
    .di-secret-banner {
      padding: 16px; margin-bottom: 16px; border: 1px solid #f59e0b; background: #fffbeb;
      display: flex; justify-content: space-between; align-items: flex-start;
    }
    .di-app-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }
    .di-app-card { padding: 18px; display: flex; flex-direction: column; gap: 10px; }
    .di-app-head { display: flex; justify-content: space-between; align-items: flex-start; }
    .di-ops { font-size: 0.82rem; }
    .di-cred-list { border-top: 1px solid var(--di-border); padding-top: 8px; }
    .di-cred-row { display: flex; justify-content: space-between; align-items: center; margin-top: 6px; }
    .di-app-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 4px; }
    .di-code-sample {
      margin: 8px 0 0; padding: 10px 12px; border-radius: 6px; border: 1px solid var(--di-border);
      background: var(--di-surface-subtle); font-family: monospace; font-size: 0.82rem; overflow-x: auto;
    }
  `,
})
export class IntegrationsComponent implements OnInit {
  readonly auth = inject(AuthService);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notifications = inject(NotificationService);

  readonly apps = signal<SourceApplicationItem[]>([]);
  readonly loading = signal(false);
  readonly showForm = signal(false);
  readonly newlyCreatedSecret = signal<CredentialCreated | null>(null);

  readonly form = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.pattern(/^[a-zA-Z0-9_-]+$/)]],
    name: ['', [Validators.required]],
    description: [''],
    operations: ['document.upload, document.read'],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.listSourceApplications().subscribe({
      next: (list) => {
        this.apps.set(list);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  register(): void {
    if (this.form.invalid) return;
    const v = this.form.getRawValue();
    const ops = v.operations
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    this.api
      .createSourceApplication({
        code: v.code,
        name: v.name,
        description: v.description || undefined,
        authentication_type: 'client_credentials',
        allowed_operations: ops,
      })
      .subscribe({
        next: () => {
          this.showForm.set(false);
          this.form.reset({ code: '', name: '', description: '', operations: 'document.upload, document.read' });
          this.notifications.success('Source application registered.');
          this.load();
        },
        error: (err) => this.notifications.error(err?.error?.error?.message || 'Registration failed.'),
      });
  }

  generateSecret(app: SourceApplicationItem): void {
    this.api.createCredentials(app.id, 'default').subscribe({
      next: (created) => {
        this.newlyCreatedSecret.set(created);
        this.notifications.success('Client credentials generated.');
        this.load();
      },
    });
  }

  revokeAll(app: SourceApplicationItem): void {
    this.api.revokeCredentials(app.id).subscribe({
      next: (res) => {
        this.notifications.success(res.message);
        this.load();
      },
    });
  }

  toggleStatus(app: SourceApplicationItem): void {
    this.api.setSourceApplicationStatus(app.id, !app.is_active).subscribe({
      next: () => {
        this.notifications.success(`Application ${!app.is_active ? 'activated' : 'deactivated'}.`);
        this.load();
      },
    });
  }
}
