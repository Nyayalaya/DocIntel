import { Routes } from '@angular/router';
import { authGuard, permissionGuard } from './core/guards/auth.guard';
import { AdminLayoutComponent } from './layouts/admin-layout/admin-layout.component';
import { AuthLayoutComponent } from './layouts/auth-layout/auth-layout.component';

export const routes: Routes = [
  {
    path: 'auth',
    component: AuthLayoutComponent,
    children: [
      {
        path: 'login',
        loadComponent: () =>
          import('./features/auth/login.component').then((m) => m.LoginComponent),
      },
      {
        path: 'forgot-password',
        loadComponent: () =>
          import('./features/auth/forgot-password.component').then((m) => m.ForgotPasswordComponent),
      },
      {
        path: 'reset-password',
        loadComponent: () =>
          import('./features/auth/reset-password.component').then((m) => m.ResetPasswordComponent),
      },
      {
        path: 'verify-email',
        loadComponent: () =>
          import('./features/auth/verify-email.component').then((m) => m.VerifyEmailComponent),
      },
      {
        path: 'accept-invitation',
        loadComponent: () =>
          import('./features/auth/accept-invitation.component').then((m) => m.AcceptInvitationComponent),
      },
      { path: '', redirectTo: 'login', pathMatch: 'full' },
    ],
  },
  {
    path: '',
    component: AdminLayoutComponent,
    canActivate: [authGuard],
    children: [
      { path: '', redirectTo: 'dashboard', pathMatch: 'full' },
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./features/dashboard/dashboard.component').then((m) => m.DashboardComponent),
      },
      {
        path: 'change-password',
        loadComponent: () =>
          import('./features/auth/change-password.component').then((m) => m.ChangePasswordComponent),
      },
      {
        path: 'documents',
        canActivate: [permissionGuard('document.read')],
        loadComponent: () =>
          import('./features/documents/documents.component').then((m) => m.DocumentsComponent),
      },
      {
        path: 'processing',
        canActivate: [permissionGuard('document.read')],
        loadComponent: () =>
          import('./features/placeholder/feature-placeholder.component').then(
            (m) => m.FeaturePlaceholderComponent,
          ),
        data: { title: 'Processing Jobs', subtitle: 'Asynchronous document pipeline jobs & stage runs' },
      },
      {
        path: 'document-review',
        canActivate: [permissionGuard('document.review')],
        loadComponent: () =>
          import('./features/document-review/document-review.component').then(
            (m) => m.DocumentReviewComponent,
          ),
      },
      {
        path: 'extraction-schemas',
        canActivate: [permissionGuard('document.read')],
        loadComponent: () =>
          import('./features/extraction-schemas/extraction-mapping.component').then(
            (m) => m.ExtractionMappingComponent,
          ),
      },
      {
        path: 'industry-packs',
        loadComponent: () =>
          import('./features/industry-packs/industry-packs.component').then(
            (m) => m.IndustryPacksComponent,
          ),
      },
      {
        path: 'integrations',
        canActivate: [permissionGuard('integration.read')],
        loadComponent: () =>
          import('./features/integrations/integrations.component').then(
            (m) => m.IntegrationsComponent,
          ),
      },
      {
        path: 'knowledge-base',
        loadComponent: () =>
          import('./features/knowledge-base/knowledge-base.component').then(
            (m) => m.KnowledgeBaseComponent,
          ),
      },
      {
        path: 'storage-settings',
        canActivate: [permissionGuard('settings.manage')],
        loadComponent: () =>
          import('./features/storage-settings/storage-settings.component').then(
            (m) => m.StorageSettingsComponent,
          ),
      },
      {
        path: 'tenants',
        canActivate: [permissionGuard('tenant.read')],
        loadComponent: () =>
          import('./features/tenants/tenants.component').then((m) => m.TenantsComponent),
      },
      {
        path: 'workspaces',
        canActivate: [permissionGuard('workspace.read')],
        loadComponent: () =>
          import('./features/workspaces/workspaces.component').then((m) => m.WorkspacesComponent),
      },
      {
        path: 'users',
        canActivate: [permissionGuard('user.read')],
        loadComponent: () =>
          import('./features/users/users.component').then((m) => m.UsersComponent),
      },
      {
        path: 'roles-permissions',
        canActivate: [permissionGuard('role.read')],
        loadComponent: () =>
          import('./features/roles-permissions/roles-permissions.component').then(
            (m) => m.RolesPermissionsComponent,
          ),
      },
      {
        path: 'audit-logs',
        canActivate: [permissionGuard('audit.read')],
        loadComponent: () =>
          import('./features/placeholder/feature-placeholder.component').then(
            (m) => m.FeaturePlaceholderComponent,
          ),
        data: { title: 'Audit Logs', subtitle: 'Immutable security & processing event history' },
      },
      {
        path: 'system-settings',
        loadComponent: () =>
          import('./features/system-settings/system-settings.component').then(
            (m) => m.SystemSettingsComponent,
          ),
      },
    ],
  },
  { path: '**', redirectTo: 'dashboard' },
];
