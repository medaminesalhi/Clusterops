import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  templateUrl: './login.html',
  styleUrls: ['./login.css']
})
export class LoginComponent {
  submitted = false;
  showPassword = false;
  serverError = '';

  loginForm: FormGroup;

  isContactModalOpen = false;
  isForgotModalOpen = false;

  contactSubmitted = false;
  forgotSubmitted = false;

  contactSuccess = '';
  forgotSuccess = '';

  contactForm: FormGroup;
  forgotPasswordForm: FormGroup;

  constructor(
    private fb: FormBuilder,
    private authService: AuthService,
    private router: Router
  ) {
    this.loginForm = this.fb.group({
      emailOrUsername: ['', [Validators.required]],
      password: ['', [Validators.required, Validators.minLength(6)]]
    });

    this.contactForm = this.fb.group({
      identifier: ['', [Validators.required]],
      subject: ['', [Validators.required]],
      message: ['', [Validators.required, Validators.minLength(10)]]
    });

    this.forgotPasswordForm = this.fb.group({
      identifier: ['', [Validators.required]],
      requestedPassword: ['', [Validators.required, Validators.minLength(6)]],
      confirmPassword: ['', [Validators.required, Validators.minLength(6)]],
      message: ['']
    });
  }

  get f() {
    return this.loginForm.controls;
  }

  get cf() {
    return this.contactForm.controls;
  }

  get ff() {
    return this.forgotPasswordForm.controls;
  }

  onSubmit(): void {
    this.submitted = true;
    this.serverError = '';

    if (this.loginForm.invalid) {
      this.loginForm.markAllAsTouched();
      return;
    }

    const payload = {
      emailOrUsername: this.loginForm.value.emailOrUsername,
      password: this.loginForm.value.password
    };

    this.authService.login(payload).subscribe({
      next: (response) => {
        const role = response?.user?.role;

        if (role === 'admin') {
          this.router.navigate(['/admin/dashboard'], { replaceUrl: true });
        } else {
          this.router.navigate(['/app/dashboard'], { replaceUrl: true });
        }
      },
      error: (err) => {
        this.serverError = err?.error?.message || 'Erreur de connexion';
      }
    });
  }

  openContactModal(): void {
    this.isContactModalOpen = true;
    this.contactSubmitted = false;
    this.contactSuccess = '';
    this.contactForm.reset();
  }

  closeContactModal(): void {
    this.isContactModalOpen = false;
  }

  sendContactRequest(): void {
    this.contactSubmitted = true;
    this.contactSuccess = '';

    if (this.contactForm.invalid) {
      this.contactForm.markAllAsTouched();
      return;
    }

    const payload = {
      category: 'general' as const,
      identifier: this.contactForm.value.identifier,
      subject: this.contactForm.value.subject,
      message: this.contactForm.value.message
    };

    this.authService.sendLoginSupportRequest(payload).subscribe({
      next: (res) => {
        this.contactSuccess = res?.message || 'Votre message a été envoyé.';
        this.contactForm.reset();
        this.contactSubmitted = false;
      },
      error: (err) => {
        this.serverError = err?.error?.message || 'Erreur lors de l’envoi du message.';
      }
    });
  }

  openForgotModal(): void {
    this.isForgotModalOpen = true;
    this.forgotSubmitted = false;
    this.forgotSuccess = '';
    this.forgotPasswordForm.reset();
  }

  closeForgotModal(): void {
    this.isForgotModalOpen = false;
  }

  sendForgotPasswordRequest(): void {
    this.forgotSubmitted = true;
    this.forgotSuccess = '';

    if (this.forgotPasswordForm.invalid) {
      this.forgotPasswordForm.markAllAsTouched();
      return;
    }

    const newPassword = this.forgotPasswordForm.value.requestedPassword;
    const confirmPassword = this.forgotPasswordForm.value.confirmPassword;

    if (newPassword !== confirmPassword) {
      this.serverError = 'La confirmation du mot de passe ne correspond pas.';
      return;
    }

    const payload = {
      category: 'password_reset' as const,
      identifier: this.forgotPasswordForm.value.identifier,
      subject: 'Demande de réinitialisation mot de passe',
      message: this.forgotPasswordForm.value.message || 'Demande envoyée depuis la page login.',
      requestedPassword: newPassword
    };

    this.authService.sendLoginSupportRequest(payload).subscribe({
      next: (res) => {
        this.forgotSuccess = res?.message || 'Votre demande a été envoyée.';
        this.forgotPasswordForm.reset();
        this.forgotSubmitted = false;
      },
      error: (err) => {
        this.serverError = err?.error?.message || 'Erreur lors de l’envoi de la demande.';
      }
    });
  }
}