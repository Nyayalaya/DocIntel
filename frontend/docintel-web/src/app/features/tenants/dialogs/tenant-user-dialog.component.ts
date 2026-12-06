import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { RoleItem, UserDetailItem, WorkspaceItem } from '../../../core/models/api.models';
import { IdentityApiService } from '../../../core/services/identity-api.service';
import { NotificationService } from '../../../core/services/notification.service';

export interface TenantUserDialogData {
  tenantId: string;
  roles: RoleItem[];
  workspaces: WorkspaceItem[];
  user?: UserDetailItem;
  mode?: 'create' | 'edit' | 'permissions';
}

@Component({
  selector: 'di-tenant-user-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
  ],
  template: `
    <h2 mat-dialog-title>
      {{
        data.mode === 'permissions'
          ? 'Manage Roles & Workspaces'
          : data.user
            ? 'Edit User'
            : 'Configure New User'
      }}
    </h2>
    <form [formGroup]="form" (ngSubmit)="save()">
      <mat-dialog-content class="di-dlg-grid">
        @if (data.mode !== 'permissions') {
          <mat-form-field appearance="outline">
            <mat-label>First Name</mat-label>
            <input matInput formControlName="firstName" />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Last Name</mat-label>
            <input matInput formControlName="lastName" />
          </mat-form-field>
          @if (!data.user) {
            <mat-form-field appearance="outline">
              <mat-label>Email</mat-label>
              <input matInput type="email" formControlName="email" placeholder="user@company.com" />
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Password</mat-label>
              <input matInput type="password" formControlName="password" placeholder="Min 8 chars" />
            </mat-form-field>
          }
        }
        <mat-form-field appearance="outline">
          <mat-label>Assigned Roles</mat-label>
          <mat-select formControlName="roleIds" multiple>
            @for (r of roles(); track r.id) {
              <mat-option [value]="r.id">{{ r.name }} ({{ r.code }})</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Assigned Workspaces</mat-label>
          <mat-select formControlName="workspaceIds" multiple>
            @for (w of workspaces(); track w.id) {
              <mat-option [value]="w.id">{{ w.name }}</mat-option>
            }
          </mat-select>
          <mat-hint>Defaults to Default Workspace if left unselected</mat-hint>
        </mat-form-field>
      </mat-dialog-content>
      <mat-dialog-actions align="end">
        <button mat-button type="button" mat-dialog-close>Cancel</button>
        <button mat-flat-button color="primary" type="submit" [disabled]="form.invalid || saving()">
          {{ saving() ? 'Saving...' : 'Save' }}
        </button>
      </mat-dialog-actions>
    </form>
  `,
  styles: `
    .di-dlg-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(220px, 1fr));
      gap: 12px;
      padding-top: 8px;
    }
  `,
})
export class TenantUserDialogComponent implements OnInit {
  readonly data = inject<TenantUserDialogData>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<TenantUserDialogComponent>);
  private readonly api = inject(IdentityApiService);
  private readonly fb = inject(FormBuilder);
  private readonly notify = inject(NotificationService);

  readonly saving = signal(false);
  readonly roles = signal<RoleItem[]>([]);
  readonly workspaces = signal<WorkspaceItem[]>([]);

  readonly form = this.fb.nonNullable.group({
    firstName: ['', [Validators.required]],
    lastName: ['', [Validators.required]],
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    roleIds: [[] as string[]],
    workspaceIds: [[] as string[]],
  });

  ngOnInit(): void {
    this.roles.set(this.data.roles || []);
    this.workspaces.set(this.data.workspaces || []);

    if (this.roles().length === 0) {
      this.api.listRoles().subscribe((r) => this.roles.set(r));
    }
    if (this.workspaces().length === 0) {
      this.api.listTenantWorkspaces(this.data.tenantId).subscribe((ws) => {
        this.workspaces.set(ws);
        if (!this.data.user) {
          const def = ws.find((w) => w.is_default) || ws[0];
          if (def) this.form.patchValue({ workspaceIds: [def.id] });
        }
      });
    }

    if (this.data.user) {
      this.form.patchValue({
        firstName: this.data.user.first_name,
        lastName: this.data.user.last_name,
        email: this.data.user.email,
        password: 'Placeholder@123',
        roleIds: this.data.user.role_ids || [],
        workspaceIds: this.data.user.workspace_ids || [],
      });
      this.form.controls.email.disable();
      this.form.controls.password.disable();
    } else {
      const def = this.workspaces().find((w) => w.is_default) || this.workspaces()[0];
      if (def) this.form.patchValue({ workspaceIds: [def.id] });
    }
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const v = this.form.getRawValue();

    if (!this.data.user) {
      this.api
        .createTenantUser(this.data.tenantId, {
          first_name: v.firstName.trim(),
          last_name: v.lastName.trim(),
          email: v.email.trim(),
          password: v.password,
          role_ids: v.roleIds,
          workspace_ids: v.workspaceIds,
        })
        .subscribe({
          next: (res) => {
            this.saving.set(false);
            this.notify.success('User created.');
            this.dialogRef.close(res);
          },
          error: (err) => {
            this.saving.set(false);
            this.notify.error(err?.error?.error?.message || 'Failed to create user.');
          },
        });
      return;
    }

    const uid = this.data.user.id;
    const onSuccess = () => {
      this.api.assignUserWorkspaces(uid, v.workspaceIds).subscribe({
        next: (updated) => {
          this.saving.set(false);
          this.notify.success('User updated.');
          this.dialogRef.close(updated);
        },
        error: () => {
          this.saving.set(false);
          this.dialogRef.close(true);
        },
      });
    };
    const onError = (err: { error?: { error?: { message?: string } } }) => {
      this.saving.set(false);
      this.notify.error(err?.error?.error?.message || 'Failed to update user.');
    };

    if (this.data.mode === 'permissions') {
      this.api.assignUserRoles(uid, v.roleIds).subscribe({ next: onSuccess, error: onError });
    } else {
      this.api
        .updateUser(uid, { first_name: v.firstName.trim(), last_name: v.lastName.trim() })
        .subscribe({ next: onSuccess, error: onError });
    }
  }
}
