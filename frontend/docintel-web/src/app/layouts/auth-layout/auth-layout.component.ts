import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

@Component({
  selector: 'di-auth-layout',
  standalone: true,
  imports: [RouterOutlet],
  template: `
    <div class="di-auth-wrapper">
      <router-outlet />
    </div>
  `,
  styles: `
    .di-auth-wrapper {
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
      padding: 24px;
    }
  `,
})
export class AuthLayoutComponent {}
