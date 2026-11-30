import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, switchMap, throwError } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { NotificationService } from '../services/notification.service';

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const notifications = inject(NotificationService);

  return next(req).pipe(
    catchError((err: HttpErrorResponse) => {
      const isAuthCall =
        req.url.includes('/auth/login') ||
        req.url.includes('/auth/refresh') ||
        req.url.includes('/auth/logout');

      if (err.status === 401 && !isAuthCall) {
        return auth.refresh().pipe(
          switchMap((refreshed) => {
            if (refreshed) {
              return next(req);
            }
            auth.clearSessionState();
            if (!router.url.startsWith('/auth')) {
              router.navigate(['/auth/login']);
            }
            return throwError(() => err);
          }),
          catchError(() => {
            auth.clearSessionState();
            if (!router.url.startsWith('/auth')) {
              router.navigate(['/auth/login']);
            }
            return throwError(() => err);
          }),
        );
      }

      if (err.status === 403) {
        notifications.error(err.error?.error?.message || 'Access denied.');
      } else if (err.status >= 500) {
        notifications.error('Backend service error. Please check system health.');
      }
      return throwError(() => err);
    }),
  );
};
