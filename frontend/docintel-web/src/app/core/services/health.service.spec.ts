import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HealthService } from './health.service';

describe('HealthService', () => {
  let service: HealthService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(HealthService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('updates backendReachable signal when /health/live succeeds', () => {
    service.checkLive().subscribe();
    const req = httpMock.expectOne('/health/live');
    req.flush({
      success: true,
      data: {
        status: 'alive',
        service: 'DocIntel',
        version: '0.1.0',
        environment: 'development',
        checks: { api: 'ok' },
      },
      error: null,
      traceId: 'trace-1',
    });

    expect(service.backendReachable()).toBe(true);
    expect(service.liveHealth()?.service).toBe('DocIntel');
  });
});
