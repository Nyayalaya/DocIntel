import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { AppConfigService } from '../config/app-config.service';
import {
  ApiResponse,
  DocumentDetail,
  DocumentTypeItem,
  ExtractionResultItem,
  ExtractionSchemaItem,
  MapDocumentResult,
  SchemaDefinition,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class ExtractionApiService {
  private readonly http = inject(HttpClient);
  private readonly config = inject(AppConfigService);

  listDocumentTypes(): Observable<DocumentTypeItem[]> {
    return this.http
      .get<ApiResponse<DocumentTypeItem[]>>(`${this.config.apiBaseUrl}/document-types`)
      .pipe(map((res) => res.data ?? []));
  }

  createDocumentType(payload: {
    code: string;
    name: string;
    description?: string;
  }): Observable<DocumentTypeItem> {
    return this.http
      .post<ApiResponse<DocumentTypeItem>>(`${this.config.apiBaseUrl}/document-types`, payload)
      .pipe(map((res) => res.data as DocumentTypeItem));
  }

  listSchemas(typeId: string): Observable<ExtractionSchemaItem[]> {
    return this.http
      .get<ApiResponse<ExtractionSchemaItem[]>>(
        `${this.config.apiBaseUrl}/document-types/${typeId}/schemas`,
      )
      .pipe(map((res) => res.data ?? []));
  }

  createSchema(
    typeId: string,
    payload: {
      schema_code: string;
      version: string;
      schema_definition: SchemaDefinition;
      extraction_instructions?: string;
      status?: string;
    },
  ): Observable<ExtractionSchemaItem> {
    return this.http
      .post<ApiResponse<ExtractionSchemaItem>>(
        `${this.config.apiBaseUrl}/document-types/${typeId}/schemas`,
        payload,
      )
      .pipe(map((res) => res.data as ExtractionSchemaItem));
  }

  updateSchema(
    schemaId: string,
    payload: {
      schema_definition: SchemaDefinition;
      extraction_instructions?: string;
      status?: string;
    },
  ): Observable<ExtractionSchemaItem> {
    return this.http
      .put<ApiResponse<ExtractionSchemaItem>>(
        `${this.config.apiBaseUrl}/schemas/${schemaId}`,
        payload,
      )
      .pipe(map((res) => res.data as ExtractionSchemaItem));
  }

  getDocumentDetail(documentId: string): Observable<DocumentDetail> {
    return this.http
      .get<ApiResponse<DocumentDetail>>(`${this.config.apiBaseUrl}/documents/${documentId}`)
      .pipe(map((res) => res.data as DocumentDetail));
  }

  mapDocument(documentId: string, schemaId: string, save = true): Observable<MapDocumentResult> {
    return this.http
      .post<ApiResponse<MapDocumentResult>>(
        `${this.config.apiBaseUrl}/documents/${documentId}/extraction/map`,
        { schema_id: schemaId, save },
      )
      .pipe(map((res) => res.data as MapDocumentResult));
  }

  saveExtraction(
    documentId: string,
    schemaId: string,
    resultJson: Record<string, unknown>,
    reviewStatus = 'approved',
  ): Observable<ExtractionResultItem> {
    return this.http
      .put<ApiResponse<ExtractionResultItem>>(
        `${this.config.apiBaseUrl}/documents/${documentId}/extraction`,
        {
          schema_id: schemaId,
          result_json: resultJson,
          review_status: reviewStatus,
        },
      )
      .pipe(map((res) => res.data as ExtractionResultItem));
  }

  getExtraction(documentId: string): Observable<ExtractionResultItem> {
    return this.http
      .get<ApiResponse<ExtractionResultItem>>(
        `${this.config.apiBaseUrl}/documents/${documentId}/extraction`,
      )
      .pipe(map((res) => res.data as ExtractionResultItem));
  }

  exportUrl(documentId: string): string {
    return `${this.config.apiBaseUrl}/documents/${documentId}/export`;
  }
}
