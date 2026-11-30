import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { NotificationService } from '../../core/services/notification.service';

@Component({
  selector: 'di-accept-invitation',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule],
  template: `
    <div class="di-card di-auth-card">
      <h1>Accept Invitation</h1>
      <p class="di-muted">Complete your DocIntel™ account setup.</p>

      <form [formGroup]="form" (ngSubmit)="submit()" class="di-auth-form">
        <mat-form-field appearance="outline">
          <mat-label>Invitation Token</mat-label>
          <input matInput formControlName="token" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>First Name</mat-label>
          <input matInput formControlName="firstName" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Last Name</mat-label>
          <input matInput formControlName="lastName" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Password</mat-label>
          <input matInput type="password" formControlName="newPassword" />
        </mat-form-field>
        <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || loading()">
          {{ loading() ? 'Activating...' : 'Activate Account' }}
        </button>
      </form>

      <div class="di-back-link">
        <a routerLink="/auth/login">Back to Sign In</a>
      </div>
    </div>
  `,
  styles: `
    .di-auth-card { width: 100%; max-width: 420px; padding: 32px; }
    .di-auth-form { display: flex; flex-direction: column; gap: 14px; margin-top: 16px; }
    .di-back-link { margin-top: 16px; text-align: center; font-size: 0.85rem; }
  `,
})
export class AcceptInvitationComponent {
  private readonly fb = inject(FormBuilder);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);
  private readonly notifications = inject(NotificationService);

  readonly loading = signal(false);
  readonly form = this.fb.nonNullable.group({
    token: [this.route.snapshot.queryParamMap.get('token') ?? '', [Validators.required, Validators.minLength(16)]],
    firstName: [''],
    lastName: [''],
    newPassword: ['', [Validators.required, Validators.minLength(8)]],
  });

  submit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const v = this.form.getRawValue();
    this.auth
      .acceptInvitation({
        token: v.token,
        new_password: v.newPassword,
        first_name: v.firstName || undefined,
        last_name: v.lastName || undefined,
      })
      .subscribe({
        next: (msg) => {
          this.loading.set(false);
          this.notifications.success(msg);
          this.router.navigate(['/auth/login']);
        },
        error: (err) => {
          this.loading.set(false);
          this.notifications.error(err?.error?.error?.message || 'Invalid or expired invitation.');
        },
      });
  }
}
