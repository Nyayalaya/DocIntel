import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  DocumentPreviewExtract,
  DocumentRecord,
  DocumentSummary,
  PaginatedResponse,
  PreviewPage,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class DocumentsApiService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  previewExtract(
    file: File,
    languageHint = 'hi,en',
    documentTypeHint?: string,
    runIdp = true,
  ): Observable<DocumentPreviewExtract> {
    const formData = new FormData();
    formData.append('file', file);
    if (languageHint.trim()) {
      formData.append('language_hint', languageHint.trim());
    }
    if (documentTypeHint?.trim()) {
      formData.append('document_type_hint', documentTypeHint.trim());
    }
    formData.append('run_idp', String(runIdp));
    return this.http
      .post<ApiResponse<DocumentPreviewExtract>>(`${this.config.apiBaseUrl}/documents/preview-extract`, formData)
      .pipe(map((res) => res.data as DocumentPreviewExtract));
  }

  deliverCallback(documentId: string, callbackUrl: string): Observable<Record<string, unknown>> {
    return this.http
      .post<ApiResponse<Record<string, unknown>>>(
        `${this.config.apiBaseUrl}/documents/${documentId}/deliver`,
        { callback_url: callbackUrl },
      )
      .pipe(map((res) => (res.data ?? {}) as Record<string, unknown>));
  }

  confirmUpload(
    file: File,
    pages: PreviewPage[],
    documentTypeHint?: string,
    idpData?: Record<string, unknown> | null,
  ): Observable<DocumentRecord> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('extracted_pages_json', JSON.stringify(pages));
    if (idpData) {
      formData.append('idp_data_json', JSON.stringify(idpData));
    }
    if (documentTypeHint?.trim()) {
      formData.append('document_type_hint', documentTypeHint.trim());
    }
    return this.http
      .post<ApiResponse<DocumentRecord>>(`${this.config.apiBaseUrl}/documents/confirm`, formData)
      .pipe(map((res) => res.data as DocumentRecord));
  }

  getIdpJson(documentId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(
      `${this.config.apiBaseUrl}/documents/${documentId}/idp-json`,
    );
  }

  generateIdpJson(documentId: string): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(
      `${this.config.apiBaseUrl}/documents/${documentId}/idp-extract`,
      {},
    );
  }

  idpJsonUrl(documentId: string): string {
    return `${this.config.apiBaseUrl}/documents/${documentId}/idp-json`;
  }

  listDocuments(page = 1, pageSize = 10, query?: string): Observable<PaginatedResponse<DocumentRecord>> {
    let params = new HttpParams().set('page', page).set('page_size', pageSize);
    if (query?.trim()) {
      params = params.set('q', query.trim());
    }
    return this.http
      .get<ApiResponse<PaginatedResponse<DocumentRecord>>>(`${this.config.apiBaseUrl}/documents`, { params })
      .pipe(map((res) => res.data as PaginatedResponse<DocumentRecord>));
  }

  getRawExport(documentId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(
      `${this.config.apiBaseUrl}/documents/${documentId}/raw-export`,
    );
  }

  rawExportUrl(documentId: string): string {
    return `${this.config.apiBaseUrl}/documents/${documentId}/raw-export`;
  }

  getMappedExport(documentId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(
      `${this.config.apiBaseUrl}/documents/${documentId}/export`,
    );
  }

  mappedExportUrl(documentId: string): string {
    return `${this.config.apiBaseUrl}/documents/${documentId}/export`;
  }

  getSummary(dateRange: '7d' | '30d' | '90d' | 'all' = '30d'): Observable<DocumentSummary> {
    const params = new HttpParams().set('date_range', dateRange);
    return this.http
      .get<ApiResponse<DocumentSummary>>(`${this.config.apiBaseUrl}/documents/summary`, { params })
      .pipe(map((res) => res.data as DocumentSummary));
  }

  getDocumentContent(documentId: string): Observable<Blob> {
    return this.http.get(`${this.config.apiBaseUrl}/documents/${documentId}/content`, {
      responseType: 'blob',
    });
  }

  reExtractDocument(
    documentId: string,
    payload: {
      language_hint?: string;
      document_type_hint?: string | null;
      original_file_name?: string;
    },
  ): Observable<DocumentRecord> {
    return this.http
      .post<ApiResponse<DocumentRecord>>(
        `${this.config.apiBaseUrl}/documents/${documentId}/re-extract`,
        payload,
      )
      .pipe(map((res) => res.data as DocumentRecord));
  }

  deleteDocument(documentId: string): Observable<{ deleted_id: string }> {
    return this.http
      .delete<ApiResponse<{ deleted_id: string }>>(
        `${this.config.apiBaseUrl}/documents/${documentId}`,
      )
      .pipe(map((res) => res.data as { deleted_id: string }));
  }
}
