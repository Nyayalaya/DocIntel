import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { AuthService } from '../auth/auth.service';

const STATE_CHANGING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const token = auth.getAccessToken();
  const csrf = auth.getCsrfToken();

  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (csrf && STATE_CHANGING_METHODS.has(req.method.toUpperCase())) {
    headers['X-CSRF-Token'] = csrf;
  }

  const cloned = req.clone({
    withCredentials: true,
    ...(Object.keys(headers).length > 0 ? { setHeaders: headers } : {}),
  });
  return next(cloned);
};
