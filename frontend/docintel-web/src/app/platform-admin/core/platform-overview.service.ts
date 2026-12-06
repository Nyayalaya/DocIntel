import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../../core/config/app-config.service';
import { ApiResponse, PlatformOverview } from '../../core/models/api.models';

export interface PlatformFeatureRow {
  id: string;
  code: string;
  name: string;
  category: string;
  parent_id: string | null;
  status: string;
  default_enabled: boolean;
}

export interface PlatformPlanRow {
  id: string;
  code: string;
  name: string;
  description: string | null;
  tier_order: number;
  status: string;
  limits_json: Record<string, unknown>;
  enabled_features: string[];
}

export interface PlatformCredentialRow {
  id: string;
  tenant_id: string;
  client_id: string;
  label: string | null;
  key_version: number;
  status: string;
  ip_allowlist: string[];
  rate_limit_rpm: number | null;
  is_active: boolean;
}

export interface PlatformApiUsage {
  total_requests: number;
  error_count: number;
  success_rate: number;
  avg_latency_ms: number;
  total_bytes: number;
  total_tokens: number;
}

@Injectable({ providedIn: 'root' })
export class PlatformOverviewService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  private unwrap<T>(obs: Observable<ApiResponse<T>>): Observable<T> {
    return obs.pipe(map((res) => res.data as T));
  }

  getOverview(): Observable<PlatformOverview> {
    return this.unwrap(
      this.http.get<ApiResponse<PlatformOverview>>(`${this.config.apiBaseUrl}/system/platform-overview`),
    );
  }

  listFeatures(): Observable<PlatformFeatureRow[]> {
    return this.unwrap(
      this.http.get<ApiResponse<PlatformFeatureRow[]>>(`${this.config.apiBaseUrl}/platform/features`),
    );
  }

  setFeatureStatus(id: string, status: 'active' | 'disabled'): Observable<{ id: string; status: string }> {
    return this.unwrap(
      this.http.patch<ApiResponse<{ id: string; status: string }>>(
        `${this.config.apiBaseUrl}/platform/features/${id}/status`,
        { status },
      ),
    );
  }

  listPlans(): Observable<PlatformPlanRow[]> {
    return this.unwrap(
      this.http.get<ApiResponse<PlatformPlanRow[]>>(`${this.config.apiBaseUrl}/platform/plans`),
    );
  }

  retirePlan(id: string): Observable<{ id: string; status: string }> {
    return this.unwrap(
      this.http.post<ApiResponse<{ id: string; status: string }>>(
        `${this.config.apiBaseUrl}/platform/plans/${id}/retire`,
        {},
      ),
    );
  }

  listCredentials(): Observable<PlatformCredentialRow[]> {
    return this.unwrap(
      this.http.get<ApiResponse<PlatformCredentialRow[]>>(`${this.config.apiBaseUrl}/platform/credentials`),
    );
  }

  rotateCredential(id: string): Observable<{ client_id: string; client_secret: string; key_version: number }> {
    return this.unwrap(
      this.http.post<ApiResponse<{ client_id: string; client_secret: string; key_version: number }>>(
        `${this.config.apiBaseUrl}/platform/credentials/${id}/rotate`,
        {},
      ),
    );
  }

  blacklistCredential(id: string, blacklisted: boolean): Observable<{ id: string; status: string }> {
    return this.unwrap(
      this.http.patch<ApiResponse<{ id: string; status: string }>>(
        `${this.config.apiBaseUrl}/platform/credentials/${id}/blacklist?blacklisted=${blacklisted}`,
        {},
      ),
    );
  }

  getApiUsage(): Observable<PlatformApiUsage> {
    return this.unwrap(
      this.http.get<ApiResponse<PlatformApiUsage>>(`${this.config.apiBaseUrl}/platform/api-usage`),
    );
  }

  replayDlq(): Observable<{ replayed: number }> {
    return this.unwrap(
      this.http.post<ApiResponse<{ replayed: number }>>(
        `${this.config.apiBaseUrl}/platform/outbox/replay-dlq`,
        {},
      ),
    );
  }
}
