# Industry Packs — DocIntel™ Extension Model

## 1. Purpose
Industry packs provide domain-specific configuration without making the DocIntel™ core industry-specific.

## 2. Pack contents
Each pack may include:
- Document type taxonomy.
- Versioned extraction schemas.
- Field descriptions and examples.
- Prompt templates and terminology dictionaries.
- Validation rule sets.
- Workflow templates.
- Connector mapping templates.
- Optional Angular review UI templates.
- Synthetic test corpus and expected outputs.

## 3. Example packs
### Healthcare / Pharmaceutical
Document types: purchase invoice, batch/expiry certificate, lab report, prescription (subject to applicable law and privacy requirements).
Example fields: supplier, invoice number, product, HSN, batch, expiry, quantity, rate, tax.

### Water / Utilities
Document types: water quality report, sample sheet, inspection, maintenance record.
Example fields: sample ID, collection date, location, parameter, reading, unit, method, limit and result.

### Judiciary / Legal
Document types: petition, affidavit, court order, judgment, notice, contract.
Example fields: case reference, court, parties, document date, filing date, sections/citations and order references. Human legal review remains essential.

### Smart Factory / Manufacturing
Document types: production logbook, shift report, inspection sheet, quality report, maintenance record.
Example fields: plant, area, line, equipment, tag, shift, timestamp, parameter, reading, unit, observation and action.

## 4. Pack isolation
- Packs are versioned and explicitly enabled per tenant/workspace.
- Pack schemas and rules cannot override platform security.
- Pack-specific prompts are treated as configuration and reviewed.
- Pack data retrieval remains tenant-scoped.
- A document can be processed with a generic schema when no pack is selected.

## 5. Suggested folder structure
```text
industry_packs/
  healthcare_pharma/
    manifest.yaml
    document_types/
    schemas/
    prompts/
    rules/
    workflows/
    tests/
  water_utility/
  judiciary_legal/
  smart_factory/
```
