import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { NotificationService } from '../../core/services/notification.service';

@Component({
  selector: 'di-login',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule],
  template: `
    <div class="di-card di-login-card">
      <div class="di-login-head">
        <div class="di-logo">DI</div>
        <h1>DocIntel™</h1>
        <p class="di-muted">Intelligent Document Processing and Understanding Platform</p>
      </div>

      <form [formGroup]="form" (ngSubmit)="submit()" class="di-login-form">
        <mat-form-field appearance="outline">
          <mat-label>Work Email</mat-label>
          <input matInput type="email" formControlName="email" placeholder="admin@docintel.local" />
          @if (form.controls.email.invalid && form.controls.email.touched) {
            <mat-error>Enter a valid email address.</mat-error>
          }
        </mat-form-field>

        <mat-form-field appearance="outline">
          <mat-label>Password</mat-label>
          <input matInput type="password" formControlName="password" placeholder="Enter your password" />
          @if (form.controls.password.invalid && form.controls.password.touched) {
            <mat-error>Password is required.</mat-error>
          }
        </mat-form-field>

        <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || loading()">
          {{ loading() ? 'Signing In...' : 'Sign In' }}
        </button>

        <div class="di-auth-links">
          <a routerLink="/auth/forgot-password">Forgot password?</a>
          <a routerLink="/auth/verify-email">Verify email</a>
        </div>

        <button mat-stroked-button type="button" (click)="enterDemoMode()">
          Continue with Local UI Preview
        </button>
      </form>
    </div>
  `,
  styles: `
    .di-login-card { width: 100%; max-width: 420px; padding: 32px; }
    .di-login-head { text-align: center; margin-bottom: 24px; }
    .di-logo {
      width: 48px; height: 48px; border-radius: 12px;
      background: var(--di-primary); color: #fff; font-weight: 700;
      display: grid; place-items: center; margin: 0 auto 12px;
    }
    h1 { margin: 0 0 6px; font-size: 1.5rem; }
    .di-login-form { display: flex; flex-direction: column; gap: 14px; }
    .di-auth-links { display: flex; justify-content: space-between; font-size: 0.85rem; }
    .di-auth-links a { color: var(--di-primary); text-decoration: none; }
  `,
})
export class LoginComponent {
  private readonly fb = inject(FormBuilder);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly notifications = inject(NotificationService);

  readonly loading = signal(false);
  readonly form = this.fb.nonNullable.group({
    email: ['admin@docintel.local', [Validators.required, Validators.email]],
    password: ['', [Validators.required]],
  });

  submit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const { email, password } = this.form.getRawValue();
    this.auth.login(email, password).subscribe({
      next: (session) => {
        this.loading.set(false);
        if (session) {
          this.router.navigate(['/dashboard']);
        } else {
          this.notifications.error('Invalid credentials.');
        }
      },
      error: (err) => {
        this.loading.set(false);
        const msg = err?.error?.error?.message || 'Could not sign in. Check credentials or backend.';
        this.notifications.error(msg);
      },
    });
  }

  enterDemoMode(): void {
    this.auth.setDemoSession();
    this.router.navigate(['/dashboard']);
  }
}
