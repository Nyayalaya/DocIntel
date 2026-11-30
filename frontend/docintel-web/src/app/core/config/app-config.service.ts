import { Injectable } from '@angular/core';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class AppConfigService {
  readonly apiBaseUrl = environment.apiBaseUrl;
  readonly healthBaseUrl = environment.healthBaseUrl;
  readonly appName = environment.appName;
  readonly tagline = environment.tagline;
}
