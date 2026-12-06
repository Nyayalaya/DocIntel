import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { AuthService } from '../../core/auth/auth.service';
import { RagAskResponse, SemanticSearchHit } from '../../core/models/api.models';
import { NotificationService } from '../../core/services/notification.service';
import { RagApiService } from '../../core/services/rag-api.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';

@Component({
  selector: 'di-knowledge-base',
  standalone: true,
  imports: [
    FormsModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    PageHeaderComponent,
  ],
  template: `
    <di-page-header
      title="Knowledge Base & AI Copilot"
      subtitle="BGE-M3 hybrid semantic search and cited natural-language Q&A across tenant documents"
    />

    <div class="di-grid">
      @if (auth.hasFeature('ai_copilot_chat')) {
        <mat-card>
          <mat-card-header>
            <mat-card-title>AI Copilot Q&A</mat-card-title>
            <mat-card-subtitle>Grounded answers with document & page citations</mat-card-subtitle>
          </mat-card-header>
          <mat-card-content class="di-col">
            <div class="di-row">
              <mat-form-field appearance="outline" class="di-grow">
                <mat-label>Ask a question about your documents</mat-label>
                <input matInput [(ngModel)]="question" (keyup.enter)="ask()" placeholder="e.g. What is the total invoice amount for batch A12?" />
              </mat-form-field>
              <mat-form-field appearance="outline">
                <mat-label>Admin-Approved LLM</mat-label>
                <mat-select [(ngModel)]="llmProvider">
                  @for (p of allowedProviders(); track p) {
                    <mat-option [value]="p">{{ p }}</mat-option>
                  }
                </mat-select>
              </mat-form-field>
              <button mat-flat-button color="primary" (click)="ask()" [disabled]="asking()">
                <mat-icon>auto_awesome</mat-icon>
                {{ asking() ? 'Thinking...' : 'Ask' }}
              </button>
            </div>

          @if (ragResult(); as res) {
            <div class="di-answer">
              <div class="di-meta">Model: <code>{{ res.model_used }}</code> · Sources: {{ res.retrieved_count }}</div>
              <p>{{ res.answer }}</p>
              @for (c of res.citations; track c.chunk_id) {
                <div class="di-cite">
                  <strong>{{ c.file_name || c.document_id }} (Page {{ c.page_number }})</strong>
                  <div class="di-snippet">{{ c.snippet }}</div>
                </div>
              }
            </div>
          }
        </mat-card-content>
      </mat-card>
      }

      <mat-card>
        <mat-card-header>
          <mat-card-title>Semantic & Hybrid Search (BGE-M3)</mat-card-title>
        </mat-card-header>
        <mat-card-content class="di-col">
          <div class="di-row">
            <mat-form-field appearance="outline" class="di-grow">
              <mat-label>Semantic search query</mat-label>
              <input matInput [(ngModel)]="searchQuery" (keyup.enter)="search()" />
            </mat-form-field>
            <button mat-stroked-button color="primary" (click)="search()" [disabled]="searching()">
              <mat-icon>search</mat-icon>
              Search
            </button>
          </div>
          @for (hit of hits(); track hit.id) {
            <div class="di-cite">
              <strong>Page {{ hit.page_number }} · Score {{ hit.score.toFixed(3) }}</strong>
              <div class="di-snippet">{{ hit.content_text }}</div>
            </div>
          }
        </mat-card-content>
      </mat-card>
    </div>
  `,
  styles: `
    .di-grid { display: grid; grid-template-columns: 1fr; gap: 20px; }
    .di-col { display: flex; flex-direction: column; gap: 12px; padding-top: 12px; }
    .di-row { display: flex; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
    .di-grow { flex: 1; min-width: 240px; }
    .di-answer { background: var(--di-surface-subtle); padding: 14px; border-radius: 8px; }
    .di-meta { font-size: 0.8rem; color: var(--di-text-muted); margin-bottom: 8px; }
    .di-cite { border-left: 3px solid var(--di-primary, #2563eb); padding: 6px 10px; margin-top: 8px; background: #fff; }
    .di-snippet { font-size: 0.85rem; color: var(--di-text-muted); margin-top: 4px; }
  `,
})
export class KnowledgeBaseComponent implements OnInit {
  private readonly ragApi = inject(RagApiService);
  readonly auth = inject(AuthService);
  private readonly notify = inject(NotificationService);

  question = '';
  searchQuery = '';
  llmProvider = '';

  readonly allowedProviders = signal<string[]>([]);
  readonly asking = signal(false);
  readonly searching = signal(false);
  readonly ragResult = signal<RagAskResponse | null>(null);
  readonly hits = signal<SemanticSearchHit[]>([]);

  ngOnInit(): void {
    this.ragApi.getTenantKbConfig().subscribe({
      next: (cfg) => {
        const provider = cfg.llm_provider || 'gemini';
        this.allowedProviders.set([provider]);
        this.llmProvider = provider;
      },
      error: () => {},
    });
  }

  ask(): void {
    if (!this.question.trim()) return;
    this.asking.set(true);
    this.ragApi
      .ask(this.question.trim(), {
        workspaceId: this.auth.activeWorkspaceId(),
        llmProvider: this.llmProvider || null,
      })
      .subscribe({
        next: (res) => {
          this.asking.set(false);
          this.ragResult.set(res);
        },
        error: () => {
          this.asking.set(false);
          this.notify.error('AI Copilot request failed. Verify embedding & LLM configuration.');
        },
      });
  }

  search(): void {
    if (!this.searchQuery.trim()) return;
    this.searching.set(true);
    this.ragApi
      .semanticSearch(this.searchQuery.trim(), 8, this.auth.activeWorkspaceId())
      .subscribe({
        next: (rows) => {
          this.searching.set(false);
          this.hits.set(rows);
        },
        error: () => {
          this.searching.set(false);
          this.notify.error('Semantic search failed.');
        },
      });
  }
}
