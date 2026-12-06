import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { TenantItem } from '../../core/models/api.models';
import { IdentityApiService } from '../../core/services/identity-api.service';
import { NotificationService } from '../../core/services/notification.service';

@Component({
  selector: 'di-tenant-form-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
  ],
  template: `
    <h2 mat-dialog-title>{{ data?.tenant ? 'Edit Tenant' : 'Create Tenant' }}</h2>
    <form [formGroup]="form" (ngSubmit)="save()">
      <mat-dialog-content class="di-form-grid">
        @if (!data?.tenant) {
          <mat-form-field appearance="outline">
            <mat-label>Tenant Code</mat-label>
            <input matInput formControlName="code" placeholder="pcbl" />
          </mat-form-field>
        }
        <mat-form-field appearance="outline">
          <mat-label>Tenant Name</mat-label>
          <input matInput formControlName="name" placeholder="PCBL Limited" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Display Name</mat-label>
          <input matInput formControlName="displayName" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Tenant Owner</mat-label>
          <input matInput formControlName="ownerName" placeholder="Owner full name" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Email (Owner Login)</mat-label>
          <input matInput type="email" formControlName="email" placeholder="owner@company.com" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Contact Number</mat-label>
          <input matInput formControlName="contactNumber" />
        </mat-form-field>
        <mat-form-field appearance="outline" class="di-span-2">
          <mat-label>{{ data?.tenant ? 'Reset Tenant Owner Password (optional)' : 'Tenant Owner Password' }}</mat-label>
          <input matInput type="password" formControlName="ownerPassword" placeholder="Min 8 characters" />
          <mat-hint>Creates/updates owner login with Tenant Admin role to manage business & team</mat-hint>
        </mat-form-field>
      </mat-dialog-content>
      <mat-dialog-actions align="end">
        <button mat-button type="button" mat-dialog-close>Cancel</button>
        <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || saving()">
          {{ saving() ? 'Saving...' : 'Save Tenant' }}
        </button>
      </mat-dialog-actions>
    </form>
  `,
  styles: `
    .di-form-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(220px, 1fr));
      gap: 12px;
      padding-top: 8px;
    }
    .di-span-2 {
      grid-column: 1 / -1;
    }
  `,
})
export class TenantFormDialogComponent implements OnInit {
  readonly data = inject<{ tenant?: TenantItem } | null>(MAT_DIALOG_DATA, { optional: true });
  private readonly dialogRef = inject(MatDialogRef<TenantFormDialogComponent>);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notify = inject(NotificationService);

  readonly saving = signal(false);

  readonly form = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.pattern(/^[a-zA-Z0-9_-]+$/)]],
    name: ['', [Validators.required]],
    displayName: [''],
    ownerName: [''],
    email: [''],
    contactNumber: [''],
    ownerPassword: ['', [Validators.minLength(8)]],
  });

  ngOnInit(): void {
    const t = this.data?.tenant;
    if (t) {
      const owner = String((t.settings_json?.['owner_name'] as string) || '');
      this.form.patchValue({
        code: t.code,
        name: t.name,
        displayName: t.display_name ?? '',
        ownerName: owner,
        email: t.email ?? '',
        contactNumber: t.contact_number ?? '',
      });
      this.form.controls.code.disable();
    }
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const v = this.form.getRawValue();
    const existingSettings = { ...(this.data?.tenant?.settings_json || {}) };
    existingSettings['owner_name'] = v.ownerName.trim() || null;

    const req$ = this.data?.tenant
      ? this.api.updateTenant(this.data.tenant.id, {
          name: v.name.trim(),
          display_name: v.displayName.trim() || undefined,
          email: v.email.trim() || undefined,
          contact_number: v.contactNumber.trim() || undefined,
          owner_name: v.ownerName.trim() || undefined,
          owner_password: v.ownerPassword.trim() || undefined,
          settings_json: existingSettings,
        })
      : this.api.createTenant({
          code: v.code.trim(),
          name: v.name.trim(),
          display_name: v.displayName.trim() || undefined,
          email: v.email.trim() || undefined,
          contact_number: v.contactNumber.trim() || undefined,
          owner_name: v.ownerName.trim() || undefined,
          owner_password: v.ownerPassword.trim() || undefined,
          settings_json: existingSettings,
        });

    req$.subscribe({
      next: (saved) => {
        this.saving.set(false);
        this.notify.success(this.data?.tenant ? 'Tenant updated.' : 'Tenant created.');
        this.dialogRef.close(saved);
      },
      error: (err) => {
        this.saving.set(false);
        this.notify.error(err?.error?.error?.message || 'Failed to save tenant.');
      },
    });
  }
}
