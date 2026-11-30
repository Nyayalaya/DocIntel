import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, RouterStateSnapshot, UrlTree, provideRouter } from '@angular/router';
import { AuthService } from '../auth/auth.service';
import { authGuard, permissionGuard } from './auth.guard';

describe('authGuard & permissionGuard', () => {
  let auth: AuthService;
  const dummyRoute = {} as ActivatedRouteSnapshot;
  const dummyState = { url: '/dashboard' } as RouterStateSnapshot;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    auth = TestBed.inject(AuthService);
  });

  it('redirects unauthenticated users to /auth/login', () => {
    const result = TestBed.runInInjectionContext(() => authGuard(dummyRoute, dummyState));
    expect(result instanceof UrlTree).toBe(true);
    expect((result as UrlTree).toString()).toBe('/auth/login');
  });

  it('allows authenticated users with matching permission', () => {
    auth.setDemoSession();
    const guard = permissionGuard('tenants:read');
    const result = TestBed.runInInjectionContext(() => guard(dummyRoute, dummyState));
    expect(result).toBe(true);
  });
});
