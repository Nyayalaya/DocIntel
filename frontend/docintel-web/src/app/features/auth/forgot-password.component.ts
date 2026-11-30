import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { NotificationService } from '../../core/services/notification.service';

@Component({
  selector: 'di-forgot-password',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule],
  template: `
    <div class="di-card di-auth-card">
      <h1>Forgot Password</h1>
      <p class="di-muted">Enter your email address to receive password reset instructions.</p>

      @if (submittedMessage()) {
        <div class="di-info-box">{{ submittedMessage() }}</div>
      } @else {
        <form [formGroup]="form" (ngSubmit)="submit()" class="di-auth-form">
          <mat-form-field appearance="outline">
            <mat-label>Work Email</mat-label>
            <input matInput type="email" formControlName="email" />
          </mat-form-field>
          <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || loading()">
            {{ loading() ? 'Sending...' : 'Request Reset Link' }}
          </button>
        </form>
      }

      <div class="di-back-link">
        <a routerLink="/auth/login">Back to Sign In</a>
      </div>
    </div>
  `,
  styles: `
    .di-auth-card { width: 100%; max-width: 420px; padding: 32px; }
    .di-auth-form { display: flex; flex-direction: column; gap: 14px; margin-top: 16px; }
    .di-info-box { padding: 12px; border-radius: 8px; background: #eff6ff; color: #1e40af; margin: 16px 0; }
    .di-back-link { margin-top: 16px; text-align: center; font-size: 0.85rem; }
  `,
})
export class ForgotPasswordComponent {
  private readonly fb = inject(FormBuilder);
  private readonly auth = inject(AuthService);
  private readonly notifications = inject(NotificationService);

  readonly loading = signal(false);
  readonly submittedMessage = signal<string | null>(null);
  readonly form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
  });

  submit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    this.auth.forgotPassword(this.form.getRawValue().email).subscribe({
      next: (msg) => {
        this.loading.set(false);
        this.submittedMessage.set(msg);
      },
      error: () => {
        this.loading.set(false);
        this.notifications.error('Unable to submit password reset request.');
      },
    });
  }
}
