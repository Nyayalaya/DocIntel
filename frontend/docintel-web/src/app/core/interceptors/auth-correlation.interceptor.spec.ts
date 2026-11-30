import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { authInterceptor } from './auth.interceptor';
import { correlationIdInterceptor } from './correlation-id.interceptor';

describe('HTTP Interceptors', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([correlationIdInterceptor, authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('attaches X-Correlation-ID header and withCredentials=true', () => {
    http.get('/api/v1/system/info').subscribe();
    const req = httpMock.expectOne('/api/v1/system/info');
    expect(req.request.headers.has('X-Correlation-ID')).toBe(true);
    expect(req.request.withCredentials).toBe(true);
    req.flush({ success: true, data: null, error: null, traceId: 'test' });
  });
});
