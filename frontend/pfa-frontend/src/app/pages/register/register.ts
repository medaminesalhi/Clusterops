import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  templateUrl: './register.html',
  styleUrl: './register.css'
})
export class RegisterComponent {
  showPassword = false;
  showConfirmPassword = false;
  submitted = false;
  serverMessage = '';
  serverError = '';

  registerForm: FormGroup;

  constructor(
    private fb: FormBuilder,
    private authService: AuthService,
    private router: Router
  ) {
    this.registerForm = this.fb.group({
      firstName: ['', [Validators.required, Validators.minLength(2)]],
      lastName: ['', [Validators.required, Validators.minLength(2)]],
      username: ['', [Validators.required, Validators.minLength(3)]],
      email: ['', [Validators.required, Validators.email]],
      password: ['', [Validators.required, Validators.minLength(8)]],
      confirmPassword: ['', [Validators.required]]
    });
  }

  get f() {
    return this.registerForm.controls;
  }

  onSubmit(): void {
    this.submitted = true;
    this.serverMessage = '';
    this.serverError = '';

    if (this.registerForm.invalid) {
      this.registerForm.markAllAsTouched();
      return;
    }

    const firstName = this.registerForm.value.firstName;
    const lastName = this.registerForm.value.lastName;
    const username = this.registerForm.value.username;
    const email = this.registerForm.value.email;
    const password = this.registerForm.value.password;
    const confirmPassword = this.registerForm.value.confirmPassword;

    if (password !== confirmPassword) {
      this.registerForm.controls['confirmPassword'].setErrors({ mismatch: true });
      return;
    }

    this.authService.register({
      firstName,
      lastName,
      username,
      email,
      password
    }).subscribe({
      next: (response) => {
        this.serverMessage = response?.message || 'Compte créé avec succès.';
        this.serverError = '';
        this.registerForm.reset();
        this.submitted = false;
      },
      error: (err) => {
        this.serverError = err?.error?.message || 'Erreur lors de la création du compte';
        this.serverMessage = '';
      }
    });
  }
}