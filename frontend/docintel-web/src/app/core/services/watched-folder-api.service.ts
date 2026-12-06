import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  IntegrationDocumentTelemetry,
  WatchedFolderItem,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class WatchedFolderApiService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  private unwrap<T>(obs: Observable<ApiResponse<T>>): Observable<T> {
    return obs.pipe(map((res) => res.data as T));
  }

  listFolders(tenantId?: string): Observable<WatchedFolderItem[]> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.get<ApiResponse<WatchedFolderItem[]>>(`${this.config.apiBaseUrl}/watched-folders${q}`),
    );
  }

  createFolder(
    body: {
      display_name: string;
      folder_path: string;
      processed_folder_path?: string | null;
      document_type_hint?: string | null;
      platform_code?: string | null;
      poll_interval_seconds?: number;
    },
    tenantId?: string,
  ): Observable<WatchedFolderItem> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.post<ApiResponse<WatchedFolderItem>>(
        `${this.config.apiBaseUrl}/watched-folders${q}`,
        body,
      ),
    );
  }

  scanNow(folderId: string, tenantId?: string): Observable<Record<string, unknown>> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.post<ApiResponse<Record<string, unknown>>>(
        `${this.config.apiBaseUrl}/watched-folders/${folderId}/scan${q}`,
        {},
      ),
    );
  }

  deleteFolder(folderId: string, tenantId?: string): Observable<{ deleted: string }> {
    const q = tenantId ? `?tenant_id=${tenantId}` : '';
    return this.unwrap(
      this.http.delete<ApiResponse<{ deleted: string }>>(
        `${this.config.apiBaseUrl}/watched-folders/${folderId}${q}`,
      ),
    );
  }

  listIntegrationDocuments(): Observable<IntegrationDocumentTelemetry[]> {
    return this.unwrap(
      this.http.get<ApiResponse<IntegrationDocumentTelemetry[]>>(
        `${this.config.apiBaseUrl}/integrations/documents`,
      ),
    );
  }
}
