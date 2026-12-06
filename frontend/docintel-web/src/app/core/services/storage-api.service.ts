import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  StorageHealthResult,
  StorageProfileCreateRequest,
  StorageProfileItem,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class StorageApiService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  private unwrap<T>(obs: Observable<ApiResponse<T>>): Observable<T> {
    return obs.pipe(map((res) => res.data as T));
  }

  listProfiles(tenantId?: string): Observable<StorageProfileItem[]> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.get<ApiResponse<StorageProfileItem[]>>(`${this.config.apiBaseUrl}/storage-profiles${q}`),
    );
  }

  createProfile(body: StorageProfileCreateRequest, tenantId?: string): Observable<StorageProfileItem> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.post<ApiResponse<StorageProfileItem>>(
        `${this.config.apiBaseUrl}/storage-profiles${q}`,
        body,
      ),
    );
  }

  setDefault(profileId: string, tenantId?: string): Observable<StorageProfileItem> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.put<ApiResponse<StorageProfileItem>>(
        `${this.config.apiBaseUrl}/storage-profiles/${profileId}${q}`,
        { is_default: true },
      ),
    );
  }

  testProfile(profileId: string, tenantId?: string): Observable<StorageHealthResult> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.post<ApiResponse<StorageHealthResult>>(
        `${this.config.apiBaseUrl}/storage-profiles/${profileId}/test${q}`,
        {},
      ),
    );
  }

  deleteProfile(profileId: string, tenantId?: string): Observable<{ deleted: string }> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.delete<ApiResponse<{ deleted: string }>>(
        `${this.config.apiBaseUrl}/storage-profiles/${profileId}${q}`,
      ),
    );
  }
}
