import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, catchError, map, of, tap } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import { ApiResponse, HealthPayload, SystemInfo } from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class HealthService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  readonly liveHealth = signal<HealthPayload | null>(null);
  readonly readyHealth = signal<HealthPayload | null>(null);
  readonly systemInfo = signal<SystemInfo | null>(null);
  readonly backendReachable = signal<boolean>(false);
  readonly lastCheckedAt = signal<string | null>(null);

  checkLive(): Observable<HealthPayload | null> {
    return this.http
      .get<ApiResponse<HealthPayload>>(`${this.config.healthBaseUrl}/health/live`)
      .pipe(
        map((res) => res.data),
        tap((payload) => {
          this.liveHealth.set(payload);
          this.backendReachable.set(payload?.status === 'alive');
          this.lastCheckedAt.set(new Date().toISOString());
        }),
        catchError(() => {
          this.liveHealth.set(null);
          this.backendReachable.set(false);
          this.lastCheckedAt.set(new Date().toISOString());
          return of(null);
        }),
      );
  }

  checkReady(): Observable<HealthPayload | null> {
    return this.http
      .get<ApiResponse<HealthPayload>>(`${this.config.healthBaseUrl}/health/ready`)
      .pipe(
        map((res) => res.data),
        tap((payload) => this.readyHealth.set(payload)),
        catchError((err) => {
          const payload = err?.error?.data ?? null;
          this.readyHealth.set(payload);
          return of(payload);
        }),
      );
  }

  loadSystemInfo(): Observable<SystemInfo | null> {
    return this.http
      .get<ApiResponse<SystemInfo>>(`${this.config.apiBaseUrl}/system/info`)
      .pipe(
        map((res) => res.data),
        tap((info) => this.systemInfo.set(info)),
        catchError(() => of(null)),
      );
  }
}
