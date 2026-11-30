import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth/auth.service';
import { NotificationService } from '../../core/services/notification.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';

@Component({
  selector: 'di-change-password',
  standalone: true,
  imports: [ReactiveFormsModule, MatFormFieldModule, MatInputModule, MatButtonModule, PageHeaderComponent],
  template: `
    <di-page-header title="Change Password" subtitle="Update your account password" />
    <div class="di-card di-pw-card">
      <form [formGroup]="form" (ngSubmit)="submit()" class="di-pw-form">
        <mat-form-field appearance="outline">
          <mat-label>Current Password</mat-label>
          <input matInput type="password" formControlName="currentPassword" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>New Password (min 8 characters)</mat-label>
          <input matInput type="password" formControlName="newPassword" />
        </mat-form-field>
        <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || loading()">
          {{ loading() ? 'Updating...' : 'Update Password' }}
        </button>
      </form>
    </div>
  `,
  styles: `
    .di-pw-card { max-width: 480px; padding: 24px; }
    .di-pw-form { display: flex; flex-direction: column; gap: 14px; }
  `,
})
export class ChangePasswordComponent {
  private readonly fb = inject(FormBuilder);
  private readonly auth = inject(AuthService);
  private readonly notifications = inject(NotificationService);

  readonly loading = signal(false);
  readonly form = this.fb.nonNullable.group({
    currentPassword: ['', [Validators.required]],
    newPassword: ['', [Validators.required, Validators.minLength(8)]],
  });

  submit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const { currentPassword, newPassword } = this.form.getRawValue();
    this.auth.changePassword(currentPassword, newPassword).subscribe({
      next: (msg) => {
        this.loading.set(false);
        this.form.reset();
        this.notifications.success(msg);
      },
      error: (err) => {
        this.loading.set(false);
        this.notifications.error(err?.error?.error?.message || 'Failed to update password.');
      },
    });
  }
}
