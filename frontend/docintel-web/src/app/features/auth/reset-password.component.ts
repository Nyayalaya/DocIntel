import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { NotificationService } from '../../core/services/notification.service';

@Component({
  selector: 'di-reset-password',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule],
  template: `
    <div class="di-card di-auth-card">
      <h1>Reset Password</h1>
      <p class="di-muted">Paste your reset token and choose a new password (min 8 characters).</p>

      <form [formGroup]="form" (ngSubmit)="submit()" class="di-auth-form">
        <mat-form-field appearance="outline">
          <mat-label>Reset Token</mat-label>
          <input matInput formControlName="token" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>New Password</mat-label>
          <input matInput type="password" formControlName="newPassword" />
        </mat-form-field>
        <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || loading()">
          {{ loading() ? 'Resetting...' : 'Reset Password' }}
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
export class ResetPasswordComponent {
  private readonly fb = inject(FormBuilder);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);
  private readonly notifications = inject(NotificationService);

  readonly loading = signal(false);
  readonly form = this.fb.nonNullable.group({
    token: [this.route.snapshot.queryParamMap.get('token') ?? '', [Validators.required, Validators.minLength(16)]],
    newPassword: ['', [Validators.required, Validators.minLength(8)]],
  });

  submit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const { token, newPassword } = this.form.getRawValue();
    this.auth.resetPassword(token, newPassword).subscribe({
      next: (msg) => {
        this.loading.set(false);
        this.notifications.success(msg);
        this.router.navigate(['/auth/login']);
      },
      error: (err) => {
        this.loading.set(false);
        this.notifications.error(err?.error?.error?.message || 'Invalid or expired reset token.');
      },
    });
  }
}
