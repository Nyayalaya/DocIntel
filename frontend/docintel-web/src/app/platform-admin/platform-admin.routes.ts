import { Routes } from '@angular/router';

export const PLATFORM_ADMIN_ROUTES: Routes = [
  {
    path: '',
    redirectTo: 'dashboard',
    pathMatch: 'full',
  },
  {
    path: 'dashboard',
    loadComponent: () =>
      import('./features/platform-dashboard.component').then(
        (m) => m.PlatformDashboardComponent,
      ),
  },
  {
    path: 'features',
    loadComponent: () =>
      import('./features/platform-features.component').then(
        (m) => m.PlatformFeaturesComponent,
      ),
  },
  {
    path: 'subscriptions',
    loadComponent: () =>
      import('./features/platform-subscriptions.component').then(
        (m) => m.PlatformSubscriptionsComponent,
      ),
  },
  {
    path: 'api-management',
    loadComponent: () =>
      import('./features/platform-api-management.component').then(
        (m) => m.PlatformApiManagementComponent,
      ),
  },
  {
    path: 'security',
    loadComponent: () =>
      import('./features/platform-security.component').then(
        (m) => m.PlatformSecurityComponent,
      ),
  },
];
