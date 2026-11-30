import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { LoginComponent } from './login.component';

describe('LoginComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [LoginComponent],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('validates email format and required password on reactive form', () => {
    const fixture = TestBed.createComponent(LoginComponent);
    const component = fixture.componentInstance;
    component.form.controls.email.setValue('not-an-email');
    component.form.controls.password.setValue('');
    expect(component.form.invalid).toBe(true);

    component.form.controls.email.setValue('architect@docintel.local');
    component.form.controls.password.setValue('Admin@123456');
    expect(component.form.valid).toBe(true);
  });
});
