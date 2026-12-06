import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  RagAskResponse,
  SemanticSearchHit,
  TenantKbConfig,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class RagApiService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  private unwrap<T>(obs: Observable<ApiResponse<T>>): Observable<T> {
    return obs.pipe(map((res) => res.data as T));
  }

  semanticSearch(query: string, topK = 8, workspaceId?: string | null): Observable<SemanticSearchHit[]> {
    return this.unwrap(
      this.http.post<ApiResponse<SemanticSearchHit[]>>(`${this.config.apiBaseUrl}/search/semantic`, {
        query,
        top_k: topK,
        workspace_id: workspaceId || null,
      }),
    );
  }

  ask(
    question: string,
    options?: { topK?: number; workspaceId?: string | null; llmProvider?: string | null },
  ): Observable<RagAskResponse> {
    return this.unwrap(
      this.http.post<ApiResponse<RagAskResponse>>(`${this.config.apiBaseUrl}/rag/ask`, {
        question,
        top_k: options?.topK ?? 6,
        workspace_id: options?.workspaceId || null,
        llm_provider: options?.llmProvider || null,
      }),
    );
  }

  getTenantKbConfig(tenantId?: string): Observable<TenantKbConfig> {
    const url = tenantId
      ? `${this.config.apiBaseUrl}/tenants/${tenantId}/knowledge-base-config`
      : `${this.config.apiBaseUrl}/tenants/me/knowledge-base-config`;
    return this.unwrap(this.http.get<ApiResponse<TenantKbConfig>>(url));
  }

  updateTenantKbConfig(body: TenantKbConfig, tenantId?: string): Observable<TenantKbConfig> {
    const url = tenantId
      ? `${this.config.apiBaseUrl}/tenants/${tenantId}/knowledge-base-config`
      : `${this.config.apiBaseUrl}/tenants/me/knowledge-base-config`;
    return this.unwrap(this.http.put<ApiResponse<TenantKbConfig>>(url, body));
  }
}
