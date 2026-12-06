import { Component, ViewChild, inject } from '@angular/core';
import { AuthService } from '../../core/auth/auth.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { ConfirmedDocumentsTableComponent } from './components/confirmed-documents-table.component';
import { DocumentUploadWizardComponent } from './components/document-upload-wizard.component';

@Component({
  selector: 'di-documents',
  standalone: true,
  imports: [
    PageHeaderComponent,
    DocumentUploadWizardComponent,
    ConfirmedDocumentsTableComponent,
  ],
  template: `
    <di-page-header
      title="Documents & Upload Wizard"
      subtitle="Upload a PDF or image, preview extracted text & tables side-by-side, and confirm to persist"
    />

    @if (auth.hasPermission('document.upload')) {
      <di-document-upload-wizard (saved)="onDocumentSaved()" />
    }

    <di-confirmed-documents-table #docsTable />
  `,
})
export class DocumentsComponent {
  readonly auth = inject(AuthService);
  @ViewChild('docsTable') docsTable?: ConfirmedDocumentsTableComponent;

  onDocumentSaved(): void {
    this.docsTable?.loadDocuments();
  }
}
