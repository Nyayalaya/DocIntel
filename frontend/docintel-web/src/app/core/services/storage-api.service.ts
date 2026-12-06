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

  listProfiles(): Observable<StorageProfileItem[]> {
    return this.unwrap(
      this.http.get<ApiResponse<StorageProfileItem[]>>(`${this.config.apiBaseUrl}/storage-profiles`),
    );
  }

  createProfile(body: StorageProfileCreateRequest): Observable<StorageProfileItem> {
    return this.unwrap(
      this.http.post<ApiResponse<StorageProfileItem>>(
        `${this.config.apiBaseUrl}/storage-profiles`,
        body,
      ),
    );
  }

  setDefault(profileId: string): Observable<StorageProfileItem> {
    return this.unwrap(
      this.http.put<ApiResponse<StorageProfileItem>>(
        `${this.config.apiBaseUrl}/storage-profiles/${profileId}`,
        { is_default: true },
      ),
    );
  }

  testProfile(profileId: string): Observable<StorageHealthResult> {
    return this.unwrap(
      this.http.post<ApiResponse<StorageHealthResult>>(
        `${this.config.apiBaseUrl}/storage-profiles/${profileId}/test`,
        {},
      ),
    );
  }

  deleteProfile(profileId: string): Observable<{ deleted: string }> {
    return this.unwrap(
      this.http.delete<ApiResponse<{ deleted: string }>>(
        `${this.config.apiBaseUrl}/storage-profiles/${profileId}`,
      ),
    );
  }
}
